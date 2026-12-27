"""Effects controls (used by Trim and Batch) and the Find silence dialog."""
import customtkinter as ctk

from trimtofit.core.effects import Effects, NORMALIZE_TARGETS

NOISE_CHOICES = ["Off", "Light", "Medium", "Strong"]
EQ_CHOICES = {"Off": "off", "Bass boost": "bass", "Treble boost": "treble",
              "Voice clarity": "voice", "Low cut (rumble)": "lowcut"}
CHANNEL_CHOICES = {"Keep": "keep", "Mono": "mono", "Swap left/right": "swap"}
RATE_CHOICES = {"Keep": None, "44100 Hz": 44100, "48000 Hz": 48000, "22050 Hz": 22050}
NORMALIZE_CHOICES = ["Off"] + list(NORMALIZE_TARGETS)
ERROR_BORDER = "#d9534f"


class SliderRow(ctk.CTkFrame):
    def __init__(self, master, label, low, high, steps, default, fmt, on_change):
        super().__init__(master, fg_color="transparent")
        self.default, self.fmt, self.on_change = default, fmt, on_change
        ctk.CTkLabel(self, text=label, width=96, anchor="w").pack(side="left")
        self.var = ctk.DoubleVar(value=default)
        self.slider = ctk.CTkSlider(self, from_=low, to=high, number_of_steps=steps,
                                    variable=self.var, width=170, command=self._moved)
        self.slider.pack(side="left", padx=6)
        self.value = ctk.CTkLabel(self, text=fmt(default), width=64, anchor="w")
        self.value.pack(side="left")
        self.value.bind("<Double-Button-1>", lambda e: self.set(self.default, notify=True))

    def _moved(self, value):
        self.value.configure(text=self.fmt(float(value)))
        self.on_change()

    def get(self):
        return round(float(self.var.get()), 2)

    def set(self, value, notify=False):
        self.var.set(value)
        self.value.configure(text=self.fmt(value))
        if notify:
            self.on_change()

    def set_state(self, state):
        self.slider.configure(state=state)


