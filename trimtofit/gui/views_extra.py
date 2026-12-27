"""Batch, Tags and Record screens."""
import io
import os
from pathlib import Path
import tempfile
import time
from tkinter import filedialog, messagebox

import customtkinter as ctk

from trimtofit.core.audio_processor import Cancelled, check_cancel
from trimtofit.gui.effects_panel import EffectsPanel
from trimtofit.gui.views import (AUDIO_FORMATS, MEDIA_TYPES, BaseView, icon_button,
                                 run_in_background)
from trimtofit.gui.widgets import OutputOptions
from trimtofit.utils.timecode import format_time


class BatchView(BaseView):
    """Apply the same effects and output format to many files."""

    title = "Batch processing"
    help_key = "batch"

    def __init__(self, master, processor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.files = []
        self.output_folder = None
        self.grid_rowconfigure(2, weight=1)
        self.setup_ui()

    def setup_ui(self):
        self.build_header(0)
        top = ctk.CTkFrame(self)
        top.grid(row=1, column=0, padx=20, pady=8, sticky="ew")
        top.grid_columnconfigure(3, weight=1)
        self.add_btn = ctk.CTkButton(top, text="Add Files", width=110, command=self.add_files)
        self.add_btn.grid(row=0, column=0, padx=(10, 6), pady=10)
        self.clear_btn = ctk.CTkButton(top, text="Clear", width=80, fg_color="firebrick",
                                       command=self.clear_files)
        self.clear_btn.grid(row=0, column=1, padx=6)
        self.folder_btn = ctk.CTkButton(top, text="Output folder...", width=130,
                                        command=self.choose_folder)
        self.folder_btn.grid(row=0, column=2, padx=6)
        self.folder_label = ctk.CTkLabel(top, text="Saving next to each original", anchor="w",
                                         text_color="gray")
        self.folder_label.grid(row=0, column=3, padx=8, sticky="ew")
        ctk.CTkLabel(top, text="Name ends with").grid(row=0, column=4, padx=(6, 4))
        self.suffix = ctk.CTkEntry(top, width=90)
        self.suffix.insert(0, "_edited")
        self.suffix.grid(row=0, column=5, padx=(0, 10))

        self.tabs = ctk.CTkTabview(self, height=260)
        self.tabs.grid(row=2, column=0, padx=20, pady=(0, 4), sticky="nsew")
        files_tab = self.tabs.add("Files")
        fx_tab = self.tabs.add("Effects")
        files_tab.grid_columnconfigure(0, weight=1)
        files_tab.grid_rowconfigure(0, weight=1)
        self.list_frame = ctk.CTkScrollableFrame(files_tab)
        self.list_frame.grid(row=0, column=0, sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)
        self.effects = EffectsPanel(fx_tab)
        self.effects.pack(fill="both", expand=True)
        self.options = OutputOptions(self, AUDIO_FORMATS, allow_same=True)
        self.options.grid(row=3, column=0, padx=20, pady=6)
        self.build_footer(4, [("run_btn", "Process all", self.on_process, True)])
        self.refresh_list()

    def lock_widgets(self):
        return [self.add_btn, self.clear_btn, self.folder_btn, self.suffix, self.effects,
                self.options, self.run_btn]

    def set_busy(self, busy):
        super().set_busy(busy)
        self.refresh_list()

    def add_files(self):
        names = filedialog.askopenfilenames(filetypes=MEDIA_TYPES)
        for name in names:
            if name not in self.files:
                self.files.append(name)
        self.refresh_list()

    def clear_files(self):
        self.files.clear()
        self.refresh_list()

    def remove_file(self, index):
        if 0 <= index < len(self.files):
            self.files.pop(index)
            self.refresh_list()

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Save processed files in")
        if folder:
            self.output_folder = folder
            self.folder_label.configure(text=folder, text_color=("gray10", "gray90"))

    def refresh_list(self, results=None):
        for widget in self.list_frame.winfo_children():
            widget.destroy()
        if not self.files:
            ctk.CTkLabel(self.list_frame, text="Add the files you want to process.",
                         text_color="gray").grid(row=0, column=0, pady=16)
        for i, path in enumerate(self.files):
            row = ctk.CTkFrame(self.list_frame, fg_color="transparent")
            row.grid(row=i, column=0, sticky="ew", pady=1)
            row.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(row, text=f"{i + 1}. {os.path.basename(path)}", anchor="w"
                         ).grid(row=0, column=0, sticky="ew", padx=6)
            state = (results or {}).get(path)
            if state:
                ok = state == "done"
                ctk.CTkLabel(row, text="Done" if ok else state, text_color="green" if ok else "#e0645c",
                             anchor="e", wraplength=380).grid(row=0, column=1, padx=8)
            icon_button(row, "close", lambda i=i: self.remove_file(i), size=14,
                        fg_color="transparent", hover_color=("#f2c4c4", "#5a2626"),
                        state="disabled" if self.busy else "normal").grid(row=0, column=2, padx=4)

    def on_process(self):
        if not self.files:
            messagebox.showwarning("Batch", "Add some files first.")
            return
        if self.effects.invalid:
            messagebox.showwarning("Batch", "Fix the values outlined in red first.")
            return
        fx = self.effects.get()
        suffix = self.suffix.get().strip()
        if not suffix and not self.output_folder:
            messagebox.showwarning("Batch", "Add a name ending or choose another output folder, "
                                            "so the originals are not replaced.")
            return
        files, folder = list(self.files), self.output_folder
        bitrate = self.options.get_bitrate()
        effects = fx if fx.active() else None
        exts = {src: self.options.get_format(src) for src in files}   # read Tk on this thread
        results = {}

        def work(progress, cancel):
            for i, src in enumerate(files):
                check_cancel(cancel)
                progress((i / len(files), f"File {i + 1} of {len(files)}: {Path(src).name}"))
                ext = exts[src]
                out = Path(folder or Path(src).parent) / f"{Path(src).stem}{suffix}.{ext}"
                try:
                    self.processor.process_audio(
                        src, out, [], False,
                        lambda v, i=i: progress(((i + v) / len(files), None)),
                        effects=effects, bitrate=bitrate, cancel=cancel)
                    results[src] = "done"
                except Cancelled:
                    raise
                except Exception as exc:
                    results[src] = str(exc).splitlines()[-1][:200] or "Failed"
            return results

        def show(value):
            fraction, text = value
            self.progress_bar.set(fraction)
            if text:
                self.status_label.configure(text=text)

        self.start_job(work, lambda ok, value: self.finished(ok, value, results), progress=show,
                       running_text="Starting...")

    def finished(self, ok, value, results):
        self.refresh_list(results)
        if value is None:
            done = sum(1 for v in results.values() if v == "done")
            self.status_label.configure(text=f"Cancelled after {done} files", text_color="gray")
            return
        if not ok:
            return super().processing_finished(ok, value)
        failed = [p for p, v in results.items() if v != "done"]
        self.progress_bar.set(1)
        if failed:
            self.status_label.configure(text=f"{len(results) - len(failed)} done, {len(failed)} failed",
                                        text_color="#e0645c")
            messagebox.showwarning("Batch", f"{len(failed)} file(s) could not be processed. "
                                            "See the list for the reason.")
        else:
            self.status_label.configure(text=f"All {len(results)} files done", text_color="green")
            messagebox.showinfo("Batch", f"All {len(results)} files were processed.")


class TagsView(BaseView):
    """Edit title, artist, album... and the cover picture of one file."""

    title = "Tags & cover"
    help_key = "tags"

    def __init__(self, master, processor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.cover_image = None
        self.setup_ui()

    def setup_ui(self):
        from trimtofit.core.tags import FIELDS, LABELS
        self.build_header(0)
        self.build_file_picker(1)
        self.select_btn.configure(text="Select MP3 / FLAC / M4A / OGG")
        body = ctk.CTkFrame(self)
        body.grid(row=2, column=0, padx=20, pady=8, sticky="ew")
        body.grid_columnconfigure(1, weight=1)
        self.entries = {}
        for i, field in enumerate(FIELDS):
            ctk.CTkLabel(body, text=LABELS[field], anchor="w", width=100).grid(
                row=i, column=0, padx=(14, 6), pady=4, sticky="w")
            entry = ctk.CTkEntry(body)
            entry.grid(row=i, column=1, padx=6, pady=4, sticky="ew")
            self.entries[field] = entry
        cover = ctk.CTkFrame(body, fg_color="transparent")
        cover.grid(row=0, column=2, rowspan=len(FIELDS), padx=16, pady=8, sticky="n")
        self.cover_label = ctk.CTkLabel(cover, text="No cover", width=180, height=180,
                                        fg_color=("gray80", "gray20"), corner_radius=8)
        self.cover_label.pack()
        self.change_cover_btn = ctk.CTkButton(cover, text="Change cover...", width=180,
                                              command=self.change_cover)
        self.change_cover_btn.pack(pady=(10, 4))
        self.remove_cover_btn = ctk.CTkButton(cover, text="Remove cover", width=180,
                                              fg_color="gray35", hover_color="gray30",
                                              command=lambda: self.apply_cover(None))
        self.remove_cover_btn.pack()
        self.build_footer(3, [("save_btn", "Save tags", self.save_tags, True)])
        self.set_editing("disabled")

    def lock_widgets(self):
        return [self.select_btn, self.save_btn, self.change_cover_btn, self.remove_cover_btn,
                *self.entries.values()]

    def set_editing(self, state):
        for widget in (self.save_btn, self.change_cover_btn, self.remove_cover_btn,
                       *self.entries.values()):
            widget.configure(state=state)

    def select_file_dialog(self):
        return filedialog.askopenfilename(filetypes=(
            ("Tagged audio", "*.mp3 *.flac *.m4a *.mp4 *.ogg *.opus"), ("All files", "*.*")))

    def set_file(self, filename):
        from trimtofit.core.tags import read_tags
        try:
            values = read_tags(filename)
        except Exception as exc:
            messagebox.showerror("Tags", f"Cannot read tags:\n{exc}")
            return
        super().set_file(filename)
        self.set_editing("normal")
        for field, entry in self.entries.items():
            entry.delete(0, "end")
            entry.insert(0, values.get(field, ""))
        self.show_cover()

    def show_cover(self):
        from PIL import Image
        from trimtofit.core.tags import read_cover
        cover = read_cover(self.selected_file_path)
        if cover:
            try:
                img = Image.open(io.BytesIO(cover[0]))
                img.thumbnail((180, 180))
                self.cover_image = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
                self.cover_label.configure(image=self.cover_image, text="")
                return
            except Exception:
                pass
        self.cover_image = None
        self.cover_label.configure(image=None, text="No cover")

    def change_cover(self):
        image = filedialog.askopenfilename(filetypes=(("Pictures", "*.jpg *.jpeg *.png"),))
        if image:
            self.apply_cover(image)

    def apply_cover(self, image):
        from trimtofit.core.tags import set_cover
        try:
            set_cover(self.selected_file_path, image)
        except Exception as exc:
            messagebox.showerror("Cover", str(exc))
            return
        self.show_cover()
        self.status_label.configure(text="Cover removed" if image is None else "Cover saved",
                                    text_color="green")

    def save_tags(self):
        from trimtofit.core.tags import write_tags
        values = {field: entry.get().strip() for field, entry in self.entries.items()}
        try:
            write_tags(self.selected_file_path, values)
        except Exception as exc:
            messagebox.showerror("Tags", f"Could not save the tags:\n{exc}")
            return
        self.status_label.configure(text=f"Tags saved to {os.path.basename(self.selected_file_path)}",
                                    text_color="green")
        messagebox.showinfo("Tags", "Tags saved.")


class RecordView(BaseView):
    """Record from a microphone, then save it or open it in the Trim editor."""

    title = "Record"
    help_key = "record"

    def __init__(self, master, processor, open_in_editor=None, **kwargs):
        super().__init__(master, processor, **kwargs)
        from trimtofit.core.recorder import Recorder
        self.recorder = Recorder()
        self.open_in_editor = open_in_editor
        self.take = None
        self._dir = tempfile.TemporaryDirectory(prefix="TrimToFit-rec-", ignore_cleanup_errors=True)
        self.grid_rowconfigure(3, weight=1)
        self.setup_ui()

    def setup_ui(self):
        self.build_header(0)
        top = ctk.CTkFrame(self)
        top.grid(row=1, column=0, padx=20, pady=8, sticky="ew")
        ctk.CTkLabel(top, text="Microphone").pack(side="left", padx=(14, 6), pady=12)
        self.device_combo = ctk.CTkComboBox(top, values=["Default microphone"], state="readonly",
                                            width=300)
        self.device_combo.pack(side="left")
        self.refresh_btn = ctk.CTkButton(top, text="Refresh", width=80, fg_color="gray35",
                                         hover_color="gray30", command=self.load_devices)
        self.refresh_btn.pack(side="left", padx=8)
        self.stereo = ctk.CTkCheckBox(top, text="Stereo")
        self.stereo.pack(side="left", padx=8)

        mid = ctk.CTkFrame(self)
        mid.grid(row=2, column=0, padx=20, pady=8, sticky="ew")
        self.rec_btn = ctk.CTkButton(mid, text="Record", width=150, height=46,
                                     image=icon_image("dot", "#ffffff"), font=("Roboto", 16, "bold"),
                                     fg_color="#c0392b", hover_color="#a93226", command=self.toggle)
        self.rec_btn.pack(side="left", padx=14, pady=14)
        self.timer = ctk.CTkLabel(mid, text="0:00.0", font=("Consolas", 28))
        self.timer.pack(side="left", padx=12)
        meter = ctk.CTkFrame(mid, fg_color="transparent")
        meter.pack(side="left", fill="x", expand=True, padx=14)
        ctk.CTkLabel(meter, text="Level", text_color="gray").pack(anchor="w")
        self.meter = ctk.CTkProgressBar(meter, progress_color="#43c07f")
        self.meter.pack(fill="x")
        self.meter.set(0)

        import tkinter as tk
        self.canvas = tk.Canvas(self, bg="#1d1e20", highlightthickness=0, height=160)
        self.canvas.grid(row=3, column=0, padx=20, pady=8, sticky="nsew")

        after = ctk.CTkFrame(self, fg_color="transparent")
        after.grid(row=4, column=0, padx=20, pady=(4, 0))
        self.editor_btn = ctk.CTkButton(after, text="Open in Trim editor", width=170,
                                        command=self.to_editor)
        self.editor_btn.pack(side="left", padx=6)
        self.discard_btn = ctk.CTkButton(after, text="Discard", width=100, fg_color="gray35",
                                         hover_color="gray30", command=self.discard)
        self.discard_btn.pack(side="left", padx=6)
        self.options = OutputOptions(after, AUDIO_FORMATS, allow_same=False, default="mp3")
        self.options.pack(side="left", padx=(20, 0))
        self.build_footer(5, [("save_btn", "Save As...", self.save, True)])
        self.status_label.configure(text="Choose a microphone and press Record.")
        self.set_take_buttons("disabled")
        self.load_devices()

    def lock_widgets(self):
        return [self.save_btn, self.editor_btn, self.discard_btn, self.options, self.rec_btn]

    def load_devices(self):
        from trimtofit.core.recorder import input_devices
        self.devices = input_devices()
        names = [self.clean(name) for _, name in self.devices] or ["No microphone found"]
        self.device_combo.configure(values=names)
        self.device_combo.set(names[0])

    @staticmethod
    def clean(name):
        name = name.replace("\ufffd", "").strip()
        return "System default microphone" if name.startswith("Microsoft Sound Mapper") else name

    def set_take_buttons(self, state):
        for widget in (self.save_btn, self.editor_btn, self.discard_btn):
            widget.configure(state=state)

    def toggle(self):
        if self.recorder.recording:
            self.stop()
        else:
            self.start()

    def start(self):
        if not self.devices:
            messagebox.showwarning("Record", "No microphone was found. Connect one and click Refresh.")
            return
        names = [self.clean(n) for _, n in self.devices]
        device = self.devices[names.index(self.device_combo.get())][0]
        path = Path(self._dir.name) / f"recording-{time.strftime('%Y%m%d-%H%M%S')}.wav"
        try:
            self.recorder.start(path, device, 2 if self.stereo.get() else 1)
        except Exception as exc:
            messagebox.showerror(
                "Record", f"Could not start recording:\n{exc}\n\nIf this keeps happening, open "
                          "Windows Settings > Privacy & security > Microphone and allow desktop "
                          "apps to use the microphone.")
            return
        self.take = None
        self.set_take_buttons("disabled")
        for widget in (self.device_combo, self.refresh_btn, self.stereo):
            widget.configure(state="disabled")
        self.rec_btn.configure(text="Stop", image=icon_image("stop", "#ffffff"))
        self.status_label.configure(text="Recording...", text_color="#e0645c")
        self.tick()

    def stop(self):
        try:
            self.take = self.recorder.stop()
        except Exception as exc:
            messagebox.showerror("Record", str(exc))
            self.take = None
        self.rec_btn.configure(text="Record", image=icon_image("dot", "#ffffff"))
        self.device_combo.configure(state="readonly")
        for widget in (self.refresh_btn, self.stereo):
            widget.configure(state="normal")
        self.meter.set(0)
        if self.take:
            self.set_take_buttons("normal")
            self.status_label.configure(
                text=f"Recorded {format_time(self.recorder.elapsed_ms)}. Save it or open it in "
                     "the Trim editor.", text_color="green")

    def tick(self):
        if not self.recorder.recording:
            return
        self.timer.configure(text=format_time(self.recorder.elapsed_ms)[:-2])
        self.meter.set(min(1., self.recorder.level))
        self.draw()
        self.after(60, self.tick)

    def draw(self):
        c = self.canvas
        c.delete("all")
        w, h = max(1, c.winfo_width()), max(1, c.winfo_height())
        peaks = self.recorder.peaks[-(w // 3):]
        mid = h / 2
        for i, p in enumerate(peaks):
            x = w - (len(peaks) - i) * 3
            half = max(1, p * (h / 2 - 6))
            c.create_line(x, mid - half, x, mid + half, fill="#e0645c", width=2)

    def to_editor(self):
        if self.take and self.open_in_editor:
            self.open_in_editor(str(self.take))

    def discard(self):
        if self.take:
            Path(self.take).unlink(missing_ok=True)
        self.take = None
        self.set_take_buttons("disabled")
        self.canvas.delete("all")
        self.timer.configure(text="0:00.0")
        self.status_label.configure(text="Recording discarded.", text_color="gray")

    def save(self):
        if not self.take:
            return
        ext = self.options.get_format()
        folder = os.path.expanduser("~/Music") if os.path.isdir(os.path.expanduser("~/Music")) else None
        source = os.path.join(folder or os.path.expanduser("~"), Path(self.take).stem)
        output, overwrite = self.ask_save_path(source, "", ext)
        if not output:
            return
        take, bitrate = self.take, self.options.get_bitrate()
        self.start_job(lambda progress, cancel: self.processor.convert_format(
            take, output, ext, progress, bitrate=bitrate, cancel=cancel, overwrite=overwrite),
            self.processing_finished, running_text="Saving...")

    def stop_all(self):
        if self.recorder.recording:
            self.recorder.stop()


def icon_image(name, color):
    from trimtofit.gui.icons import icon
    return icon(name, light=color, dark=color, size=16)
