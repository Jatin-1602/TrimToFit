import customtkinter as ctk
import os
import threading
import tempfile
from queue import SimpleQueue, Empty
from pathlib import Path
from trimtofit.core.audio_processor import FORMATS
from trimtofit.core.youtube import canonical_url
from tkinter import filedialog, messagebox
from typing import List, Dict, Any, Optional

from trimtofit.gui.widgets import TimeInputFrame
from trimtofit.core.audio_processor import AudioProcessor


def open_utils_safe(path: str):
    import sys
    import subprocess

    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.call(["open", path])
        else:
            subprocess.call(["xdg-open", path])
    except Exception as e:
        print(f"Error opening file: {e}")


def audio_ext(path):
    suffix = Path(path).suffix.lower()
    return suffix if suffix[1:] in FORMATS else '.mp3'


class BaseView(ctk.CTkFrame):
    """
    Base class for application views to share common functionality.
    """

    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, **kwargs)
        self.processor = processor
        self.selected_file_path: Optional[str] = None

        self.grid_columnconfigure(0, weight=1)

    def start_job(self, operation, finished, progress=None):
        """All Tk access, including error handling, stays on the event thread."""
        events = SimpleQueue()

        def worker():
            try:
                result = operation(lambda value: events.put(('progress', value)))
            except Exception as exc:
                events.put(('error', str(exc)))
            else:
                events.put(('success', result))

        def poll():
            try:
                while True:
                    kind, value = events.get_nowait()
                    if kind != 'progress':
                        finished(kind == 'success', value)
                        return
                    if progress:
                        progress(value)
            except Empty:
                self.after(80, poll)

        threading.Thread(target=worker, daemon=True).start()
        self.after(80, poll)

    def select_file_dialog(self):
        filetypes = (
            ("Audio or video", "*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.opus *.mp4 *.webm *.mov *.mkv *.3gp"),
            ("All files", "*.*"),
        )
        return filedialog.askopenfilename(filetypes=filetypes)

    def processing_finished(
        self, success: bool, message_or_path: str, is_preview: bool = False
    ):
        pass  # To be overridden


