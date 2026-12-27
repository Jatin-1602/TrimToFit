import customtkinter as ctk
from tkinter import messagebox

from trimtofit.core.audio_processor import AudioProcessor
from trimtofit.gui.icons import icon
from trimtofit.gui.views import (
    TrimView,
    SpeedView,
    FormatView,
    MergerView,
    DownloaderView,
)
from trimtofit.utils.system_utils import check_ffmpeg_availability

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

ACCENT = "#3B8ED0"
NAV = [  # key, label, view class
    ("trim", "Trim", TrimView),
    ("speed", "Speed", SpeedView),
    ("convert", "Convert", FormatView),
    ("merge", "Merge", MergerView),
    ("youtube", "YouTube", DownloaderView),
]


class AudioTrimmerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("TrimToFit - Audio Suite")
        self.geometry("1120x800")
        self.minsize(980, 700)

        if not check_ffmpeg_availability():
            messagebox.showwarning(
                "Missing media tools",
                "FFmpeg or FFprobe is missing.\n\n"
                "All editing tools require both programs.\n"
                "Install both or place them in the app bin folder.",
            )

        self.processor = AudioProcessor()

        # Grid layout: 1 row, 2 cols (Sidebar, Content)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.create_sidebar()
        self.create_content_area()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        # Select first view by default
        self.show("trim")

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
        self.speed_view = self.views["speed"]
        self.format_view = self.views["convert"]
        self.merger_view = self.views["merge"]
        self.dl_view = self.views["youtube"]

    def show(self, key):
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
        self.destroy()
