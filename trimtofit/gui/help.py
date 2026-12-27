"""Hover tips, the Help window, About, and the first-launch tour."""
import tkinter as tk

import customtkinter as ctk

from trimtofit import __version__
from trimtofit.gui import help_text as H
from trimtofit.utils import settings

ACCENT = "#3B8ED0"


# ---------------------------------------------------------------- hover tips
class Tooltip:
    """Shows text near the pointer after hovering over a widget for a moment."""

    def __init__(self, widget, text, delay=550):
        self.widget, self.text, self.delay = widget, text, delay
        self._job = self._win = None
        for event, handler in (("<Enter>", self._schedule), ("<Leave>", self.hide),
                               ("<ButtonPress>", self.hide)):
            try:
                widget.bind(event, handler, add="+")
            except (ValueError, NotImplementedError, tk.TclError):
                pass

    def _schedule(self, event=None):
        self._cancel()
        self._job = self.widget.after(self.delay, self.show)

    def _cancel(self):
        if self._job:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def show(self):
        self._job = None
        if self._win or not self.widget.winfo_exists():
            return
        x, y = self.widget.winfo_pointerxy()
        self._win = win = tk.Toplevel(self.widget)
        win.wm_overrideredirect(True)
        try:
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        tk.Label(win, text=self.text, justify="left", wraplength=300, bg="#2b2d31", fg="#f0f0f0",
                 font=("Segoe UI", 9), padx=8, pady=5, relief="solid", bd=1,
                 highlightthickness=0).pack()
        win.update_idletasks()
        w, h = win.winfo_width(), win.winfo_height()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        x = min(x + 14, sw - w - 4)
        y = y + 20 if y + 20 + h < sh else y - h - 10
        win.wm_geometry(f"+{x}+{y}")

    def hide(self, event=None):
        self._cancel()
        if self._win:
            try:
                self._win.destroy()
            except tk.TclError:
                pass
            self._win = None


def tip(widget, key_or_text):
    """Attach a hover tip using a key from help_text.TIPS (or plain text)."""
    text = H.TIPS.get(key_or_text, key_or_text)
    widget._trimtofit_tip = Tooltip(widget, text)
    return widget


# ---------------------------------------------------------------- help window
TOPICS = ["Getting started"] + [f"{H.SCREENS[k]['title']}" for k in H.SCREENS] + [
    "Effects explained", "Keyboard shortcuts", "Troubleshooting", "About"]
SCREEN_BY_TITLE = {H.SCREENS[k]["title"]: k for k in H.SCREENS}

CREDITS = [
    ("FFmpeg", "GPL-3.0", "audio and video processing (Gyan.dev essentials build)"),
    ("Deno", "MIT", "JavaScript runtime used by the YouTube downloader"),
    ("yt-dlp", "Unlicense", "YouTube downloader"),
    ("Python", "PSF License", "programming language"),
    ("CustomTkinter", "MIT", "user interface"),
    ("NumPy", "BSD-3-Clause", "waveform calculations"),
    ("Pillow", "MIT-CMU", "icons and cover pictures"),
    ("sounddevice / PortAudio", "MIT", "playback and recording"),
    ("Mutagen", "GPL-2.0-or-later", "tags and cover art"),
    ("truststore / certifi", "MIT / MPL-2.0", "secure downloads"),
]