class TrimView(BaseView):
    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.range_rows: List[Dict[str, Any]] = []

        # We need row 2 to expand (range list)
        self.grid_rowconfigure(2, weight=1)

        self.setup_ui()

    def setup_ui(self):
        # --- Header ---
        self.header_label = ctk.CTkLabel(
            self, text="Trim Audio", font=("Roboto", 24, "bold")
        )
        self.header_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        # --- File Selection ---
        self.file_frame = ctk.CTkFrame(self)
        self.file_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.file_frame.grid_columnconfigure(1, weight=1)

        self.select_btn = ctk.CTkButton(
            self.file_frame, text="Select Audio / Video", command=self.select_file
        )
        self.select_btn.grid(row=0, column=0, padx=10, pady=10)

        self.file_label = ctk.CTkLabel(
            self.file_frame, text="No file selected", text_color="gray"
        )
        self.file_label.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        # --- Dynamic Range List ---
        self.ranges_container = ctk.CTkFrame(self, fg_color="transparent")
        self.ranges_container.grid(row=2, column=0, padx=20, pady=5, sticky="nsew")
        self.ranges_container.grid_rowconfigure(1, weight=1)
        self.ranges_container.grid_columnconfigure(0, weight=1)

        # Header
        self.ranges_header = ctk.CTkFrame(
            self.ranges_container, height=30, fg_color="transparent"
        )
        self.ranges_header.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        ctk.CTkLabel(
            self.ranges_header, text="Time selections", font=("Roboto", 14, "bold")
        ).pack(side="left")

        self.add_btn = ctk.CTkButton(
            self.ranges_header,
            text="Add Range",
            width=120,
            command=self.add_range_row,
            fg_color="green",
            hover_color="darkgreen",
        )
        self.add_btn.pack(side="right")

        # Scrollable Frame
        self.scroll_frame = ctk.CTkScrollableFrame(
            self.ranges_container, label_text="Time Ranges (Start -> End)"
        )
        self.scroll_frame.grid(row=1, column=0, sticky="nsew")
        self.scroll_frame.grid_columnconfigure(0, weight=1)
        # Add initial row
        self.add_range_row()

        # --- Processing Mode ---
        self.mode_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.mode_frame.grid(row=3, column=0, padx=20, pady=(5, 5), sticky="ew")

        self.mode_var = ctk.StringVar(value="remove")

        self.remove_radio = ctk.CTkRadioButton(
            self.mode_frame,
            text="Remove Selected Ranges",
            variable=self.mode_var,
            value="remove",
        )
        self.remove_radio.pack(side="left", padx=20)

        self.keep_radio = ctk.CTkRadioButton(
            self.mode_frame,
            text="Keep Only Selected Ranges",
            variable=self.mode_var,
            value="keep",
        )
        self.keep_radio.pack(side="left", padx=20)

        # --- Actions & Progress ---
        self.action_frame = ctk.CTkFrame(self)
        self.action_frame.grid(row=4, column=0, padx=20, pady=10, sticky="ew")
        self.action_frame.grid_columnconfigure((0, 1), weight=1)

        self.preview_btn = ctk.CTkButton(
            self.action_frame,
            text="Preview / Check",
            command=self.on_preview,
            height=40,
            font=("Roboto", 14),
        )
        self.preview_btn.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

        self.save_btn = ctk.CTkButton(
            self.action_frame,
            text="Save Final Audio",
            command=self.on_save,
            height=40,
            font=("Roboto", 14, "bold"),
        )
        self.save_btn.grid(row=0, column=1, padx=10, pady=10, sticky="ew")

        self.progress_bar = ctk.CTkProgressBar(self)
        self.progress_bar.grid(row=5, column=0, padx=20, pady=(10, 5), sticky="ew")
        self.progress_bar.set(0)

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.grid(row=6, column=0, padx=20, pady=(0, 5))

    def select_file(self):
        filename = self.select_file_dialog()
        if filename:
            self.selected_file_path = filename
            self.file_label.configure(
                text=os.path.basename(filename), text_color=("black", "white")
            )
            self.status_label.configure(text=f"Selected: {os.path.basename(filename)}")

    def add_range_row(self):
        row_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        row_frame.pack(fill="x", pady=5)
        row_frame.grid_columnconfigure((0, 2), weight=1)
        row_frame.grid_columnconfigure(1, weight=0)
        row_frame.grid_columnconfigure(3, weight=0)

        start_input = TimeInputFrame(row_frame)
        start_input.grid(row=0, column=0, padx=5)

        ctk.CTkLabel(row_frame, text="to").grid(row=0, column=1, padx=5)

        end_input = TimeInputFrame(row_frame)
        end_input.grid(row=0, column=2, padx=5)

        remove_btn = ctk.CTkButton(
            row_frame,
            text="Remove",
            width=80,
            fg_color="darkred",
            hover_color="#800000",
            command=lambda f=row_frame: self.remove_range_row(f),
        )
        remove_btn.grid(row=0, column=3, padx=(10, 5))

        self.range_rows.append(
            {"frame": row_frame, "start": start_input, "end": end_input,
             "remove": remove_btn}
        )

    def remove_range_row(self, frame_to_remove):
        self.range_rows = [r for r in self.range_rows if r["frame"] != frame_to_remove]
        frame_to_remove.destroy()

    def get_ranges_in_ms(self):
        ranges = []
        for row in self.range_rows:
            start_ms = row["start"].get_milliseconds()
            end_ms = row["end"].get_milliseconds()
            if start_ms == end_ms == 0:
                continue
            if start_ms >= end_ms:
                return []
            ranges.append((start_ms, end_ms))
        return ranges

    def on_preview(self):
        self.start_processing_thread(is_preview=True)

    def on_save(self):
        self.start_processing_thread(is_preview=False)

    def start_processing_thread(self, is_preview=False):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return

        ranges = self.get_ranges_in_ms()
        if not ranges:
            messagebox.showwarning(
                "Warning", "Please ensure valid time ranges are set (Start < End)."
            )
            return

        self.set_ui_state("disabled")
        self.progress_bar.set(0)
        self.status_label.configure(
            text="Generating Preview..." if is_preview else "Processing & Saving...",
            text_color="#3B8ED0",
        )

        keep_selected = self.mode_var.get() == "keep"

        source = self.selected_file_path
        base = os.path.splitext(source)[0]
        if is_preview:
            if not hasattr(self, '_preview_dir'):
                self._preview_dir = tempfile.TemporaryDirectory(
                    prefix='TrimToFit-', ignore_cleanup_errors=True)
            output = os.path.join(self._preview_dir.name, "preview.mp3")
        else:
            output = f"{base}_trimmed{audio_ext(source)}"
        self.start_job(
            lambda progress: self.processor.process_audio(source, output, ranges, keep_selected, progress),
            lambda ok, value: self.processing_finished(ok, value, is_preview),
            self.progress_bar.set,
        )

    def set_ui_state(self, state):
        self.preview_btn.configure(state=state)
        self.save_btn.configure(state=state)
        self.select_btn.configure(state=state)
        self.add_btn.configure(state=state)
        self.remove_radio.configure(state=state)
        self.keep_radio.configure(state=state)
        for row in self.range_rows:
            row["start"].set_state(state)
            row["end"].set_state(state)
            row["remove"].configure(state=state)

    def processing_finished(self, success, message_or_path, is_preview):
        self.set_ui_state("normal")
        if success:
            self.progress_bar.set(1)
            if is_preview:
                self.status_label.configure(text="Preview Opened", text_color="green")
                open_utils_safe(message_or_path)
            else:
                self.status_label.configure(
                    text=f"Saved: {message_or_path}", text_color="green"
                )
                messagebox.showinfo("Success", f"Audio saved:\n{message_or_path}")
        else:
            self.status_label.configure(text="Error", text_color="red")
            self.progress_bar.set(0)
            messagebox.showerror("Error", f"An error occurred:\n{message_or_path}")


