"""Read a compact loudness envelope (one peak per millisecond) for drawing a waveform."""
import subprocess

import numpy as np

from trimtofit.core.audio_processor import Cancelled
from trimtofit.utils.system_utils import tool

DECODE_RATE = 8000           # samples per second used only for drawing
SAMPLES_PER_PEAK = DECODE_RATE // 1000   # one peak per millisecond


def load_peaks(path, cancel=None):
    """Return a float32 array with one 0..1 peak value per millisecond of the first audio track."""
    proc = subprocess.Popen(
        [tool('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-i', str(path),
         '-map', '0:a:0', '-ac', '1', '-ar', str(DECODE_RATE), '-f', 's16le', '-'],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    chunks = []
    try:
        while True:
            if cancel is not None and cancel.is_set():
                raise Cancelled()
            data = proc.stdout.read(1 << 20)
            if not data:
                break
            chunks.append(data)
    finally:
        if proc.poll() is None and (cancel is not None and cancel.is_set()):
            proc.kill()
        _, err = proc.communicate()
    if proc.returncode:
        raise RuntimeError(err.decode('utf-8', 'replace').strip()[-600:] or 'Cannot read the audio.')
    raw = b''.join(chunks)
    samples = np.frombuffer(raw[:len(raw) // 2 * 2], dtype='<i2')
    if not samples.size:
        raise ValueError('The file contains no audio samples.')
    usable = samples.size // SAMPLES_PER_PEAK * SAMPLES_PER_PEAK
    blocks = np.abs(samples[:usable].astype(np.int32)).reshape(-1, SAMPLES_PER_PEAK)
    peaks = blocks.max(axis=1).astype(np.float32)
    if usable < samples.size:  # keep the final partial millisecond
        peaks = np.append(peaks, np.float32(np.abs(samples[usable:].astype(np.int32)).max()))
    top = float(peaks.max())
    return peaks / top if top > 0 else peaks


def column_peaks(peaks, start_ms, end_ms, width):
    """Largest peak for each of `width` pixel columns showing start_ms..end_ms."""
    if width <= 0 or peaks.size == 0:
        return np.zeros(max(width, 0), dtype=np.float32)
    edges = np.linspace(start_ms, end_ms, width + 1)
    idx = np.clip(edges[:-1].astype(np.int64), 0, peaks.size - 1)
    stop = np.clip(np.maximum(edges[1:].astype(np.int64), idx + 1), 1, peaks.size)
    # reduceat needs strictly usable indices; the max over [idx, stop) per column
    out = np.maximum.reduceat(peaks, idx) if idx.size else np.zeros(0, np.float32)
    # reduceat runs to the next index, not to stop; correct columns where they differ
    nxt = np.append(idx[1:], peaks.size)
    fix = np.nonzero(nxt != stop)[0]
    for i in fix:
        out[i] = peaks[idx[i]:stop[i]].max()
    return out