class HelpWindow(ctk.CTkToplevel):
    """Topics on the left, text on the right. Use show(topic or screen key)."""

    def __init__(self, master):
        super().__init__(master)
        self.title("TrimToFit Help")
        self.geometry("880x600")
        self.minsize(700, 460)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        nav = ctk.CTkScrollableFrame(self, width=190)
        nav.grid(row=0, column=0, sticky="ns", padx=(10, 0), pady=10)
        self.buttons = {}
        for topic in TOPICS:
            b = ctk.CTkButton(nav, text=topic, anchor="w", fg_color="transparent",
                              text_color=("gray10", "gray90"), hover_color=("gray75", "gray25"),
                              command=lambda t=topic: self.show(t))
            b.pack(fill="x", pady=1)
            self.buttons[topic] = b
        self.text = ctk.CTkTextbox(self, wrap="word", font=("Segoe UI", 13), activate_scrollbars=True)
        self.text.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        inner = self.text._textbox
        inner.tag_configure("h1", font=("Segoe UI", 20, "bold"), spacing3=8)
        inner.tag_configure("h2", font=("Segoe UI", 14, "bold"), spacing1=12, spacing3=4)
        inner.tag_configure("muted", foreground="gray60")
        inner.tag_configure("key", font=("Consolas", 12, "bold"))
        self.current = None
        self.transient(master)
        self.after(60, self.lift)

    def _write(self, text, tag=None):
        self.text._textbox.insert("end", text, tag or ())

    def show(self, topic):
        topic = H.SCREENS[topic]["title"] if topic in H.SCREENS else topic
        if topic not in self.buttons:
            topic = "Getting started"
        self.current = topic
        for name, b in self.buttons.items():
            b.configure(fg_color=("gray78", "gray22") if name == topic else "transparent")
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        getattr(self, "_topic_" + {"Getting started": "start", "Effects explained": "effects",
                                   "Keyboard shortcuts": "keys", "Troubleshooting": "trouble",
                                   "About": "about"}.get(topic, "screen"))(topic)
        self.text.configure(state="disabled")
        self.deiconify()
        self.lift()
        self.focus_force()

    def _topic_start(self, topic):
        self._write("Getting started\n", "h1")
        self._write("TrimToFit edits audio on your own PC. Nothing is uploaded.\n\n")
        self._write("The tools\n", "h2")
        for key, s in H.SCREENS.items():
            self._write(f"{s['title']}: ", "key")
            self._write(s["summary"] + "\n")
        self._write("\nGood to know\n", "h2")
        for line in ("Hover over any button for a short tip.",
                     "Save As never overwrites a file unless you confirm it.",
                     "Cancel stops a running job without leaving half-finished files.",
                     "Press F1 on any screen for its guide, or use Help > Quick tour."):
            self._write("•  " + line + "\n")

    def _topic_screen(self, topic):
        s = H.SCREENS[SCREEN_BY_TITLE[topic]]
        self._write(s["title"] + "\n", "h1")
        self._write(s["summary"] + "\n", "muted")
        self._write("How to use it\n", "h2")
        for i, step in enumerate(s["steps"], 1):
            self._write(f"{i}.  {step}\n")
        if s["tips"]:
            self._write("Tips\n", "h2")
            for t in s["tips"]:
                self._write("•  " + t + "\n")
        if SCREEN_BY_TITLE[topic] == "trim":
            self._write("\nSee also: Effects explained, Keyboard shortcuts.\n", "muted")

    def _topic_effects(self, topic):
        self._write("Effects explained\n", "h1")
        self._write("Effects are in the Trim screen's Effects tab and in Batch. They are applied "
                    "after the cuts, in one step, when you preview or save.\n", "muted")
        for name, text in H.EFFECTS:
            self._write(name + "\n", "h2")
            self._write(text + "\n")

    def _topic_keys(self, topic):
        self._write("Keyboard shortcuts\n", "h1")
        for keys, what in H.SHORTCUTS:
            self._write(f"{keys:<24}", "key")
            self._write(what + "\n")

    def _topic_trouble(self, topic):
        self._write("Troubleshooting\n", "h1")
        for problem, fix in H.TROUBLESHOOTING:
            self._write(problem + "\n", "h2")
            self._write(fix + "\n")
        self._write("\nHelp > Check and repair tools re-checks FFmpeg and YouTube support and "
                    "re-installs anything missing.\n", "muted")

    def _topic_about(self, topic):
        self._write(f"TrimToFit {__version__}\n", "h1")
        self._write("An audio editor for Windows. MIT License, (c) 2026 Jatin Gupta.\n\n")
        self._write("Built with open-source software\n", "h2")
        for name, lic, what in CREDITS:
            self._write(f"{name}", "key")
            self._write(f"  ({lic}): {what}\n")
        self._write("\nFFmpeg and Mutagen are licensed under the GNU GPL. Their source code is "
                    "available from ffmpeg.org and github.com/quodlibet/mutagen.\n", "muted")