class SpeedView(BaseView):
    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.speed_var = ctk.DoubleVar(value=1.0)
        self.setup_ui()

    def setup_ui(self):
        # Header
        ctk.CTkLabel(self, text="Speed Control", font=("Roboto", 24, "bold")).grid(
            row=0, column=0, padx=20, pady=(20, 10)
        )

        # File Select
        self.file_frame = ctk.CTkFrame(self)
        self.file_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.file_frame.grid_columnconfigure(1, weight=1)

        self.select_btn = ctk.CTkButton(
            self.file_frame, text="Select Audio / Video", command=self.select_file
        )
        self.select_btn.grid(row=0, column=0, padx=10, pady=10)
        self.file_label = ctk.CTkLabel(
            self.file_frame, text="No file selected", text_color="gray"
        )
        self.file_label.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        # Slider
        self.slider_frame = ctk.CTkFrame(self)
        self.slider_frame.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
        self.slider_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.slider_frame, text="Speed Factor").pack(pady=(10, 0))
        self.slider = ctk.CTkSlider(
            self.slider_frame,
            from_=0.5,
            to=2.0,
            number_of_steps=30,
            variable=self.speed_var,
            command=self.update_label,
        )
        self.slider.pack(pady=10, padx=20, fill="x")

        self.speed_label = ctk.CTkLabel(self.slider_frame, text="Current Speed: 1.00x")
        self.speed_label.pack(pady=(0, 10))

        # Action
        self.process_btn = ctk.CTkButton(
            self,
            text="Process & Save Speed",
            command=self.on_process,
            height=40,
            font=("Roboto", 14, "bold"),
        )
        self.process_btn.grid(row=3, column=0, padx=20, pady=20, sticky="ew")

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.grid(row=4, column=0, padx=20, pady=5)

    def select_file(self):
        filename = self.select_file_dialog()
        if filename:
            self.selected_file_path = filename
            self.file_label.configure(
                text=os.path.basename(filename), text_color=("black", "white")
            )
            self.status_label.configure(text=f"Selected: {os.path.basename(filename)}")

    def update_label(self, value):
        self.speed_label.configure(text=f"Current Speed: {float(value):.2f}x")

    def on_process(self):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return

        self.process_btn.configure(state="disabled")
        self.status_label.configure(text="Processing...", text_color="#3B8ED0")

        source, speed = self.selected_file_path, float(self.speed_var.get())
        self.select_btn.configure(state="disabled")
        self.slider.configure(state="disabled")
        output = f"{os.path.splitext(source)[0]}_speed_{speed:.2f}x{audio_ext(source)}"
        self.start_job(lambda progress: self.processor.change_speed(source, output, speed, progress),
                       self.processing_finished)

    def processing_finished(self, success, message_or_path, is_preview=False):
        self.process_btn.configure(state="normal")
        self.select_btn.configure(state="normal")
        self.slider.configure(state="normal")
        if success:
            self.status_label.configure(
                text=f"Saved: {message_or_path}", text_color="green"
            )
            messagebox.showinfo("Success", f"Audio saved:\n{message_or_path}")
        else:
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"An error occurred:\n{message_or_path}")


