"""Sound effects, turned into one FFmpeg filter chain that runs after the cuts."""
from dataclasses import dataclass, fields
import math
from typing import List, Optional, Tuple

NORMALIZE_TARGETS = {"Streaming (-14 LUFS)": -14., "Podcast (-16 LUFS)": -16.,
                     "Broadcast (-23 LUFS)": -23.}
# afftdn (reduction dB, noise floor dB) for light, medium, strong. Measured: about 10, 19 and
# 30 dB less hiss in pauses, with speech or music levels unchanged.
NOISE_LEVELS = {1: (12, -50), 2: (20, -45), 3: (30, -40)}
EQ_PRESETS = {
    "bass": "bass=g=6:f=110:w=0.6",
    "treble": "treble=g=5:f=6000",
    "voice": "highpass=f=80,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3200:t=q:w=1.2:g=4",
    "lowcut": "highpass=f=100",
}
SMOOTH_MS = 10   # tiny fade on each cut so joins do not click


@dataclass
class Effects:
    gain_db: float = 0.            # volume change, -30..+30 dB
    normalize: Optional[float] = None   # target loudness in LUFS, e.g. -14
    noise: int = 0                 # noise reduction: 0 off, 1 light, 2 medium, 3 strong
    pitch: float = 0.              # semitones, -12..+12, speed unchanged
    tempo: float = 1.              # 0.5..2, pitch unchanged
    eq: str = "off"                # off, bass, treble, voice, lowcut
    echo: bool = False
    reverse: bool = False
    fade_in: int = 0               # ms at the start of the result
    fade_out: int = 0              # ms at the end of the result
    smooth_cuts: bool = False      # 10 ms fades at each join
    channels: str = "keep"         # keep, mono, swap
    sample_rate: Optional[int] = None

    def active(self) -> bool:
        return self != Effects()

    def summary(self) -> List[str]:
        """Short labels for the effects that are on."""
        out = []
        if self.gain_db:
            out.append(f"Volume {self.gain_db:+g} dB")
        if self.normalize is not None:
            out.append(f"Normalise {self.normalize:g} LUFS")
        if self.noise:
            out.append("Noise reduction " + ("light", "medium", "strong")[self.noise - 1])
        if self.pitch:
            out.append(f"Pitch {self.pitch:+g}")
        if self.tempo != 1:
            out.append(f"Speed {self.tempo:g}x")
        if self.eq != "off":
            out.append("EQ " + self.eq)
        if self.echo:
            out.append("Echo")
        if self.reverse:
            out.append("Reverse")
        if self.fade_in:
            out.append(f"Fade in {self.fade_in / 1000:g} s")
        if self.fade_out:
            out.append(f"Fade out {self.fade_out / 1000:g} s")
        if self.smooth_cuts:
            out.append("Smooth cuts")
        if self.channels != "keep":
            out.append({"mono": "Mono", "swap": "Swap L/R"}[self.channels])
        if self.sample_rate:
            out.append(f"{self.sample_rate} Hz")
        return out

    def validate(self):
        if not -30 <= self.gain_db <= 30:
            raise ValueError("Volume must be between -30 and +30 dB.")
        if not -12 <= self.pitch <= 12:
            raise ValueError("Pitch must be between -12 and +12 semitones.")
        if not (math.isfinite(self.tempo) and .5 <= self.tempo <= 2):
            raise ValueError("Speed must be between 0.5x and 2x.")
        if self.eq != "off" and self.eq not in EQ_PRESETS:
            raise ValueError(f"Unknown EQ preset: {self.eq}")
        if self.noise not in (0, 1, 2, 3):
            raise ValueError("Noise reduction must be off, light, medium or strong.")
        if self.fade_in < 0 or self.fade_out < 0:
            raise ValueError("Fades cannot be negative.")
        if self.channels not in ("keep", "mono", "swap"):
            raise ValueError("Channels must be keep, mono or swap.")

    def output_length(self, length_ms: int) -> int:
        return round(length_ms / self.tempo)

    def chain(self, length_ms: int, channels: int, rate: int) -> Tuple[List[str], List[str]]:
        """(filters, extra output options) for audio of length_ms after the cuts."""
        self.validate()
        f, out = [], []
        if self.reverse:
            f.append("areverse")
        if self.noise:
            reduction, floor = NOISE_LEVELS[self.noise]
            f.append(f"afftdn=nr={reduction}:nf={floor}")
        if self.eq != "off":
            f.append(EQ_PRESETS[self.eq])
        if self.pitch:
            f.append(f"rubberband=pitch={2 ** (self.pitch / 12):.6f}:formant=preserved")
        if self.tempo != 1:
            f.append(f"atempo={self.tempo:g}")
        if self.gain_db:
            f.append(f"volume={self.gain_db:g}dB")
        if self.normalize is not None:
            # loudnorm works at 192 kHz internally; bring it back to the source rate
            f.append(f"loudnorm=I={self.normalize:g}:TP=-1.5:LRA=11")
            f.append(f"aresample={self.sample_rate or rate}")
            if channels in (1, 2):   # loudnorm leaves the layout open; pin it again
                f.append(f"aformat=channel_layouts={'mono' if channels == 1 else 'stereo'}")
        if self.echo:
            f.append("aecho=0.8:0.85:70|140:0.35|0.2")
        length = self.output_length(length_ms)
        fade_in, fade_out = min(self.fade_in, length), min(self.fade_out, length)
        if fade_in:
            f.append(f"afade=t=in:st=0:d={fade_in / 1000:.3f}")
        if fade_out:
            f.append(f"afade=t=out:st={(length - fade_out) / 1000:.3f}:d={fade_out / 1000:.3f}")
        if self.channels == "swap" and channels >= 2:
            f.append("pan=stereo|c0=c1|c1=c0")
        if self.channels == "mono":
            out += ["-ac", "1"]
        if self.sample_rate:
            out += ["-ar", str(self.sample_rate)]
        return f, out

    @classmethod
    def from_dict(cls, data):
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})
