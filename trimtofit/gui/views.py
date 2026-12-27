import os
import tempfile
import threading
from pathlib import Path
from queue import Empty, SimpleQueue
from tkinter import filedialog, messagebox
from typing import List, Optional

import customtkinter as ctk

from trimtofit.core.audio_processor import AudioProcessor, Cancelled, FORMATS, probe
from trimtofit.core.player import Player
from trimtofit.core.youtube import canonical_url
from trimtofit.gui.effects_panel import EffectsPanel, FindSilenceDialog
from trimtofit.gui.help import tip
from trimtofit.gui import help_text
from trimtofit.gui.icons import icon
from trimtofit.gui.waveform import WaveformView
from trimtofit.gui.widgets import OutputOptions, TimeField, audio_ext  # noqa: F401 (audio_ext re-exported)
from trimtofit.utils.timecode import format_length, format_time

ACCENT = "#3B8ED0"
MEDIA_TYPES = (
    ("Audio or video", "*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.opus *.mp4 *.webm *.mov *.mkv *.3gp"),
    ("All files", "*.*"),
)
AUDIO_FORMATS = list(FORMATS)


def open_utils_safe(path: str):
    import subprocess
    import sys

    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.call(["open", path])
        else:
            subprocess.call(["xdg-open", path])
    except Exception as e:
        print(f"Error opening file: {e}")


def icon_button(master, name, command, size=16, **kwargs):
    kwargs.setdefault("width", 32)
    kwargs.setdefault("height", 30)
    kwargs.setdefault("fg_color", ("gray80", "gray28"))
    kwargs.setdefault("hover_color", ("gray70", "gray36"))
    return ctk.CTkButton(master, text="", image=icon(name, size=size), command=command, **kwargs)


def run_in_background(widget, operation, finished, progress=None, cancel=None):
    """Run operation(progress, cancel) on a thread. finished(kind, value) runs on the Tk thread.

    kind is 'success', 'error' or 'cancelled'.
    """
    events = SimpleQueue()
    cancel = cancel or threading.Event()

    def worker():
        try:
            result = operation(lambda value: events.put(("progress", value)), cancel)
        except Cancelled:
            events.put(("cancelled", None))
        except Exception as exc:
            events.put(("error", str(exc) or type(exc).__name__))
        else:
            events.put(("success", result))

    def poll():
        try:
            while True:
                kind, value = events.get_nowait()
                if kind != "progress":
                    finished(kind, value)
                    return
                if progress:
                    progress(value)
        except Empty:
            widget.after(60, poll)

    threading.Thread(target=worker, daemon=True).start()
    widget.after(60, poll)
    return cancel