class FormatView(BaseView):
    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.available_formats = ["mp3", "wav", "flac", "ogg", "m4a", "aac"]
        self.setup_ui()

    def setup_ui(self):
        # Header
        ctk.CTkLabel(self, text="Convert audio or extract a video soundtrack", font=("Roboto", 24, "bold")).grid(
            row=0, column=0, padx=20, pady=(20, 10)
        )

        # File Select
        self.file_frame = ctk.CTkFrame(self)
        self.file_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.file_frame.grid_columnconfigure(1, weight=1)

        self.select_btn = ctk.CTkButton(
            self.file_frame, text="Select Audio / Video", command=self.select_file
        )
        self.select_btn.grid(row=0, column=0, padx=10, pady=10)
        self.file_label = ctk.CTkLabel(
            self.file_frame, text="No file selected", text_color="gray"
        )
        self.file_label.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        # Format Options
        self.format_frame = ctk.CTkFrame(self)
        self.format_frame.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
        self.format_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self.format_frame, text="Target Format").pack(pady=(10, 0))
        self.format_combo = ctk.CTkComboBox(
            self.format_frame, values=self.available_formats, state="readonly"
        )
        self.format_combo.set("mp3")
        self.format_combo.pack(pady=10)

        # Action
        self.process_btn = ctk.CTkButton(
            self,
            text="Convert Format",
            command=self.on_process,
            height=40,
            font=("Roboto", 14, "bold"),
        )
        self.process_btn.grid(row=3, column=0, padx=20, pady=20, sticky="ew")

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.grid(row=4, column=0, padx=20, pady=5)

    def select_file(self):
        filename = self.select_file_dialog()
        if filename:
            self.selected_file_path = filename
            self.file_label.configure(
                text=os.path.basename(filename), text_color=("black", "white")
            )
            self.status_label.configure(text=f"Selected: {os.path.basename(filename)}")

    def on_process(self):
        if not self.selected_file_path:
            messagebox.showwarning("Warning", "Please select an audio file first.")
            return

        self.process_btn.configure(state="disabled")
        self.status_label.configure(text="Converting...", text_color="#3B8ED0")

        source, fmt = self.selected_file_path, self.format_combo.get()
        self.select_btn.configure(state="disabled")
        self.format_combo.configure(state="disabled")
        output = f"{os.path.splitext(source)[0]}_converted.{fmt}"
        self.start_job(lambda progress: self.processor.convert_format(source, output, fmt, progress),
                       self.processing_finished)

    def processing_finished(self, success, message_or_path, is_preview=False):
        self.process_btn.configure(state="normal")
        self.select_btn.configure(state="normal")
        self.format_combo.configure(state="readonly")
        if success:
            self.status_label.configure(
                text=f"Saved: {message_or_path}", text_color="green"
            )
            messagebox.showinfo("Success", f"Audio saved:\n{message_or_path}")
        else:
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"An error occurred:\n{message_or_path}")


