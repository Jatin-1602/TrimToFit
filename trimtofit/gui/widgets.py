import customtkinter as ctk
from typing import Callable, Optional

from trimtofit.utils.timecode import format_time, parse_time

ERROR_BORDER = "#d9534f"


class TimeField(ctk.CTkEntry):
    """A typed time such as 1:23.450.

    Accepts 10.5, 0:10.5 or 1:02:03.25. Enter or leaving the field applies it.
    Mouse wheel and Up/Down nudge by 0.1 s, with Shift by 1 s.
    on_change(ms) is called with each valid new value.
    """

    def __init__(self, master, on_change: Callable[[int], None], width: int = 112, **kwargs):
        super().__init__(master, width=width, justify="center", **kwargs)
        self.on_change = on_change
        self.hours = False
        self._ms = 0
        self._normal_border = self.cget("border_color")
        self.set_ms(0)
        self.bind("<Return>", self._commit)
        self.bind("<FocusOut>", self._commit)
        self.bind("<Up>", lambda e: self._nudge(e, +1))
        self.bind("<Down>", lambda e: self._nudge(e, -1))
        self.bind("<MouseWheel>", lambda e: self._nudge(e, 1 if e.delta > 0 else -1))

    @property
    def invalid(self) -> bool:
        return self.cget("border_color") == ERROR_BORDER

    def get_ms(self) -> int:
        return self._ms

    def set_ms(self, ms: int):
        """Show a value without calling on_change."""
        self._ms = max(0, int(ms))
        if self.cget("state") == "disabled":
            self.configure(state="normal")
            self._show()
            self.configure(state="disabled")
        else:
            self._show()

    def _show(self):
        self.delete(0, "end")
        self.insert(0, format_time(self._ms, self.hours))
        self.configure(border_color=self._normal_border)

    def _commit(self, event=None):
        if self.cget("state") == "disabled":
            return
        try:
            ms = parse_time(self.get())
        except ValueError:
            self.configure(border_color=ERROR_BORDER)
            return
        changed = ms != self._ms
        self.set_ms(ms)
        if changed:
            self.on_change(ms)

    def _nudge(self, event, direction):
        if self.cget("state") == "disabled":
            return "break"
        step = 1000 if event.state & 0x0001 else 100   # Shift held
        self.set_ms(self._ms + direction * step)
        self.on_change(self._ms)
        return "break"


def audio_ext(path) -> str:
    """The file's extension if it is a supported audio output, else .mp3."""
    from pathlib import Path
    from trimtofit.core.audio_processor import FORMATS
    suffix = Path(path).suffix.lower()
    return suffix if suffix[1:] in FORMATS else ".mp3"


QUALITIES = {"Match source": None, "128 kbps": 128000, "192 kbps": 192000,
             "256 kbps": 256000, "320 kbps": 320000}
LOSSY = {"mp3", "m4a", "aac"}
SAME = "Same as source"


class OutputOptions(ctk.CTkFrame):
    """Format and quality choice for a saved file."""

    def __init__(self, master, formats, allow_same=True, default=None, extra=(), **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.extra = list(extra)
        values = ([SAME] if allow_same else []) + [f.upper() for f in formats] + self.extra
        ctk.CTkLabel(self, text="Format").pack(side="left", padx=(0, 6))
        self.format_combo = ctk.CTkComboBox(self, values=values, state="readonly", width=170,
                                            command=lambda _: self._sync())
        self.format_combo.set(default.upper() if default else values[0])
        self.format_combo.pack(side="left", padx=(0, 16))
        ctk.CTkLabel(self, text="Quality").pack(side="left", padx=(0, 6))
        self.quality_combo = ctk.CTkComboBox(self, values=list(QUALITIES), state="readonly",
                                             width=140)
        self.quality_combo.set("Match source")
        self.quality_combo.pack(side="left")
        self._sync()

    def choice(self) -> str:
        return self.format_combo.get()

    def get_format(self, source: Optional[str] = None) -> str:
        """Lower-case extension, the source's own for "Same as source", or an extra label."""
        value = self.format_combo.get()
        if value == SAME:
            return audio_ext(source or "")[1:]
        if value in self.extra:
            return value
        return value.lower()

    def get_bitrate(self) -> Optional[int]:
        return QUALITIES[self.quality_combo.get()]

    def _sync(self):
        value = self.format_combo.get()
        lossy = value == SAME or value.lower() in LOSSY
        self.quality_combo.configure(state="readonly" if lossy else "disabled")

    def set_state(self, state: str):
        if state == "disabled":
            self.format_combo.configure(state="disabled")
            self.quality_combo.configure(state="disabled")
        else:
            self.format_combo.configure(state="readonly")
            self._sync()