class BaseView(ctk.CTkFrame):
    """Shared screen parts: file picking, Save As, background jobs with Cancel."""

    title = ""
    help_key = None   # key in help_text.SCREENS

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, **kwargs)
        self.processor = processor
        self.selected_file_path: Optional[str] = None
        self._cancel: Optional[threading.Event] = None
        self.busy = False
        self.grid_columnconfigure(0, weight=1)

    # ----- building blocks -----
    def build_header(self, row):
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=row, column=0, padx=20, pady=(12, 4))
        line = ctk.CTkFrame(head, fg_color="transparent")
        line.pack()
        ctk.CTkLabel(line, text=self.title, font=("Roboto", 24, "bold")).pack(side="left")
        if self.help_key:
            self.info_btn = ctk.CTkButton(
                line, text="", image=icon("info", size=18), width=28, height=28,
                fg_color="transparent", hover_color=("gray80", "gray25"),
                command=lambda: self.winfo_toplevel().open_help(self.help_key))
            self.info_btn.pack(side="left", padx=(8, 0))
            tip(self.info_btn, "info")
            ctk.CTkLabel(head, text=help_text.SCREENS[self.help_key]["summary"],
                         text_color="gray").pack()

    def build_file_picker(self, row, command=None):
        self.file_frame = ctk.CTkFrame(self)
        self.file_frame.grid(row=row, column=0, padx=20, pady=8, sticky="ew")
        self.file_frame.grid_columnconfigure(1, weight=1)
        self.select_btn = tip(ctk.CTkButton(self.file_frame, text="Select Audio / Video",
                                            command=command or self.select_file), "select_file")
        self.select_btn.grid(row=0, column=0, padx=10, pady=10)
        self.file_label = ctk.CTkLabel(self.file_frame, text="No file selected", text_color="gray",
                                       anchor="w")
        self.file_label.grid(row=0, column=1, padx=10, pady=10, sticky="ew")
        self.info_label = ctk.CTkLabel(self.file_frame, text="", text_color="gray")
        self.info_label.grid(row=0, column=2, padx=12, pady=10)

    def build_footer(self, row, buttons):
        """buttons: list of (attribute, text, command, bold). Adds Cancel, progress and status."""
        self.action_frame = ctk.CTkFrame(self)
        self.action_frame.grid(row=row, column=0, padx=20, pady=(8, 4), sticky="ew")
        for col, (attr, text, command, bold) in enumerate(buttons):
            self.action_frame.grid_columnconfigure(col, weight=1)
            btn = ctk.CTkButton(self.action_frame, text=text, command=command, height=40,
                                font=("Roboto", 14, "bold" if bold else "normal"))
            btn.grid(row=0, column=col, padx=10, pady=10, sticky="ew")
            setattr(self, attr, btn)
        self.cancel_btn = tip(ctk.CTkButton(self.action_frame, text="Cancel", width=110, height=40,
                                            fg_color="#8b2f2f", hover_color="#6e2424",
                                            command=self.cancel_job), "cancel")
        self._cancel_col = len(buttons)
        self.progress_bar = ctk.CTkProgressBar(self)
        self.progress_bar.grid(row=row + 1, column=0, padx=20, pady=(6, 2), sticky="ew")
        self.progress_bar.set(0)
        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.grid(row=row + 2, column=0, padx=20, pady=(0, 8))

    # ----- files -----
    def select_file_dialog(self):
        return filedialog.askopenfilename(filetypes=MEDIA_TYPES)

    def select_file(self):
        filename = self.select_file_dialog()
        if filename:
            self.set_file(filename)

    def set_file(self, filename):
        self.selected_file_path = filename
        self.file_label.configure(text=os.path.basename(filename), text_color=("black", "white"))
        self.status_label.configure(text=f"Selected: {os.path.basename(filename)}",
                                    text_color="gray")

    def ask_save_path(self, source, suffix, ext):
        """Save As dialog. Returns (path, overwrite) or (None, False) when cancelled."""
        folder = os.path.dirname(source) if source else None
        stem = Path(source).stem if source else "output"
        path = filedialog.asksaveasfilename(
            title="Save as", initialdir=folder, initialfile=f"{stem}{suffix}.{ext}",
            defaultextension="." + ext, filetypes=[(f"{ext.upper()} audio", f"*.{ext}")],
            confirmoverwrite=True)
        if not path:
            return None, False
        if Path(path).suffix.lower() != "." + ext:
            # The name typed had another extension: keep the chosen format, never overwrite.
            return path + "." + ext, False
        # The dialog already asked before replacing an existing file.
        return path, os.path.exists(path)

    # ----- jobs -----
    def lock_widgets(self):
        """Widgets disabled while a job runs."""
        return []

    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in self.lock_widgets():
            if hasattr(widget, "set_state"):
                widget.set_state(state)
            else:
                widget.configure(state=state)
        if busy:
            self.cancel_btn.configure(state="normal", text="Cancel")
            self.cancel_btn.grid(row=0, column=self._cancel_col, padx=10, pady=10)
        else:
            self.cancel_btn.grid_remove()

    def start_job(self, operation, finished, progress=None, running_text="Working..."):
        """operation(progress, cancel) runs on a thread; finished(ok, value) on the Tk thread.

        value is None when the user cancelled.
        """
        self.set_busy(True)
        self.progress_bar.set(0)
        self.status_label.configure(text=running_text, text_color=ACCENT)

        def done(kind, value):
            self._cancel = None
            self.set_busy(False)
            finished(kind == "success", value)

        self._cancel = run_in_background(self, operation, done, progress or self.progress_bar.set)

    def cancel_job(self):
        if self._cancel is not None:
            self._cancel.set()
            self.cancel_btn.configure(state="disabled", text="Cancelling...")
            self.status_label.configure(text="Cancelling...", text_color="gray")

    def processing_finished(self, success, message_or_path, is_preview=False):
        if message_or_path is None:
            self.progress_bar.set(0)
            self.status_label.configure(text="Cancelled", text_color="gray")
        elif success:
            self.progress_bar.set(1)
            self.status_label.configure(text=f"Saved: {message_or_path}", text_color="green")
            messagebox.showinfo("Success", f"Audio saved:\n{message_or_path}")
        else:
            self.progress_bar.set(0)
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"An error occurred:\n{message_or_path}")


class RangeRow(ctk.CTkFrame):
    """#n  [start] ⇤  →  [end] ⇤   length   ▶  ✕"""

    def __init__(self, master, view, rng):
        super().__init__(master, corner_radius=6, fg_color="transparent")
        self.view, self.rng = view, rng
        self.number = ctk.CTkLabel(self, text="", width=34, text_color="gray")
        self.number.grid(row=0, column=0, padx=(6, 2), pady=4)
        self.start = TimeField(self, lambda ms: view.edit_range(rng, 0, ms))
        self.start.grid(row=0, column=1, padx=(4, 2), pady=4)
        self.start_pin = icon_button(self, "to_playhead", lambda: view.range_to_playhead(rng, 0),
                                     size=14)
        self.start_pin.grid(row=0, column=2, padx=(0, 6))
        ctk.CTkLabel(self, text="→", text_color="gray").grid(row=0, column=3, padx=4)
        self.end = TimeField(self, lambda ms: view.edit_range(rng, 1, ms))
        self.end.grid(row=0, column=4, padx=(6, 2), pady=4)
        self.end_pin = icon_button(self, "to_playhead", lambda: view.range_to_playhead(rng, 1),
                                   size=14)
        self.end_pin.grid(row=0, column=5, padx=(0, 6))
        self.length = ctk.CTkLabel(self, text="", width=70, text_color="gray", anchor="e")
        self.length.grid(row=0, column=6, padx=(6, 10))
        self.play_btn = icon_button(self, "play", lambda: view.play_range(rng), size=14)
        self.play_btn.grid(row=0, column=7, padx=2)
        self.remove = icon_button(self, "close", lambda: view.remove_range(rng), size=14,
                                  fg_color="transparent", hover_color=("#f2c4c4", "#5a2626"))
        self.remove.grid(row=0, column=8, padx=(2, 6))
        for widget in (self, self.number, self.length):
            widget.bind("<Button-1>", lambda e: view.select_range(rng))
        for widget, key in ((self.start, "time_field"), (self.end, "time_field"),
                            (self.start_pin, "to_playhead"), (self.end_pin, "to_playhead"),
                            (self.play_btn, "play_range"), (self.remove, "remove_range")):
            tip(widget, key)

    def refresh(self, index, hours, selected):
        self.number.configure(text=f"#{index + 1}")
        focused = self.focus_get()
        for field, value in ((self.start, self.rng[0]), (self.end, self.rng[1])):
            field.hours = hours
            if focused is not field._entry and not field.invalid:
                field.set_ms(value)
        self.length.configure(text=format_length(self.rng[1] - self.rng[0]))
        self.configure(fg_color=("gray82", "gray24") if selected else "transparent")

    def set_state(self, state):
        for widget in (self.start, self.end, self.start_pin, self.end_pin, self.remove):
            widget.configure(state=state)

    @property
    def invalid(self):
        return self.start.invalid or self.end.invalid


