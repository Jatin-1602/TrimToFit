import customtkinter as ctk
from tkinter import messagebox

from trimtofit import __version__
from trimtofit.core.audio_processor import AudioProcessor
from trimtofit.gui.icons import icon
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

        # Select first view by default
        self.show("trim")
        self.after(300, self.run_setup_check)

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
