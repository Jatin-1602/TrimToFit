"""Interactive waveform: drag to select ranges, drag edges or bodies to adjust, click to seek."""
import tkinter as tk

from trimtofit.core.waveform import column_peaks
from trimtofit.utils.timecode import format_time

BG = "#1d1e20"
RULER_BG = "#26282b"
RULER_TEXT = "#9aa0a6"
WAVE = "#5aa9e6"
WAVE_IN_RANGE = "#d7ecff"
PLAYHEAD = "#ffffff"
EMPTY_TEXT = "#7a7f85"
MODE_COLORS = {  # range fill, range edge, waveform inside the range
    "remove": ("#4a2427", "#e0645c", "#b8615b"),
    "keep": ("#1f4232", "#43c07f", "#8fe6b5"),
}
RULER_H = 20
EDGE_PX = 6          # how close to an edge counts as grabbing it
CLICK_PX = 4         # movement below this is a click, not a drag
MIN_RANGE_MS = 50
MIN_VIEW_MS = 100
TICK_STEPS = [10, 50, 100, 250, 500, 1000, 2000, 5000, 10000, 15000, 30000, 60000,
              120000, 300000, 600000, 900000, 1800000, 3600000]


class WaveformView(tk.Canvas):
    """Draws peaks, ranges and a playhead.

    ranges is a list of [start_ms, end_ms] lists, shared with the owner.
    on_change() is called while ranges change; on_seek(ms) when the user clicks a position.
    on_select(index) when a range is clicked; on_toggle_play() for the Space key.
    """

    def __init__(self, master, ranges, on_change, on_seek, on_select=None,
                 on_toggle_play=None, on_commit=None, **kwargs):
        super().__init__(master, bg=BG, highlightthickness=0, height=170, **kwargs)
        self.ranges = ranges
        self.on_change, self.on_seek = on_change, on_seek
        self.on_select, self.on_toggle_play = on_select, on_toggle_play
        self.on_commit = on_commit or (lambda: None)   # a change is finished (for Undo)
        self.peaks = None
        self.duration = 0
        self.view = (0, 1)
        self.playhead = 0
        self.mode = "remove"
        self.selected = None          # the selected range list object
        self.message = "Select a file to see its waveform"
        self.enabled = True
        self._drag = None
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Button-3>", self._right_click)
        self.bind("<Motion>", self._hover)
        self.bind("<MouseWheel>", self._wheel)


    # ----- public -----
    def load(self, peaks, duration_ms):
        self.peaks, self.duration = peaks, max(1, int(duration_ms))
        self.view = (0, self.duration)
        self.playhead = 0
        self.redraw()

    def clear(self, message):
        self.peaks, self.duration, self.message = None, 0, message
        self.redraw()

    def set_mode(self, mode):
        self.mode = mode
        self.redraw()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.configure(cursor="" if enabled else "watch")

    def select(self, rng):
        self.selected = rng
        self.redraw()

    def set_playhead(self, ms, follow=False):
        self.playhead = ms
        start, end = self.view
        if follow and not start <= ms <= end:
            span = end - start
            new_start = min(max(0, ms - span * .1), max(0, self.duration - span))
            self.view = (new_start, new_start + span)
            self.redraw()
        else:
            self._draw_playhead()

    def zoom(self, factor, center_ms=None):
        if self.peaks is None:
            return
        start, end = self.view
        span = end - start
        center = (start + end) / 2 if center_ms is None else center_ms
        new_span = min(self.duration, max(MIN_VIEW_MS, span * factor))
        ratio = (center - start) / span if span else .5
        new_start = center - new_span * ratio
        new_start = min(max(0, new_start), self.duration - new_span)
        self.view = (new_start, new_start + new_span)
        self.redraw()

    def fit(self):
        if self.duration:
            self.view = (0, self.duration)
            self.redraw()

    def delete_selected(self):
        if self.enabled and self.selected is not None and self.selected in self.ranges:
            self.ranges.remove(self.selected)
            self.selected = None
            self.on_change()
            self.redraw()
            self.on_commit()

    # ----- coordinates -----
    def _width(self):
        return max(1, self.winfo_width())

    def x_to_ms(self, x):
        start, end = self.view
        return min(self.duration, max(0, start + x / self._width() * (end - start)))

    def ms_to_x(self, ms):
        start, end = self.view
        return (ms - start) / (end - start) * self._width() if end > start else 0

    def _hit(self, x):
        """('edge', range, side) near an edge, ('body', range) inside one, or None."""
        best = None
        for rng in self.ranges:
            for side in (0, 1):
                dist = abs(self.ms_to_x(rng[side]) - x)
                if dist <= EDGE_PX and (best is None or dist < best[0]):
                    best = (dist, rng, side)
        if best:
            return ("edge", best[1], best[2])
        ms = self.x_to_ms(x)
        for rng in reversed(self.ranges):
            if rng[0] <= ms <= rng[1]:
                return ("body", rng)
        return None

    # ----- drawing -----
    def redraw(self):
        self.delete("all")
        w, h = self._width(), max(1, self.winfo_height())
        self.create_rectangle(0, 0, w, RULER_H, fill=RULER_BG, width=0)
        if self.peaks is None:
            self.create_text(w / 2, (h + RULER_H) / 2, text=self.message, fill=EMPTY_TEXT,
                             font=("Roboto", 13))
            return
        top, mid = RULER_H, (RULER_H + h) / 2
        half = (h - RULER_H) / 2 - 6
        fill, edge, inside = MODE_COLORS[self.mode]
        for rng in self.ranges:
            x0, x1 = self.ms_to_x(rng[0]), self.ms_to_x(rng[1])
            if x1 < 0 or x0 > w:
                continue
            self.create_rectangle(x0, top, x1, h, fill=fill, width=0)
        cols = column_peaks(self.peaks, self.view[0], self.view[1], w)
        if cols.size:
            upper = [(x, mid - max(.5, v * half)) for x, v in enumerate(cols)]
            lower = [(x, mid + max(.5, v * half)) for x, v in reversed(list(enumerate(cols)))]
            self.create_polygon(*[c for p in upper + lower for c in p], fill=WAVE, outline="")
            # Recolour the waveform inside each selection
            for rng in self.ranges:
                x0 = max(0, int(self.ms_to_x(rng[0])))
                x1 = min(len(cols) - 1, int(self.ms_to_x(rng[1])))
                if x1 - x0 < 1:
                    continue
                seg = upper[x0:x1 + 1] + lower[len(cols) - 1 - x1:len(cols) - x0]
                self.create_polygon(*[c for p in seg for c in p], fill=inside, outline="")
        for rng in self.ranges:
            x0, x1 = self.ms_to_x(rng[0]), self.ms_to_x(rng[1])
            if x1 < 0 or x0 > w:
                continue
            width = 3 if rng is self.selected else 1
            for x in (x0, x1):
                self.create_line(x, top, x, h, fill=edge, width=width)
            if rng is self.selected:
                self.create_rectangle(x0, top, x1, h, outline=edge, width=2)
        self._draw_ruler(w)
        self._draw_playhead()

    def _draw_ruler(self, w):
        start, end = self.view
        px_per_ms = w / (end - start)
        step = next((s for s in TICK_STEPS if s * px_per_ms >= 80), TICK_STEPS[-1])
        tick = (int(start) // step) * step
        long = self.duration >= 3600000
        while tick <= end:
            x = self.ms_to_x(tick)
            if 0 <= x <= w - 30:  # leave room so the last label is not cut off
                self.create_line(x, RULER_H - 6, x, RULER_H, fill=RULER_TEXT)
                label = format_time(tick, long)
                if step >= 1000:
                    label = label.rsplit(".", 1)[0]
                self.create_text(x + 3, RULER_H / 2, text=label, anchor="w", fill=RULER_TEXT,
                                 font=("Roboto", 9))
            tick += step

    def _draw_playhead(self):
        self.delete("playhead")
        if self.peaks is None:
            return
        x = self.ms_to_x(self.playhead)
        if 0 <= x <= self._width():
            h = self.winfo_height()
            self.create_line(x, RULER_H, x, h, fill=PLAYHEAD, width=1.5, tags="playhead")
            self.create_polygon(x - 5, RULER_H - 7, x + 5, RULER_H - 7, x, RULER_H,
                                fill=PLAYHEAD, outline="", tags="playhead")

    # ----- mouse -----
    def _press(self, event):
        self.focus_set()
        if self.peaks is None or not self.enabled:
            return
        hit = self._hit(event.x)
        if hit and hit[0] == "edge":
            self._drag = {"kind": "edge", "rng": hit[1], "side": hit[2], "x": event.x}
            self.selected = hit[1]
        elif hit:
            rng = hit[1]
            self._drag = {"kind": "body", "rng": rng, "x": event.x, "moved": False,
                          "orig": tuple(rng), "grab": self.x_to_ms(event.x)}
            self.selected = rng
        else:
            self._drag = {"kind": "new", "x": event.x, "anchor": self.x_to_ms(event.x),
                          "rng": None}
        if self.selected is not None and self.on_select:
            self.on_select(self.selected)
        self.redraw()

    def _motion(self, event):
        d = self._drag
        if not d:
            return
        ms = round(self.x_to_ms(event.x))
        if d["kind"] == "new":
            if d["rng"] is None:
                if abs(event.x - d["x"]) < CLICK_PX:
                    return
                d["rng"] = [round(d["anchor"]), round(d["anchor"])]
                self.ranges.append(d["rng"])
                self.selected = d["rng"]
                if self.on_select:
                    self.on_select(d["rng"])
            a = round(d["anchor"])
            d["rng"][0], d["rng"][1] = min(a, ms), max(a, ms)
        elif d["kind"] == "edge":
            rng, side = d["rng"], d["side"]
            if side == 0:
                rng[0] = min(ms, rng[1] - MIN_RANGE_MS)
                rng[0] = max(0, rng[0])
            else:
                rng[1] = max(ms, rng[0] + MIN_RANGE_MS)
                rng[1] = min(self.duration, rng[1])
        else:
            if not d["moved"] and abs(event.x - d["x"]) < CLICK_PX:
                return
            d["moved"] = True
            length = d["orig"][1] - d["orig"][0]
            start = d["orig"][0] + (self.x_to_ms(event.x) - d["grab"])
            start = round(min(max(0, start), self.duration - length))
            d["rng"][0], d["rng"][1] = start, start + length
        self.on_change()
        self.redraw()

    def _release(self, event):
        d, self._drag = self._drag, None
        if not d:
            return
        if d["kind"] == "new" and d["rng"] is None:
            self._seek(event.x)
        elif d["kind"] == "new" and d["rng"][1] - d["rng"][0] < MIN_RANGE_MS:
            self.ranges.remove(d["rng"])
            self.selected = None
            self.on_change()
        elif d["kind"] == "body" and not d["moved"]:
            self._seek(event.x)
        self.ranges.sort(key=lambda r: (r[0], r[1]))
        self.on_change()
        self.redraw()
        self.on_commit()

    def _seek(self, x):
        self.playhead = round(self.x_to_ms(x))
        self._draw_playhead()
        self.on_seek(self.playhead)

    def _right_click(self, event):
        if self.peaks is None or not self.enabled:
            return
        hit = self._hit(event.x)
        if hit:
            self.ranges.remove(hit[1])
            if self.selected is hit[1]:
                self.selected = None
            self.on_change()
            self.redraw()
            self.on_commit()

    def _hover(self, event):
        if self.peaks is None or not self.enabled or self._drag:
            return
        hit = self._hit(event.x)
        cursor = {"edge": "sb_h_double_arrow", "body": "fleur"}.get(hit[0] if hit else "", "xterm")
        if self.cget("cursor") != cursor:
            self.configure(cursor=cursor)

    def _wheel(self, event):
        if self.peaks is None:
            return
        if event.state & 0x0004:  # Ctrl: zoom around the pointer
            self.zoom(.8 if event.delta > 0 else 1.25, self.x_to_ms(event.x))
        else:  # scroll sideways
            start, end = self.view
            span = end - start
            shift = -span * .1 if event.delta > 0 else span * .1
            new_start = min(max(0, start + shift), self.duration - span)
            self.view = (new_start, new_start + span)
            self.redraw()

    def _space(self, event):
        if self.on_toggle_play:
            self.on_toggle_play()
        return "break"