class TrimView(BaseView):
    title = "Trim Audio"
    help_key = "trim"

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.ranges: List[list] = []
        self.rows: List[RangeRow] = []
        self.duration = 0
        self.selected_range = None
        self._load_cancel = None
        self._ticking = False
        self.player_errors = []
        self.player = Player(on_finish=lambda err: err and self.player_errors.append(err))
        self.preview_player = Player(on_finish=lambda err: err and self.player_errors.append(err))
        self.history, self.history_pos = [[]], 0   # undo snapshots of the selections
        self.mark_in = None                         # pending "I" point without a selection
        self.grid_rowconfigure(3, weight=1)
        self.setup_ui()

    # ----- layout -----
    def setup_ui(self):
        self.build_header(0)
        self.build_file_picker(1)

        # Waveform panel with transport controls
        panel = ctk.CTkFrame(self)
        panel.grid(row=2, column=0, padx=20, pady=6, sticky="ew")
        panel.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkFrame(panel, fg_color="transparent")
        bar.grid(row=0, column=0, padx=10, pady=(8, 4), sticky="ew")
        self.play_btn = ctk.CTkButton(bar, text="Play", image=icon("play", size=14), width=96,
                                      height=30, command=self.toggle_play)
        self.play_btn.pack(side="left")
        self.time_label = ctk.CTkLabel(bar, text="0:00.000 / 0:00.000", font=("Consolas", 14))
        self.time_label.pack(side="left", padx=14)
        self.zoom_fit_btn = icon_button(bar, "fit", self.zoom_fit, size=14)
        self.zoom_fit_btn.pack(side="right", padx=(4, 0))
        self.zoom_in_btn = icon_button(bar, "plus", lambda: self.waveform.zoom(.5), size=14)
        self.zoom_in_btn.pack(side="right", padx=4)
        self.zoom_out_btn = icon_button(bar, "minus", lambda: self.waveform.zoom(2), size=14)
        self.zoom_out_btn.pack(side="right", padx=4)
        ctk.CTkLabel(bar, text="Drag to select · drag edges to adjust · right-click deletes · "
                               "Ctrl+wheel zooms · Space plays",
                     text_color="gray", font=("Roboto", 11)).pack(side="right", padx=12)
        self.waveform = WaveformView(panel, self.ranges, on_change=self.ranges_changed,
                                     on_seek=self.seek, on_select=self.select_range,
                                     on_toggle_play=self.toggle_play, on_commit=self.record)
        self.waveform.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="ew")

        # Selections and Effects tabs
        self.tabs = ctk.CTkTabview(self, height=230)
        self.tabs.grid(row=3, column=0, padx=20, pady=(0, 2), sticky="nsew")
        sel_tab = self.tabs.add("Selections")
        fx_tab = self.tabs.add("Effects")
        sel_tab.grid_columnconfigure(0, weight=1)
        sel_tab.grid_rowconfigure(1, weight=1)

        tools = ctk.CTkFrame(sel_tab, fg_color="transparent")
        tools.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        self.add_btn = ctk.CTkButton(tools, text="Add Range", width=112, command=self.add_range,
                                     image=icon("plus", light="#ffffff", dark="#ffffff", size=14),
                                     fg_color="#2f7d32", hover_color="#25632a")
        self.add_btn.pack(side="left")
        small = dict(width=112, fg_color=("gray75", "gray30"), hover_color=("gray65", "gray36"),
                     text_color=("gray10", "gray90"))
        self.silence_btn = ctk.CTkButton(tools, text="Find silence", command=self.find_silence, **small)
        self.silence_btn.pack(side="left", padx=(8, 0))
        self.split_btn = ctk.CTkButton(tools, text="Split evenly", command=self.split_evenly, **small)
        self.split_btn.pack(side="left", padx=(8, 0))
        self.export_btn = ctk.CTkButton(tools, text="Export parts...", command=self.export_parts,
                                        **small)
        self.export_btn.pack(side="left", padx=(8, 0))
        self.clear_btn = ctk.CTkButton(tools, text="Clear all", command=self.clear_ranges, **small)
        self.clear_btn.pack(side="left", padx=(8, 0))
        self.redo_btn = ctk.CTkButton(tools, text="Redo", width=64, command=self.redo,
                                      **{k: v for k, v in small.items() if k != "width"})
        self.redo_btn.pack(side="right")
        self.undo_btn = ctk.CTkButton(tools, text="Undo", width=64, command=self.undo,
                                      **{k: v for k, v in small.items() if k != "width"})
        self.undo_btn.pack(side="right", padx=(0, 6))
        self.scroll_frame = ctk.CTkScrollableFrame(sel_tab, height=90)
        self.scroll_frame.grid(row=1, column=0, sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)
        self.empty_label = ctk.CTkLabel(
            self.scroll_frame, text="No selections yet. Drag across the waveform, click Add Range "
                                    "or Find silence. Without selections, effects apply to the whole file.",
            text_color="gray")
        self.effects = EffectsPanel(fx_tab, on_change=self.effects_changed)
        self.effects.pack(fill="both", expand=True)

        # Mode and output options
        opts = ctk.CTkFrame(self, fg_color="transparent")
        opts.grid(row=5, column=0, padx=20, pady=(6, 0), sticky="ew")
        self.mode_var = ctk.StringVar(value="remove")
        self.remove_radio = ctk.CTkRadioButton(opts, text="Remove selections",
                                               variable=self.mode_var, value="remove",
                                               command=self.mode_changed)
        self.remove_radio.pack(side="left", padx=(4, 16))
        self.keep_radio = ctk.CTkRadioButton(opts, text="Keep only selections",
                                             variable=self.mode_var, value="keep",
                                             command=self.mode_changed)
        self.keep_radio.pack(side="left")
        self.options = OutputOptions(opts, AUDIO_FORMATS, allow_same=True)
        self.options.pack(side="right")

        self.build_footer(6, [("preview_btn", "Preview Result", self.on_preview, False),
                              ("save_btn", "Save As...", self.on_save, True)])
        self.refresh_rows()
        self.update_history_buttons()

    def lock_widgets(self):
        return [self.select_btn, self.add_btn, self.silence_btn, self.split_btn, self.export_btn,
                self.clear_btn, self.undo_btn, self.redo_btn, self.remove_radio, self.keep_radio,
                self.options, self.effects, self.preview_btn, self.save_btn, *self.rows]

    def set_busy(self, busy):
        super().set_busy(busy)
        self.waveform.set_enabled(not busy)
        if not busy:
            self.update_history_buttons()

    # ----- effects -----
    def effects_changed(self):
        count = len(self.effects.get().summary())
        label = f"Effects ({count} on)" if count else "Effects"
        try:
            self.tabs._segmented_button._buttons_dict["Effects"].configure(text=label)
        except (AttributeError, KeyError):
            pass

    def current_effects(self):
        fx = self.effects.get()
        return fx if fx.active() else None

    # ----- undo / redo -----
    def snapshot(self):
        return sorted((r[0], r[1]) for r in self.ranges)

    def record(self):
        """Remember the selections after a finished change (for Undo)."""
        snap = self.snapshot()
        if snap != self.history[self.history_pos]:
            del self.history[self.history_pos + 1:]
            self.history.append(snap)
            self.history_pos += 1
            if len(self.history) > 200:
                del self.history[0]
                self.history_pos -= 1
        self.update_history_buttons()

    def restore(self, snap):
        self.ranges[:] = [list(r) for r in snap]
        self.selected_range = None
        self.waveform.selected = None
        self.refresh_rows()
        self.waveform.redraw()
        self.update_history_buttons()

    def undo(self):
        if self.history_pos > 0 and not self.busy:
            self.history_pos -= 1
            self.restore(self.history[self.history_pos])

    def redo(self):
        if self.history_pos < len(self.history) - 1 and not self.busy:
            self.history_pos += 1
            self.restore(self.history[self.history_pos])

    def update_history_buttons(self):
        if self.busy:
            return
        self.undo_btn.configure(state="normal" if self.history_pos > 0 else "disabled")
        self.redo_btn.configure(
            state="normal" if self.history_pos < len(self.history) - 1 else "disabled")

    def reset_history(self):
        self.history, self.history_pos = [self.snapshot()], 0
        self.update_history_buttons()

    # ----- selection tools -----
    def clear_ranges(self):
        if self.ranges:
            self.restore([])
            self.record()

    def find_silence(self):
        if not self.duration:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return

        def run(threshold, min_ms, pad_ms):
            source = self.selected_file_path
            self.start_job(
                lambda progress, cancel: self.processor.find_silence(source, threshold, min_ms,
                                                                     pad_ms, cancel=cancel),
                self.silence_found, running_text="Looking for silence...")
        FindSilenceDialog(self.winfo_toplevel(), run)

    def silence_found(self, ok, value):
        if value is None:
            self.status_label.configure(text="Cancelled", text_color="gray")
            return
        if not ok:
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"Could not look for silence:\n{value}")
            return
        self.progress_bar.set(1)
        if not value:
            self.status_label.configure(text="No silence found with these settings. "
                                             "Try a higher level or a shorter length.",
                                        text_color="gray")
            return
        merged = sorted(self.snapshot() + [tuple(r) for r in value])
        self.restore(merged)
        self.record()
        self.mode_var.set("remove")
        self.mode_changed()
        total = sum(e - s for s, e in value)
        self.status_label.configure(
            text=f"Found {len(value)} silent parts ({format_length(total)}). "
                 "Save to remove them, or adjust them first.", text_color="green")

    def split_evenly(self):
        if not self.duration:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return
        dialog = ctk.CTkInputDialog(text="Split into how many equal parts? (2-100)",
                                    title="Split evenly")
        answer = dialog.get_input()
        if answer is None:
            return
        try:
            parts = int(answer.strip())
            if not 2 <= parts <= 100:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Split evenly", "Enter a whole number from 2 to 100.")
            return
        edges = [round(i * self.duration / parts) for i in range(parts + 1)]
        self.restore([(edges[i], edges[i + 1]) for i in range(parts)])
        self.record()
        self.mode_var.set("keep")
        self.mode_changed()
        self.status_label.configure(
            text=f"Made {parts} parts. Click Export parts to save each one as its own file.",
            text_color="green")

    def export_parts(self):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return
        if any(row.invalid for row in self.rows) or self.effects.invalid:
            messagebox.showwarning("Warning", "Fix the values outlined in red first.")
            return
        ranges = self.get_ranges_in_ms()
        if not ranges:
            messagebox.showwarning("Export parts", "Add selections first. Each one is saved "
                                                   "as its own file.")
            return
        folder = filedialog.askdirectory(title="Choose a folder for the parts",
                                         initialdir=os.path.dirname(self.selected_file_path))
        if not folder:
            return
        source = self.selected_file_path
        ext = self.options.get_format(source)
        bitrate, fx = self.options.get_bitrate(), self.current_effects()
        stem = Path(source).stem
        self.start_job(
            lambda progress, cancel: self.processor.export_parts(
                source, ranges, folder, stem, ext, progress, effects=fx, cancel=cancel,
                bitrate=bitrate),
            self.parts_exported, running_text=f"Exporting {len(ranges)} parts...")

    def parts_exported(self, ok, value):
        if ok and value:
            self.progress_bar.set(1)
            folder = os.path.dirname(value[0])
            self.status_label.configure(text=f"Saved {len(value)} parts in {folder}",
                                        text_color="green")
            messagebox.showinfo("Success", f"Saved {len(value)} files in:\n{folder}")
        else:
            super().processing_finished(ok, value)

    # ----- keyboard -----
    def handle_key(self, event):
        """Shortcuts while the Trim screen is shown. Returns True when handled."""
        focus = self.focus_get()
        typing = focus is not None and focus.winfo_class() in ("Entry", "TEntry", "Text")
        key, ctrl = event.keysym, bool(event.state & 0x0004)
        shift = bool(event.state & 0x0001)
        if ctrl and key.lower() == "z":
            self.redo() if shift else self.undo()
            return True
        if ctrl and key.lower() == "y":
            self.redo()
            return True
        if typing or ctrl or self.busy or not self.duration:
            return False
        if key == "space":
            self.toggle_play()
        elif key.lower() == "i":
            self.set_in_point()
        elif key.lower() == "o":
            self.set_out_point()
        elif key in ("Left", "Right"):
            step = (5000 if shift else 1000) * (-1 if key == "Left" else 1)
            self.seek_to(self.current_position() + step)
        elif key == "Home":
            self.seek_to(0)
        elif key == "End":
            self.seek_to(self.duration)
        elif key == "Delete" and self.selected_range is not None:
            self.remove_range(self.selected_range)
        elif key == "Escape":
            self.select_range(None)
        else:
            return False
        return True

    def seek_to(self, ms):
        ms = max(0, min(self.duration, round(ms)))
        self.waveform.set_playhead(ms, follow=True)
        self.seek(ms)

    def set_in_point(self):
        pos = self.current_position()
        if self.selected_range is not None:
            self.edit_range(self.selected_range, 0, pos)
        else:
            self.mark_in = pos
            self.status_label.configure(text=f"Start marked at {format_time(pos)}. "
                                             "Press O to finish the selection.", text_color="gray")

    def set_out_point(self):
        pos = self.current_position()
        if self.selected_range is not None:
            self.edit_range(self.selected_range, 1, pos)
        elif self.mark_in is not None and pos > self.mark_in + 20:
            rng = [self.mark_in, pos]
            self.mark_in = None
            self.ranges.append(rng)
            self.ranges.sort(key=lambda r: (r[0], r[1]))
            self.select_range(rng)
            self.record()
            self.status_label.configure(text="Selection added.", text_color="gray")

    # ----- file and waveform -----
    def set_file(self, filename):
        super().set_file(filename)
        self.stop_all()
        if self._load_cancel is not None:
            self._load_cancel.set()
        self.ranges.clear()
        self.selected_range = None
        self.mark_in = None
        self.reset_history()
        self.duration = 0
        self.info_label.configure(text="")
        self.waveform.clear("Loading waveform...")
        self.refresh_rows()
        self.player.load(filename)

        def load(progress, cancel):
            from trimtofit.core.waveform import load_peaks
            info = probe(filename)
            return info["duration_ms"], load_peaks(filename, cancel)

        def loaded(kind, value):
            if filename != self.selected_file_path:
                return  # another file was chosen meanwhile
            self._load_cancel = None
            if kind == "success":
                self.duration, peaks = value
                self.waveform.load(peaks, self.duration)
                self.info_label.configure(text=format_time(self.duration, self.duration >= 3600000))
                self.update_time()
                self.refresh_rows()
            elif kind == "error":
                self.waveform.clear("Cannot show this file")
                messagebox.showerror("Cannot open file", value)

        self._load_cancel = run_in_background(self, load, loaded)

    def zoom_fit(self):
        self.waveform.fit()

    def mode_changed(self):
        self.waveform.set_mode(self.mode_var.get())

    # ----- ranges -----
    def ranges_changed(self):
        self.refresh_rows()

    def refresh_rows(self):
        if len(self.rows) != len(self.ranges) or any(
                r.rng is not g for r, g in zip(self.rows, self.ranges)):
            for row in self.rows:
                row.destroy()
            self.rows = [RangeRow(self.scroll_frame, self, rng) for rng in self.ranges]
            for i, row in enumerate(self.rows):
                row.grid(row=i, column=0, sticky="ew", pady=1)
                if self.busy:
                    row.set_state("disabled")
        if self.ranges:
            self.empty_label.grid_forget()
        else:
            self.empty_label.grid(row=0, column=0, pady=16)
        hours = self.duration >= 3600000
        for i, row in enumerate(self.rows):
            row.refresh(i, hours, row.rng is self.selected_range)

    def add_range(self):
        if self.duration:
            start = min(self.waveform.playhead, max(0, self.duration - 1000))
            rng = [start, min(self.duration, start + 5000)]
        else:
            last = max((r[1] for r in self.ranges), default=0)
            rng = [last, last + 5000]
        self.ranges.append(rng)
        self.ranges.sort(key=lambda r: (r[0], r[1]))
        self.select_range(rng)
        self.record()

    def remove_range(self, rng):
        if rng in self.ranges:
            self.ranges.remove(rng)
        if self.selected_range is rng:
            self.selected_range = None
            self.waveform.selected = None
        self.refresh_rows()
        self.waveform.redraw()
        self.record()

    def select_range(self, rng):
        self.selected_range = rng
        self.waveform.selected = rng
        self.waveform.redraw()
        self.refresh_rows()

    def edit_range(self, rng, side, ms):
        if self.duration:
            ms = min(ms, self.duration)
        rng[side] = ms
        if rng[0] > rng[1]:
            rng[0], rng[1] = rng[1], rng[0]
        self.ranges.sort(key=lambda r: (r[0], r[1]))
        self.waveform.redraw()
        self.refresh_rows()
        self.record()

    def range_to_playhead(self, rng, side):
        self.edit_range(rng, side, self.current_position())

    def get_ranges_in_ms(self):
        return [(s, e) for s, e in sorted(self.ranges) if e > s]

    # ----- playback -----
    def current_position(self):
        return self.player.position() if self.player.playing else self.waveform.playhead

    def stop_all(self):
        self.player.stop()
        self.preview_player.stop()
        self.update_play_buttons()

    def toggle_play(self):
        if not self.duration:
            return
        if self.player.playing:
            self.player.stop()
            self.waveform.set_playhead(self.player.position())
        else:
            self.preview_player.stop()
            start = self.waveform.playhead
            if start >= self.duration - 20:
                start = 0
            self.player.play(start)
            self.start_ticking()
        self.update_play_buttons()

    def play_range(self, rng):
        if not self.duration or rng[1] <= rng[0]:
            return
        self.preview_player.stop()
        self.select_range(rng)
        self.player.play(rng[0], rng[1])
        self.start_ticking()
        self.update_play_buttons()

    def seek(self, ms):
        if self.player.playing:
            self.player.play(ms)
        else:
            self.player.seek(ms)
        self.update_time()

    def start_ticking(self):
        if not self._ticking:
            self._ticking = True
            self.after(40, self._tick)

    def _tick(self):
        self.waveform.set_playhead(self.player.position(), follow=self.player.playing)
        self.update_time()
        if self.player.playing or self.preview_player.playing:
            self.after(40, self._tick)
        else:
            self._ticking = False
            self.update_play_buttons()
            if self.player_errors:
                messagebox.showerror("Playback", "Cannot play audio:\n" + self.player_errors.pop())

    def update_time(self):
        hours = self.duration >= 3600000
        pos = self.player.position() if self.player.playing else self.waveform.playhead
        self.time_label.configure(
            text=f"{format_time(pos, hours)} / {format_time(self.duration, hours)}")

    def update_play_buttons(self):
        playing = self.player.playing
        self.play_btn.configure(text="Pause" if playing else "Play",
                                image=icon("pause" if playing else "play", size=14))
        if hasattr(self, "preview_btn") and not self.busy:
            self.preview_btn.configure(
                text="Stop Preview" if self.preview_player.playing else "Preview Result")

    # ----- preview and save -----
    def check_ready(self):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return None
        if any(row.invalid for row in self.rows) or self.effects.invalid:
            messagebox.showwarning("Warning", "Fix the values outlined in red first.")
            return None
        ranges = self.get_ranges_in_ms()
        if not ranges and self.current_effects() is None:
            messagebox.showwarning("Warning", "Add a time selection or turn on an effect first.")
            return None
        if not ranges and self.mode_var.get() == "keep":
            messagebox.showwarning("Warning", "'Keep only selections' needs at least one selection.")
            return None
        return ranges

    def on_preview(self):
        if self.preview_player.playing:
            self.preview_player.stop()
            self.update_play_buttons()
            return
        ranges = self.check_ready()
        if ranges is None:
            return
        self.player.stop()
        self.update_play_buttons()
        if not hasattr(self, "_preview_dir"):
            self._preview_dir = tempfile.TemporaryDirectory(prefix="TrimToFit-",
                                                            ignore_cleanup_errors=True)
        source, keep = self.selected_file_path, self.mode_var.get() == "keep"
        output = os.path.join(self._preview_dir.name, "preview.mp3")
        fx = self.current_effects()
        self.start_job(
            lambda progress, cancel: self.processor.process_audio(
                source, output, ranges, keep, progress, effects=fx, cancel=cancel, overwrite=True),
            lambda ok, value: self.processing_finished(ok, value, True),
            running_text="Rendering preview...")

    def on_save(self):
        ranges = self.check_ready()
        if ranges is None:
            return
        source = self.selected_file_path
        ext = self.options.get_format(source)
        suffix = "_trimmed" if ranges else "_edited"
        output, overwrite = self.ask_save_path(source, suffix, ext)
        if not output:
            return
        keep, bitrate = self.mode_var.get() == "keep", self.options.get_bitrate()
        fx = self.current_effects()
        self.start_job(
            lambda progress, cancel: self.processor.process_audio(
                source, output, ranges, keep, progress, effects=fx, bitrate=bitrate,
                cancel=cancel, overwrite=overwrite),
            lambda ok, value: self.processing_finished(ok, value, False),
            running_text="Processing & saving...")

    def processing_finished(self, success, message_or_path, is_preview=False):
        if success and is_preview:
            self.progress_bar.set(1)
            self.status_label.configure(text="Playing preview of the result", text_color="green")
            self.preview_path = message_or_path
            self.preview_player.load(message_or_path)
            self.preview_player.play(0)
            self.start_ticking()
            self.update_play_buttons()
        else:
            super().processing_finished(success, message_or_path, is_preview)


