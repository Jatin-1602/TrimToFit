"""In-app playback: FFmpeg decodes from the chosen position and sounddevice plays it."""
import subprocess
import threading
import time

from trimtofit.utils.system_utils import tool

RATE = 44100
CHANNELS = 2
FRAME_BYTES = 2 * CHANNELS      # 16-bit samples
CHUNK_FRAMES = 2048


class Player:
    """Plays one file. position() is the current playhead in milliseconds.

    on_finish(error) is called from the playback thread when playback ends by itself
    (error is None) or fails (error is a message). It is not called after stop().
    """

    def __init__(self, on_finish=None):
        self.on_finish = on_finish
        self.path = None
        self._thread = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._start_ms = 0
        self._frames = 0
        self._latency = 0.
        self._resting_ms = 0
        self._playing = False

    def load(self, path):
        self.stop()
        self.path = str(path)
        self._resting_ms = 0

    @property
    def playing(self):
        return self._playing

    def position(self):
        with self._lock:
            if not self._playing:
                return self._resting_ms
            heard = self._frames / RATE - self._latency
            return self._start_ms + max(0, round(heard * 1000))

    def seek(self, ms):
        """Move the resting playhead (when stopped)."""
        if not self._playing:
            self._resting_ms = max(0, int(ms))

    def play(self, start_ms=None, end_ms=None):
        if not self.path:
            raise RuntimeError('Select a file first.')
        self.stop()
        start = self._resting_ms if start_ms is None else max(0, int(start_ms))
        with self._lock:
            self._start_ms, self._frames, self._latency = start, 0, 0.
            self._resting_ms = start
            self._playing = True
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(start, end_ms, self._stop),
                                        daemon=True)
        self._thread.start()

    def stop(self):
        """Stop and keep the playhead where playback was."""
        if self._thread is not None:
            pos = self.position()
            self._stop.set()
            self._thread.join(timeout=2)
            self._thread = None
            with self._lock:
                self._resting_ms = pos
        self._playing = False

    def _run(self, start, end_ms, stop):
        import sounddevice as sd
        cmd = [tool('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error',
               '-ss', f'{start / 1000:.3f}', '-i', self.path]
        if end_ms is not None and end_ms > start:
            cmd += ['-t', f'{(end_ms - start) / 1000:.3f}']
        cmd += ['-map', '0:a:0', '-ac', str(CHANNELS), '-ar', str(RATE), '-f', 's16le', '-']
        error = None
        proc = None
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            with sd.RawOutputStream(samplerate=RATE, channels=CHANNELS, dtype='int16') as stream:
                with self._lock:
                    self._latency = float(stream.latency)
                while not stop.is_set():
                    data = proc.stdout.read(CHUNK_FRAMES * FRAME_BYTES)
                    if not data:
                        break
                    data = data[:len(data) // FRAME_BYTES * FRAME_BYTES]
                    stream.write(data)
                    with self._lock:
                        self._frames += len(data) // FRAME_BYTES
                if not stop.is_set():
                    # Let the buffered audio finish before reporting the end.
                    time.sleep(max(0., self._latency))
        except Exception as exc:  # no output device, unreadable file, ...
            error = str(exc) or type(exc).__name__
        finally:
            if proc is not None:
                if proc.poll() is None:
                    proc.kill()
                proc.communicate()
        if not stop.is_set():
            with self._lock:
                self._resting_ms = (end_ms if end_ms is not None and error is None
                                    else self._start_ms + round(self._frames / RATE * 1000))
                self._playing = False
            if self.on_finish:
                self.on_finish(error)