class MergerView(BaseView):
    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.selected_files: List[str] = []
        self.busy = False

        self.grid_rowconfigure(2, weight=1)  # Listbox expands
        self.grid_columnconfigure(0, weight=1)

        self.setup_ui()

    def setup_ui(self):
        # --- Header ---
        self.header_label = ctk.CTkLabel(
            self, text="Audio Merger", font=("Roboto", 24, "bold")
        )
        self.header_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        # --- Controls ---
        self.controls_frame = ctk.CTkFrame(self)
        self.controls_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        self.controls_frame.grid_columnconfigure(1, weight=1)

        self.add_btn = ctk.CTkButton(
            self.controls_frame, text="Add Files", command=self.add_files
        )
        self.add_btn.grid(row=0, column=0, padx=10, pady=10)

        self.clear_btn = ctk.CTkButton(
            self.controls_frame,
            text="Clear List",
            command=self.clear_files,
            fg_color="firebrick",
        )
        self.clear_btn.grid(row=0, column=2, padx=10, pady=10)

        # --- File List ---
        self.file_list_frame = ctk.CTkScrollableFrame(self, label_text="Selected Files")
        self.file_list_frame.grid(row=2, column=0, padx=20, pady=10, sticky="nsew")

        # --- Action ---
        self.merge_btn = ctk.CTkButton(
            self,
            text="Merge & Save",
            command=self.on_process,
            height=40,
            font=("Roboto", 14, "bold"),
        )
        self.merge_btn.grid(row=3, column=0, padx=20, pady=20, sticky="ew")

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.grid(row=4, column=0, padx=20, pady=5)

    def add_files(self):
        filetypes = (
            ("Audio or video", "*.mp3 *.wav *.ogg *.flac *.m4a *.aac *.opus *.mp4 *.webm *.mov *.mkv *.3gp"),
            ("All files", "*.*"),
        )
        filenames = filedialog.askopenfilenames(filetypes=filetypes)
        if filenames:
            self.selected_files.extend(filenames)
            self.update_file_list_display()
            self.status_label.configure(text=f"Added {len(filenames)} files.")

    def clear_files(self):
        self.selected_files.clear()
        self.update_file_list_display()
        self.status_label.configure(text="List cleared.")

    def remove_file(self, index):
        if 0 <= index < len(self.selected_files):
            removed = self.selected_files.pop(index)
            self.update_file_list_display()
            self.status_label.configure(text=f"Removed: {os.path.basename(removed)}")

    def update_file_list_display(self):
        # Clear existing widgets
        for widget in self.file_list_frame.winfo_children():
            widget.destroy()

        for idx, file_path in enumerate(self.selected_files):
            # Row container
            row_frame = ctk.CTkFrame(self.file_list_frame, fg_color="transparent")
            row_frame.pack(fill="x", pady=2)

            # Label
            lbl = ctk.CTkLabel(
                row_frame,
                text=f"{idx + 1}. {os.path.basename(file_path)}",
                anchor="w",
            )
            lbl.pack(side="left", padx=5, expand=True, fill="x")

            # Delete Button
            del_btn = ctk.CTkButton(
                row_frame,
                text="❌",
                width=30,
                height=30,
                fg_color="transparent",
                text_color="red",
                hover_color=("gray90", "gray20"),
                command=lambda i=idx: self.remove_file(i),
                state="disabled" if self.busy else "normal",
            )
            del_btn.pack(side="right", padx=5)

    def on_process(self):
        if len(self.selected_files) < 2:
            messagebox.showwarning(
                "Warning", "Please select at least 2 audio files to merge."
            )
            return

        self.set_busy(True)
        self.status_label.configure(text="Merging...", text_color="#3B8ED0")

        sources = self.selected_files.copy()
        output = os.path.join(os.path.dirname(sources[0]), "merged_output.mp3")
        self.start_job(lambda progress: self.processor.merge_audio_files(sources, output, progress),
                       self.processing_finished)

    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for button in (self.merge_btn, self.add_btn, self.clear_btn):
            button.configure(state=state)
        self.update_file_list_display()

    def processing_finished(self, success, message_or_path, is_preview=False):
        self.set_busy(False)
        if success:
            self.status_label.configure(
                text=f"Saved: {message_or_path}", text_color="green"
            )
            messagebox.showinfo(
                "Success", f"Audio merged and saved:\n{message_or_path}"
            )
        else:
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"An error occurred:\n{message_or_path}")