class SpeedView(BaseView):
    title = "Speed Control"
    help_key = "speed"

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.speed_var = ctk.DoubleVar(value=1.0)
        self.setup_ui()

    def setup_ui(self):
        self.build_header(0)
        self.build_file_picker(1)
        self.slider_frame = ctk.CTkFrame(self)
        self.slider_frame.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
        ctk.CTkLabel(self.slider_frame, text="Speed Factor").pack(pady=(10, 0))
        self.slider = ctk.CTkSlider(self.slider_frame, from_=0.5, to=2.0, number_of_steps=30,
                                    variable=self.speed_var, command=self.update_label)
        self.slider.pack(pady=10, padx=20, fill="x")
        self.speed_label = ctk.CTkLabel(self.slider_frame, text="Current Speed: 1.00x")
        self.speed_label.pack(pady=(0, 10))
        self.options = OutputOptions(self, AUDIO_FORMATS, allow_same=True)
        self.options.grid(row=3, column=0, padx=20, pady=10)
        self.build_footer(4, [("process_btn", "Process & Save As...", self.on_process, True)])

    def lock_widgets(self):
        return [self.select_btn, self.slider, self.options, self.process_btn]

    def update_label(self, value):
        self.speed_label.configure(text=f"Current Speed: {float(value):.2f}x")

    def on_process(self):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return
        source, speed = self.selected_file_path, float(self.speed_var.get())
        ext = self.options.get_format(source)
        output, overwrite = self.ask_save_path(source, f"_speed_{speed:.2f}x", ext)
        if not output:
            return
        bitrate = self.options.get_bitrate()
        self.start_job(lambda progress, cancel: self.processor.change_speed(
            source, output, speed, progress, bitrate=bitrate, cancel=cancel, overwrite=overwrite),
            self.processing_finished, running_text="Processing...")


