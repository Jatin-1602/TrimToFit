import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from trimtofit import __version__
from trimtofit.core.audio_processor import AudioProcessor
from trimtofit.gui.help import HelpWindow, Tour, tip
from trimtofit.gui.icons import icon
from trimtofit.utils import settings
from trimtofit.gui.views import (
    TrimView,
    SpeedView,
    FormatView,
    MergerView,
    DownloaderView,
)
from trimtofit.utils.system_utils import app_root

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

ACCENT = "#3B8ED0"
from trimtofit.gui.views_extra import BatchView, RecordView, TagsView  # noqa: E402

NAV = [  # key, label, view class
    ("trim", "Trim", TrimView),
    ("speed", "Speed", SpeedView),
    ("convert", "Convert", FormatView),
    ("merge", "Merge", MergerView),
    ("batch", "Batch", BatchView),
    ("tags", "Tags & cover", TagsView),
    ("record", "Record", RecordView),
    ("youtube", "YouTube", DownloaderView),
]


class AudioTrimmerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(f"TrimToFit {__version__} - Audio Suite")
        self.geometry("1120x800")
        self.minsize(980, 700)
        self.set_window_icon()

        self.processor = AudioProcessor()

        # Grid layout: 1 row, 2 cols (Sidebar, Content)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.create_sidebar()
        self.create_content_area()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.bind_all("<Key>", self.on_key, add="+")

        self.attach_tips()
        self.help_window = None
        self.tour = None

        # Select first view by default
        self.show("trim")
        self.after(300, self.run_setup_check)
        if not settings.get("tour_done"):
            self.after(1200, self.start_tour_when_ready)

    # ----- help -----
    TIP_PATHS = [
        ("trim_view.play_btn", "play"), ("trim_view.add_btn", "add_range"),
        ("trim_view.silence_btn", "find_silence"), ("trim_view.split_btn", "split_evenly"),
        ("trim_view.export_btn", "export_parts"), ("trim_view.clear_btn", "clear_all"),
        ("trim_view.undo_btn", "undo"), ("trim_view.redo_btn", "redo"),
        ("trim_view.remove_radio", "mode_remove"), ("trim_view.keep_radio", "mode_keep"),
        ("trim_view.preview_btn", "preview"), ("trim_view.save_btn", "save"),
        ("trim_view.zoom_in_btn", "zoom_in"), ("trim_view.zoom_out_btn", "zoom_out"),
        ("trim_view.zoom_fit_btn", "zoom_fit"),
        ("speed_view.slider", "speed.slider"), ("speed_view.process_btn", "speed.process"),
        ("format_view.process_btn", "convert.process"),
        ("merger_view.add_btn", "merge.add"), ("merger_view.clear_btn", "merge.clear"),
        ("merger_view.join_combo", "merge.join"), ("merger_view.join_seconds", "merge.seconds"),
        ("merger_view.merge_btn", "merge.run"),
        ("batch_view.add_btn", "batch.add"), ("batch_view.clear_btn", "batch.clear"),
        ("batch_view.folder_btn", "batch.folder"), ("batch_view.suffix", "batch.suffix"),
        ("batch_view.run_btn", "batch.run"),
        ("tags_view.change_cover_btn", "tags.change_cover"),
        ("tags_view.remove_cover_btn", "tags.remove_cover"), ("tags_view.save_btn", "tags.save"),
        ("record_view.device_combo", "record.device"), ("record_view.refresh_btn", "record.refresh"),
        ("record_view.stereo", "record.stereo"), ("record_view.rec_btn", "record.button"),
        ("record_view.editor_btn", "record.editor"), ("record_view.discard_btn", "record.discard"),
        ("record_view.save_btn", "record.save"),
        ("dl_view.url_entry", "youtube.url"), ("dl_view.download_btn", "youtube.download"),
    ]

    def attach_tips(self):
        for path, key in self.TIP_PATHS:
            obj = self
            for part in path.split("."):
                obj = getattr(obj, part, None)
            if obj is not None:
                tip(obj, key)
        for view in self.views.values():
            options = getattr(view, "options", None)
            if options is not None:
                tip(options.format_combo, "format")
                tip(options.quality_combo, "quality")
        for key, btn in self.nav_buttons.items():
            tip(btn, "nav." + key)

    def open_help(self, topic="Getting started"):
        if self.help_window is None or not self.help_window.winfo_exists():
            self.help_window = HelpWindow(self)
        self.help_window.show(topic)
        return self.help_window

    def show_help_menu(self):
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Quick tour", command=self.start_tour)
        menu.add_command(label="Help for this screen          F1",
                         command=lambda: self.open_help(self.current))
        menu.add_command(label="Getting started", command=lambda: self.open_help("Getting started"))
        menu.add_command(label="Effects explained", command=lambda: self.open_help("Effects explained"))
        menu.add_command(label="Keyboard shortcuts", command=lambda: self.open_help("Keyboard shortcuts"))
        menu.add_command(label="Troubleshooting", command=lambda: self.open_help("Troubleshooting"))
        menu.add_separator()
        menu.add_command(label="Check and repair tools", command=self.check_tools)
        menu.add_separator()
        menu.add_command(label="About TrimToFit", command=lambda: self.open_help("About"))
        x = self.help_btn.winfo_rootx()
        y = self.help_btn.winfo_rooty()
        try:
            menu.tk_popup(x, y - 10 - 26 * 9)
        finally:
            menu.grab_release()

    def check_tools(self):
        def done(ok):
            from trimtofit.utils import deps
            status = deps.check()
            if all(v == "ok" for v in status.values()):
                messagebox.showinfo("Check tools", "Everything is installed and working.")
        self.run_setup_check(list(__import__("trimtofit.utils.deps", fromlist=["TOOLS"]).TOOLS),
                             on_done=done)

    def start_tour_when_ready(self):
        from trimtofit.gui.setup_dialog import SetupDialog
        if any(isinstance(w, SetupDialog) and w.winfo_exists() for w in self.winfo_children()):
            self.after(1000, self.start_tour_when_ready)   # finish setup first
            return
        self.start_tour()

    def start_tour(self):
        if self.tour is not None and self.tour.active:
            return
        self.tour = Tour(self)
        self.tour.start()

    def set_window_icon(self):
        for folder in (app_root(), app_root() / "_internal", app_root() / "packaging"):
            ico = folder / "trimtofit.ico"
            if ico.is_file():
                try:
                    self.iconbitmap(default=str(ico))
                except Exception:
                    pass
                return

    def run_setup_check(self, names=None, on_done=None):
        """Check the tools in the background; offer to install what is missing.

        Startup only asks when something required is missing. Optional parts (YouTube support)
        are offered from the YouTube screen instead.
        """
        from trimtofit.gui.setup_dialog import SetupDialog
        from trimtofit.gui.views import run_in_background
        from trimtofit.utils import deps

        def checked(kind, status):
            if kind != "success":
                return
            if names is None:
                if all(status[n] == "ok" for n in deps.TOOLS if deps.TOOLS[n]["required"]):
                    return
                wanted = [n for n in deps.TOOLS if status[n] != "ok"]
            else:
                wanted = [n for n in names if status[n] != "ok"]
            if wanted:
                if any(isinstance(w, SetupDialog) and w.winfo_exists() for w in self.winfo_children()):
                    return  # one setup dialog at a time
                SetupDialog(self, wanted, status, on_done=lambda ok: self.after_setup(ok, on_done))
            elif on_done:
                on_done(True)

        run_in_background(self, lambda progress, cancel: deps.check(), checked)

    def after_setup(self, ok, on_done=None):
        self.dl_view.refresh_runtime_banner()
        if on_done:
            on_done(ok)

    def create_sidebar(self):
        self.sidebar_frame = ctk.CTkFrame(self, width=190, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        self.sidebar_frame.grid_columnconfigure(1, weight=1)
        self.sidebar_frame.grid_rowconfigure(len(NAV) + 1, weight=1)

        self.logo_label = ctk.CTkLabel(
            self.sidebar_frame, text="TrimToFit", font=("Roboto", 22, "bold")
        )
        self.logo_label.grid(row=0, column=0, columnspan=2, padx=20, pady=(24, 18))

        self.nav_buttons, self.nav_bars = {}, {}
        for row, (key, label, _) in enumerate(NAV, start=1):
            bar = ctk.CTkFrame(self.sidebar_frame, width=4, height=36, corner_radius=2,
                               fg_color="transparent")
            bar.grid(row=row, column=0, padx=(8, 0), pady=3, sticky="ns")
            btn = ctk.CTkButton(
                self.sidebar_frame,
                text=label,
                image=icon(key),
                compound="left",
                anchor="w",
                height=40,
                corner_radius=8,
                font=("Roboto", 14),
                fg_color="transparent",
                text_color=("gray10", "gray90"),
                hover_color=("gray75", "gray25"),
                command=lambda k=key: self.show(k),
            )
            btn.grid(row=row, column=1, padx=(6, 14), pady=3, sticky="ew")
            self.nav_buttons[key], self.nav_bars[key] = btn, bar

        self.help_btn = ctk.CTkButton(
            self.sidebar_frame, text="Help", image=icon("help"), compound="left", anchor="w",
            height=40, corner_radius=8, font=("Roboto", 14), fg_color="transparent",
            text_color=("gray10", "gray90"), hover_color=("gray75", "gray25"),
            command=self.show_help_menu)
        self.help_btn.grid(row=len(NAV) + 2, column=1, padx=(6, 14), pady=(3, 16), sticky="ew")

        # Older names, kept so existing code and tests keep working
        self.trim_btn = self.nav_buttons["trim"]
        self.speed_btn = self.nav_buttons["speed"]
        self.format_btn = self.nav_buttons["convert"]
        self.merger_btn = self.nav_buttons["merge"]
        self.dl_btn = self.nav_buttons["youtube"]

    def create_content_area(self):
        self.content_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.content_frame.grid(row=0, column=1, sticky="nsew")
        self.content_frame.grid_rowconfigure(0, weight=1)
        self.content_frame.grid_columnconfigure(0, weight=1)

        self.views = {key: cls(self.content_frame, self.processor, fg_color="transparent")
                      for key, _, cls in NAV}
        self.trim_view = self.views["trim"]
        self.views["record"].open_in_editor = self.open_in_editor
        self.batch_view = self.views["batch"]
        self.tags_view = self.views["tags"]
        self.record_view = self.views["record"]
        self.speed_view = self.views["speed"]
        self.format_view = self.views["convert"]
        self.merger_view = self.views["merge"]
        self.dl_view = self.views["youtube"]

    def open_in_editor(self, path):
        self.show("trim")
        self.trim_view.set_file(path)

    def on_key(self, event):
        if event.keysym == "F1":
            self.open_help(self.current)
            return "break"
        if self.tour is not None and self.tour.active:
            return None
        if self.current == "trim" and self.trim_view.handle_key(event):
            return "break"
        return None

    def show(self, key):
        self.current = key
        for name, view in self.views.items():
            if name != key:
                view.grid_forget()
        self.views[key].grid(row=0, column=0, sticky="nsew")
        for name, btn in self.nav_buttons.items():
            active = name == key
            btn.configure(fg_color=("gray78", "gray22") if active else "transparent",
                          font=("Roboto", 14, "bold" if active else "normal"))
            self.nav_bars[name].configure(fg_color=ACCENT if active else "transparent")

    def select_trim_view(self):
        self.show("trim")

    def select_speed_view(self):
        self.show("speed")

    def select_format_view(self):
        self.show("convert")

    def select_merger_view(self):
        self.show("merge")

    def select_downloader_view(self):
        self.show("youtube")

    def on_close(self):
        self.trim_view.stop_all()
        self.record_view.stop_all()
        self.destroy()