# ---------------------------------------------------------------- tour
class Tour:
    """Step-by-step popovers next to real controls, with a highlight frame."""

    def __init__(self, app, steps=None, on_finish=None):
        self.app, self.steps, self.on_finish = app, steps or H.TOUR, on_finish
        self.index = 0
        self.pop = None
        self.frame = []

    def start(self):
        self.show(0)

    def _target(self, path):
        obj = self.app
        for part in path.split("."):
            obj = getattr(obj, part, None)
            if obj is None:
                return None
        return obj

    def _clear(self):
        for w in self.frame:
            w.destroy()
        self.frame = []
        if self.pop is not None:
            self.pop.destroy()
            self.pop = None

    def _highlight(self, widget):
        x, y = widget.winfo_rootx(), widget.winfo_rooty()
        w, h = widget.winfo_width(), widget.winfo_height()
        t = 3
        for gx, gy, gw, gh in ((x - t, y - t, w + 2 * t, t), (x - t, y + h, w + 2 * t, t),
                               (x - t, y, t, h), (x + w, y, t, h)):
            bar = tk.Toplevel(self.app)
            bar.wm_overrideredirect(True)
            bar.configure(bg="#f5b942")
            bar.wm_geometry(f"{max(1, gw)}x{max(1, gh)}+{gx}+{gy}")
            try:
                bar.attributes("-topmost", True)
            except tk.TclError:
                pass
            self.frame.append(bar)

    def show(self, index):
        self._clear()
        self.index = index
        screen, path, title, text = self.steps[index]
        if screen:
            self.app.show(screen)
        if path and path.endswith(".tabs"):
            try:
                self._target(path).set("Selections")
            except Exception:
                pass
        self.app.update_idletasks()
        target = self._target(path) if path else None
        if target is not None and target.winfo_ismapped():
            self._highlight(target)

        pop = self.pop = ctk.CTkToplevel(self.app)
        pop.wm_overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except tk.TclError:
            pass
        box = ctk.CTkFrame(pop, corner_radius=10, border_width=2, border_color="#f5b942")
        box.pack(fill="both", expand=True)
        ctk.CTkLabel(box, text=f"Step {index + 1} of {len(self.steps)}", text_color="gray",
                     font=("Segoe UI", 11)).pack(anchor="w", padx=16, pady=(12, 0))
        ctk.CTkLabel(box, text=title, font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=16)
        ctk.CTkLabel(box, text=text, wraplength=300, justify="left").pack(anchor="w", padx=16,
                                                                           pady=(4, 10))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 12))
        self.skip_btn = ctk.CTkButton(row, text="Skip tour", width=86, fg_color="transparent",
                                      text_color=("gray30", "gray70"), hover_color=("gray80", "gray25"),
                                      command=self.finish)
        self.skip_btn.pack(side="left")
        last = index == len(self.steps) - 1
        self.next_btn = ctk.CTkButton(row, text="Finish" if last else "Next", width=80,
                                      command=self.next)
        self.next_btn.pack(side="right")
        if index:
            self.back_btn = ctk.CTkButton(row, text="Back", width=70, fg_color="gray35",
                                          hover_color="gray30", command=self.back)
            self.back_btn.pack(side="right", padx=6)
        pop.update_idletasks()
        self._place(pop, target)
        pop.bind("<Escape>", lambda e: self.finish())
        pop.bind("<Right>", lambda e: self.next())
        pop.bind("<Left>", lambda e: self.back())
        pop.focus_force()

    def _place(self, pop, target):
        pw, ph = pop.winfo_reqwidth(), pop.winfo_reqheight()
        sw, sh = pop.winfo_screenwidth(), pop.winfo_screenheight()
        if target is None or not target.winfo_ismapped():
            ax, ay = self.app.winfo_rootx(), self.app.winfo_rooty()
            x = ax + (self.app.winfo_width() - pw) // 2
            y = ay + (self.app.winfo_height() - ph) // 3
        else:
            tx, ty = target.winfo_rootx(), target.winfo_rooty()
            tw, th = target.winfo_width(), target.winfo_height()
            if tx + tw + 16 + pw < sw and tw < 400:        # to the right of small targets
                x, y = tx + tw + 16, ty
            elif ty + th + 16 + ph < sh:                     # below
                x, y = tx + min(40, tw // 3), ty + th + 16
            else:                                            # above
                x, y = tx + min(40, tw // 3), ty - ph - 16
        x = max(4, min(x, sw - pw - 4))
        y = max(4, min(y, sh - ph - 4))
        pop.wm_geometry(f"+{x}+{y}")

    def next(self):
        if self.index < len(self.steps) - 1:
            self.show(self.index + 1)
        else:
            self.finish()

    def back(self):
        if self.index > 0:
            self.show(self.index - 1)

    def finish(self):
        self._clear()
        settings.set("tour_done", True)
        self.app.show("trim")
        if self.on_finish:
            self.on_finish()

    @property
    def active(self):
        return self.pop is not None