class FormatView(BaseView):
    title = "Convert audio or extract a video soundtrack"
    help_key = "convert"

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.available_formats = AUDIO_FORMATS
        self.setup_ui()

    def setup_ui(self):
        self.build_header(0)
        self.build_file_picker(1)
        self.options = OutputOptions(self, AUDIO_FORMATS, allow_same=False, default="mp3")
        self.options.grid(row=2, column=0, padx=20, pady=14)
        self.format_combo = self.options.format_combo
        self.build_footer(3, [("process_btn", "Convert & Save As...", self.on_process, True)])

    def lock_widgets(self):
        return [self.select_btn, self.options, self.process_btn]

    def on_process(self):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return
        source, fmt = self.selected_file_path, self.options.get_format()
        output, overwrite = self.ask_save_path(source, "_converted", fmt)
        if not output:
            return
        bitrate = self.options.get_bitrate()
        self.start_job(lambda progress, cancel: self.processor.convert_format(
            source, output, fmt, progress, bitrate=bitrate, cancel=cancel, overwrite=overwrite),
            self.processing_finished, running_text="Converting...")


class MergerView(BaseView):
    title = "Audio Merger"
    help_key = "merge"

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.selected_files: List[str] = []
        self.grid_rowconfigure(2, weight=1)
        self.setup_ui()

    def setup_ui(self):
        self.build_header(0)
        self.controls_frame = ctk.CTkFrame(self)
        self.controls_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.controls_frame.grid_columnconfigure(1, weight=1)
        self.add_btn = ctk.CTkButton(self.controls_frame, text="Add Files", command=self.add_files)
        self.add_btn.grid(row=0, column=0, padx=10, pady=10)
        self.clear_btn = ctk.CTkButton(self.controls_frame, text="Clear List",
                                       command=self.clear_files, fg_color="firebrick")
        self.clear_btn.grid(row=0, column=2, padx=10, pady=10)
        self.file_list_frame = ctk.CTkScrollableFrame(self, label_text="Files, in playing order")
        self.file_list_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")

        join = ctk.CTkFrame(self, fg_color="transparent")
        join.grid(row=3, column=0, padx=20, pady=(2, 2))
        ctk.CTkLabel(join, text="Join").pack(side="left", padx=(0, 6))
        self.join_combo = ctk.CTkComboBox(join, values=["Back to back", "Silent gap", "Crossfade"],
                                          state="readonly", width=150,
                                          command=lambda _: self.join_changed())
        self.join_combo.set("Back to back")
        self.join_combo.pack(side="left")
        self.join_seconds = ctk.CTkEntry(join, width=60, justify="center")
        self.join_seconds.insert(0, "1")
        self.join_unit = ctk.CTkLabel(join, text="seconds")
        self.options = OutputOptions(self, AUDIO_FORMATS, allow_same=False, default="mp3")
        self.options.grid(row=4, column=0, padx=20, pady=6)
        self.build_footer(5, [("merge_btn", "Merge & Save As...", self.on_process, True)])

    def join_changed(self):
        if self.join_combo.get() == "Back to back":
            self.join_seconds.pack_forget()
            self.join_unit.pack_forget()
        else:
            self.join_seconds.pack(side="left", padx=(10, 4))
            self.join_unit.pack(side="left")

    def join_options(self):
        """{'gap_ms': ..} or {'crossfade_ms': ..}; raises ValueError for a bad number."""
        mode = self.join_combo.get()
        if mode == "Back to back":
            return {}
        try:
            seconds = float(self.join_seconds.get().strip().replace(",", "."))
            if not 0 < seconds <= 30:
                raise ValueError
        except ValueError:
            raise ValueError("Enter the gap or crossfade length in seconds (0.1 to 30).")
        key = "gap_ms" if mode == "Silent gap" else "crossfade_ms"
        return {key: round(seconds * 1000)}

    def lock_widgets(self):
        return [self.add_btn, self.clear_btn, self.options, self.merge_btn, self.join_seconds]

    def set_busy(self, busy):
        super().set_busy(busy)
        self.join_combo.configure(state="disabled" if busy else "readonly")
        self.update_file_list_display()

    def move_file(self, index, step):
        target = index + step
        if 0 <= index < len(self.selected_files) and 0 <= target < len(self.selected_files):
            files = self.selected_files
            files[index], files[target] = files[target], files[index]
            self.update_file_list_display()

    def add_files(self):
        filenames = filedialog.askopenfilenames(filetypes=MEDIA_TYPES)
        if filenames:
            self.selected_files.extend(filenames)
            self.update_file_list_display()
            self.status_label.configure(text=f"Added {len(filenames)} files.", text_color="gray")

    def clear_files(self):
        self.selected_files.clear()
        self.update_file_list_display()
        self.status_label.configure(text="List cleared.", text_color="gray")

    def remove_file(self, index):
        if 0 <= index < len(self.selected_files):
            removed = self.selected_files.pop(index)
            self.update_file_list_display()
            self.status_label.configure(text=f"Removed: {os.path.basename(removed)}",
                                        text_color="gray")

    def update_file_list_display(self):
        for widget in self.file_list_frame.winfo_children():
            widget.destroy()
        for idx, file_path in enumerate(self.selected_files):
            row_frame = ctk.CTkFrame(self.file_list_frame, fg_color="transparent")
            row_frame.pack(fill="x", pady=2)
            ctk.CTkLabel(row_frame, text=f"{idx + 1}. {os.path.basename(file_path)}",
                         anchor="w").pack(side="left", padx=5, expand=True, fill="x")
            state = "disabled" if self.busy else "normal"
            icon_button(row_frame, "close", lambda i=idx: self.remove_file(i), size=14,
                        fg_color="transparent", hover_color=("#f2c4c4", "#5a2626"),
                        state=state).pack(side="right", padx=5)
            last = len(self.selected_files) - 1
            tip(icon_button(row_frame, "down", lambda i=idx: self.move_file(i, 1), size=14,
                            state="disabled" if self.busy or idx == last else "normal"),
                "merge.down").pack(side="right", padx=2)
            tip(icon_button(row_frame, "up", lambda i=idx: self.move_file(i, -1), size=14,
                            state="disabled" if self.busy or idx == 0 else "normal"),
                "merge.up").pack(side="right", padx=2)

    def on_process(self):
        if len(self.selected_files) < 2:
            messagebox.showwarning("Warning", "Please select at least 2 audio files to merge.")
            return
        try:
            join = self.join_options()
        except ValueError as exc:
            messagebox.showwarning("Merge", str(exc))
            return
        sources = self.selected_files.copy()
        ext = self.options.get_format()
        folder = os.path.dirname(sources[0])
        output, overwrite = self.ask_save_path(os.path.join(folder, "merged_output"), "", ext)
        if not output:
            return
        bitrate = self.options.get_bitrate()
        self.start_job(lambda progress, cancel: self.processor.merge_audio_files(
            sources, output, progress, bitrate=bitrate, cancel=cancel, overwrite=overwrite,
            **join),
            self.processing_finished, running_text="Merging...")


