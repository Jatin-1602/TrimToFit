"""Record from a microphone into a WAV file, with a live level and a rough waveform."""
from pathlib import Path
import queue
import threading
import time
import wave

import numpy as np

RATE = 44100
BLOCK = 1024
PEAK_MS = 50   # one live-waveform value per 50 ms


def input_devices():
    """[(index, name)] of microphones, the system default first."""
    import sounddevice as sd
    try:
        default = sd.default.device[0]
        devices = [(i, d["name"]) for i, d in enumerate(sd.query_devices())
                   if d["max_input_channels"] > 0 and sd.query_hostapis(d["hostapi"])["name"] == "MME"]
    except Exception:
        return []
    devices.sort(key=lambda item: item[0] != default)
    return devices


def _default_stream(device, channels, callback):
    import sounddevice as sd
    return sd.RawInputStream(samplerate=RATE, channels=channels, dtype="int16", blocksize=BLOCK,
                             device=device, callback=callback)


class Recorder:
    """start(path) ... stop() -> path. level and peaks can be read while recording."""

    def __init__(self, stream_factory=_default_stream):
        self.stream_factory = stream_factory
        self.level = 0.
        self.peaks = []
        self.frames = 0
        self.path = None
        self.error = None
        self.recording = False
        self._queue = queue.Queue()
        self._stream = self._writer = None
        self._started = 0.
        self._partial = []

    @property
    def elapsed_ms(self):
        return round(self.frames / RATE * 1000)

    def start(self, path, device=None, channels=1):
        if self.recording:
            raise RuntimeError("Already recording.")
        self.path, self.channels = Path(path), channels
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.level, self.peaks, self.frames, self.error = 0., [], 0, None
        self._partial = []
        self._queue = queue.Queue()
        wav = wave.open(str(self.path), "wb")
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        self._writer = threading.Thread(target=self._write, args=(wav,), daemon=True)
        self._writer.start()
        try:
            self._stream = self.stream_factory(device, channels, self._callback)
            self._stream.start()
        except Exception:
            self._queue.put(None)
            self._writer.join()
            raise
        self.recording = True

    def _callback(self, data, frames, time_info, status):
        block = bytes(data)
        self._queue.put(block)
        samples = np.frombuffer(block, "<i2")
        peak = float(np.abs(samples.astype(np.int32)).max()) / 32768 if samples.size else 0.
        self.level = max(peak, self.level * .85)        # meter with a short fall-off
        self._partial.append(peak)
        self.frames += frames
        per_peak = RATE * PEAK_MS // 1000
        if len(self._partial) * BLOCK >= per_peak:
            self.peaks.append(max(self._partial))
            self._partial = []

    def _write(self, wav):
        try:
            while True:
                block = self._queue.get()
                if block is None:
                    break
                wav.writeframes(block)
        except Exception as exc:
            self.error = str(exc)
        finally:
            wav.close()

    def stop(self):
        """Stop and finish the file. Returns its path."""
        if not self.recording:
            return self.path
        self.recording = False
        try:
            self._stream.stop()
            self._stream.close()
        finally:
            self._queue.put(None)
            self._writer.join(timeout=10)
        if self.error:
            raise RuntimeError(f"Could not save the recording: {self.error}")
        return self.path