class EffectsPanel(ctk.CTkFrame):
    """All effect controls. get() returns an Effects; on_change() fires on every change."""

    def __init__(self, master, on_change=None, show_tempo=True, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.on_change = on_change or (lambda: None)
        self.grid_columnconfigure((0, 1), weight=1)
        changed = self._changed

        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nw", padx=(4, 12))
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nw")

        self.gain = SliderRow(left, "Volume", -20, 20, 80, 0, lambda v: f"{v:+.1f} dB", changed)
        self.gain.pack(anchor="w", pady=3)
        self.pitch = SliderRow(left, "Pitch", -12, 12, 48, 0,
                               lambda v: f"{v:+.1f} st" if v else "0 st", changed)
        self.pitch.pack(anchor="w", pady=3)
        self.tempo = SliderRow(left, "Speed", .5, 2, 30, 1, lambda v: f"{v:.2f}x", changed)
        if show_tempo:
            self.tempo.pack(anchor="w", pady=3)

        fades = ctk.CTkFrame(left, fg_color="transparent")
        fades.pack(anchor="w", pady=3)
        ctk.CTkLabel(fades, text="Fade in", width=96, anchor="w").pack(side="left")
        self.fade_in = ctk.CTkEntry(fades, width=62, justify="center")
        self.fade_in.pack(side="left", padx=(6, 4))
        ctk.CTkLabel(fades, text="s    Fade out").pack(side="left")
        self.fade_out = ctk.CTkEntry(fades, width=62, justify="center")
        self.fade_out.pack(side="left", padx=(6, 4))
        ctk.CTkLabel(fades, text="s").pack(side="left")
        self._normal_border = self.fade_in.cget("border_color")
        for entry in (self.fade_in, self.fade_out):
            entry.insert(0, "0")
            entry.bind("<KeyRelease>", lambda e: changed())
            entry.bind("<FocusOut>", lambda e: changed())
        self.smooth = ctk.CTkCheckBox(left, text="Smooth cuts (no clicks at joins)", command=changed)
        self.smooth.pack(anchor="w", pady=(6, 2), padx=(0, 0))

        def combo(parent, label, values, default):
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(anchor="w", pady=3)
            ctk.CTkLabel(row, text=label, width=110, anchor="w").pack(side="left")
            box = ctk.CTkComboBox(row, values=values, state="readonly", width=190,
                                  command=lambda _: changed())
            box.set(default)
            box.pack(side="left")
            return box

        self.normalize = combo(right, "Normalise", NORMALIZE_CHOICES, "Off")
        self.noise = combo(right, "Noise reduction", NOISE_CHOICES, "Off")
        self.eq = combo(right, "EQ", list(EQ_CHOICES), "Off")
        self.channels = combo(right, "Channels", list(CHANNEL_CHOICES), "Keep")
        self.rate = combo(right, "Sample rate", list(RATE_CHOICES), "Keep")
        checks = ctk.CTkFrame(right, fg_color="transparent")
        checks.pack(anchor="w", pady=(6, 2))
        self.echo = ctk.CTkCheckBox(checks, text="Echo", command=changed, width=90)
        self.echo.pack(side="left")
        self.reverse = ctk.CTkCheckBox(checks, text="Reverse", command=changed, width=90)
        self.reverse.pack(side="left", padx=(10, 0))

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0), padx=4)
        self.summary = ctk.CTkLabel(bottom, text="No effects", text_color="gray", anchor="w",
                                    wraplength=560, justify="left")
        self.summary.pack(side="left", fill="x", expand=True)
        self.reset_btn = ctk.CTkButton(bottom, text="Reset effects", width=110, fg_color="gray35",
                                       hover_color="gray30", command=self.reset)
        self.reset_btn.pack(side="right")
        self._update_summary()
        from trimtofit.gui.help import tip
        for widget, key in ((self.gain.slider, "fx.gain"), (self.pitch.slider, "fx.pitch"),
                            (self.tempo.slider, "fx.tempo"), (self.fade_in, "fx.fade_in"),
                            (self.fade_out, "fx.fade_out"), (self.smooth, "fx.smooth"),
                            (self.normalize, "fx.normalize"), (self.noise, "fx.noise"),
                            (self.eq, "fx.eq"), (self.channels, "fx.channels"),
                            (self.rate, "fx.rate"), (self.echo, "fx.echo"),
                            (self.reverse, "fx.reverse"), (self.reset_btn, "fx.reset")):
            tip(widget, key)

    # ----- values -----
    def _seconds(self, entry):
        text = entry.get().strip().replace(",", ".") or "0"
        try:
            value = float(text)
            if value < 0 or value > 600:
                raise ValueError
        except ValueError:
            entry.configure(border_color=ERROR_BORDER)
            return None
        entry.configure(border_color=self._normal_border)
        return round(value * 1000)

    @property
    def invalid(self):
        return self._seconds(self.fade_in) is None or self._seconds(self.fade_out) is None

    def get(self) -> Effects:
        target = self.normalize.get()
        return Effects(
            gain_db=self.gain.get(),
            normalize=NORMALIZE_TARGETS.get(target),
            noise=NOISE_CHOICES.index(self.noise.get()),
            pitch=self.pitch.get(),
            tempo=self.tempo.get(),
            eq=EQ_CHOICES[self.eq.get()],
            echo=bool(self.echo.get()),
            reverse=bool(self.reverse.get()),
            fade_in=self._seconds(self.fade_in) or 0,
            fade_out=self._seconds(self.fade_out) or 0,
            smooth_cuts=bool(self.smooth.get()),
            channels=CHANNEL_CHOICES[self.channels.get()],
            sample_rate=RATE_CHOICES[self.rate.get()],
        )

    def set(self, fx: Effects):
        self.gain.set(fx.gain_db)
        self.pitch.set(fx.pitch)
        self.tempo.set(fx.tempo)
        for entry, ms in ((self.fade_in, fx.fade_in), (self.fade_out, fx.fade_out)):
            entry.delete(0, "end")
            entry.insert(0, f"{ms / 1000:g}")
        self.normalize.set(next((k for k, v in NORMALIZE_TARGETS.items() if v == fx.normalize), "Off"))
        self.noise.set(NOISE_CHOICES[fx.noise])
        self.eq.set(next(k for k, v in EQ_CHOICES.items() if v == fx.eq))
        self.channels.set(next(k for k, v in CHANNEL_CHOICES.items() if v == fx.channels))
        self.rate.set(next(k for k, v in RATE_CHOICES.items() if v == fx.sample_rate))
        for box, on in ((self.echo, fx.echo), (self.reverse, fx.reverse), (self.smooth, fx.smooth_cuts)):
            box.select() if on else box.deselect()
        self._changed()

    def reset(self):
        self.set(Effects())

    def _changed(self):
        self._update_summary()
        self.on_change()

    def _update_summary(self):
        labels = self.get().summary()
        self.summary.configure(text=("On: " + ", ".join(labels)) if labels else "No effects",
                               text_color=("gray10", "gray85") if labels else "gray")

    def set_state(self, state):
        combo_state = "readonly" if state == "normal" else "disabled"
        for row in (self.gain, self.pitch, self.tempo):
            row.set_state(state)
        for widget in (self.fade_in, self.fade_out, self.smooth, self.echo, self.reverse,
                       self.reset_btn):
            widget.configure(state=state)
        for box in (self.normalize, self.noise, self.eq, self.channels, self.rate):
            box.configure(state=combo_state)


class FindSilenceDialog(ctk.CTkToplevel):
    """Ask for threshold, minimum length and padding. on_find(threshold_db, min_ms, pad_ms)."""

    def __init__(self, master, on_find):
        super().__init__(master)
        self.on_find = on_find
        self.title("Find silence")
        self.geometry("440x300")
        self.resizable(False, False)
        self.transient(master)
        ctk.CTkLabel(self, text="Select quiet parts automatically",
                     font=("Roboto", 16, "bold")).pack(anchor="w", padx=20, pady=(18, 2))
        ctk.CTkLabel(self, text="Each quiet stretch becomes a selection. With 'Remove selections'\n"
                                "the pauses are cut out when you save.",
                     text_color="gray", justify="left").pack(anchor="w", padx=20, pady=(0, 10))
        self.threshold = SliderRow(self, "Quieter than", -70, -20, 50, -40,
                                   lambda v: f"{v:.0f} dB", lambda: None)
        self.threshold.pack(anchor="w", padx=20, pady=4)
        self.min_len = SliderRow(self, "Longer than", .2, 5, 48, .6,
                                 lambda v: f"{v:.1f} s", lambda: None)
        self.min_len.pack(anchor="w", padx=20, pady=4)
        self.pad = SliderRow(self, "Keep at edges", 0, .5, 10, .1,
                             lambda v: f"{v:.2f} s", lambda: None)
        self.pad.pack(anchor="w", padx=20, pady=4)
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(anchor="e", padx=20, pady=(14, 16))
        ctk.CTkButton(buttons, text="Cancel", width=100, fg_color="gray35", hover_color="gray30",
                      command=self.destroy).pack(side="left", padx=6)
        ctk.CTkButton(buttons, text="Find silence", width=130, command=self.find).pack(side="left")
        self.after(50, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.lift()
        except Exception:
            pass

    def find(self):
        values = (self.threshold.get(), round(self.min_len.get() * 1000), round(self.pad.get() * 1000))
        self.destroy()
        self.on_find(*values)