VIDEO_CHOICE = "Video + audio (MP4 preferred)"


class DownloaderView(BaseView):
    title = "YouTube download"
    help_key = "youtube"

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.setup_ui()

    def setup_ui(self):
        self.build_header(0)
        self.input_frame = ctk.CTkFrame(self)
        self.input_frame.grid(row=1, column=0, padx=20, pady=16, sticky="ew")
        self.input_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.input_frame, text="YouTube URL:").grid(row=0, column=0, padx=10, pady=18)
        self.url_entry = ctk.CTkEntry(self.input_frame, placeholder_text="Paste your link here...")
        self.url_entry.grid(row=0, column=1, padx=10, pady=18, sticky="ew")
        self.options = OutputOptions(self, AUDIO_FORMATS, allow_same=False, default="mp3",
                                     extra=[VIDEO_CHOICE])
        self.options.grid(row=2, column=0, pady=8)
        self.choice = self.options.format_combo
        self.build_footer(3, [("download_btn", "Download & Save", self.on_download, True)])
        ctk.CTkLabel(self, text="Use a single recorded video you have permission to download.",
                     text_color="gray").grid(row=6, column=0, pady=10)
        self.banner = ctk.CTkFrame(self, fg_color=("#fbe9d0", "#3a3020"))
        ctk.CTkLabel(self.banner, text="YouTube downloads need Deno (about 42 MB), "
                                       "which isn't installed yet.").pack(side="left", padx=14, pady=10)
        ctk.CTkButton(self.banner, text="Install", width=100,
                      command=self.install_runtime).pack(side="right", padx=10, pady=8)
        self.refresh_runtime_banner()

    def refresh_runtime_banner(self):
        from trimtofit.utils.system_utils import find_tool
        if any(find_tool(n) for n in ("deno", "node", "qjs")):
            self.banner.grid_forget()
        else:
            self.banner.grid(row=7, column=0, padx=20, pady=6, sticky="ew")

    def install_runtime(self):
        self.winfo_toplevel().run_setup_check(["deno"])

    def lock_widgets(self):
        return [self.download_btn, self.url_entry, self.options]

    def on_download(self):
        try:
            url = canonical_url(self.url_entry.get().strip())
        except ValueError as exc:
            messagebox.showwarning("Check link", str(exc))
            return
        output_folder = filedialog.askdirectory(title="Select Download Folder")
        if not output_folder:
            return
        choice = self.options.get_format()
        mode = "video" if choice == VIDEO_CHOICE else choice
        bitrate = self.options.get_bitrate()
        self.start_job(
            lambda progress, cancel: self.processor.download_youtube(
                url, output_folder, mode, progress, bitrate=bitrate, cancel=cancel),
            self.download_finished,
            progress=lambda msg: self.status_label.configure(text=msg),
            running_text="Initializing...")

    def download_finished(self, success, message_or_path):
        if message_or_path is None:
            self.status_label.configure(text="Cancelled", text_color="gray")
        elif success:
            self.status_label.configure(text="Download Complete!", text_color="green")
            messagebox.showinfo("Success", f"Saved to:\n{message_or_path}")
        else:
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"Download failed:\n{message_or_path}")