class DownloaderView(BaseView):
    def __init__(self, master, processor: AudioProcessor, **kwargs):
        super().__init__(master, processor, **kwargs)
        self.grid_columnconfigure(0, weight=1)
        self.setup_ui()

    def setup_ui(self):
        # Header
        self.header_label = ctk.CTkLabel(
            self, text="YouTube download", font=("Roboto", 24, "bold")
        )
        self.header_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        # URL Input
        self.input_frame = ctk.CTkFrame(self)
        self.input_frame.grid(row=1, column=0, padx=20, pady=20, sticky="ew")
        self.input_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(self.input_frame, text="YouTube URL:").grid(
            row=0, column=0, padx=10, pady=20
        )

        self.url_entry = ctk.CTkEntry(
            self.input_frame, placeholder_text="Paste your link here..."
        )
        self.url_entry.grid(row=0, column=1, padx=10, pady=20, sticky="ew")

        self.choice = ctk.CTkComboBox(self, state="readonly", width=300,
            values=["MP3", "M4A", "AAC", "WAV", "FLAC", "OGG", "Video + audio (MP4 preferred)"])
        self.choice.set("MP3")
        self.choice.grid(row=2, column=0, pady=10)
        ctk.CTkLabel(self, text="Use a single recorded video you have permission to download.").grid(
            row=5, column=0, pady=15)
        self.download_btn = ctk.CTkButton(
            self,
            text="Download & Save",
            command=self.on_download,
            height=40,
            font=("Roboto", 14, "bold"),
        )
        self.download_btn.grid(row=3, column=0, padx=20, pady=10, sticky="ew")

        # Status
        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.grid(row=4, column=0, padx=20, pady=5)

    def on_download(self):
        url = self.url_entry.get().strip()
        try:
            url = canonical_url(url)
        except ValueError as exc:
            messagebox.showwarning("Check link", str(exc))
            return

        # Let user choose output folder
        output_folder = filedialog.askdirectory(title="Select Download Folder")
        if not output_folder:
            return

        self.download_btn.configure(state="disabled")
        self.url_entry.configure(state="disabled")
        self.status_label.configure(text="Initializing...", text_color="#3B8ED0")

        mode = self.choice.get().split()[0].lower()
        self.choice.configure(state="disabled")
        self.start_job(
            lambda progress: self.processor.download_youtube(url, output_folder, mode, progress),
            self.download_finished,
            lambda msg: self.status_label.configure(text=msg),
        )

    def download_finished(self, success, message_or_path):
        self.download_btn.configure(state="normal")
        self.url_entry.configure(state="normal")
        self.choice.configure(state="readonly")

        if success:
            self.status_label.configure(text="Download Complete!", text_color="green")
            messagebox.showinfo("Success", f"Saved to:\n{message_or_path}")
        else:
            self.status_label.configure(text="Error", text_color="red")
            messagebox.showerror("Error", f"Download failed:\n{message_or_path}")
