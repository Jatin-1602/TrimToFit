"""One-job-per-process JSON protocol for the Android app. No GUI dependencies.

Java writes one JSON job to stdin. The worker prints JSON lines:
  {"status": "..."}        a message for the user
  {"progress": 0.42}       0..1
  {"done": true, ...}      the result (fields depend on the mode)
  {"error": "..."}         failure (exit code 1)
"""
from array import array
import json
from pathlib import Path
import re
import subprocess
import sys

from trimtofit.core.audio_processor import AudioProcessor, FORMATS, execute, probe
from trimtofit.core.effects import Effects
from trimtofit.utils.file_utils import clean_title
from trimtofit.utils.system_utils import tool
from trimtofit.utils.timecode import parse_time as milliseconds

PEAK_MS = 10          # one waveform value per 10 ms
PEAK_RATE = 4000      # decode rate used only for the waveform


def send(**message):
    print(json.dumps(message, ensure_ascii=True), flush=True)


def selections(lines):
    """Ranges from text lines like '0:10 - 0:25.5' (older clients send text)."""
    ranges = []
    for line in lines.splitlines():
        if not line.strip():
            continue
        parts = line.strip().replace('–', '-').split('-')
        if len(parts) != 2:
            raise ValueError('Enter one interval per line, for example 0:10 - 0:25.')
        ranges.append(tuple(milliseconds(value) for value in parts))
    if not ranges:
        raise ValueError('Enter at least one time range.')
    return ranges


def ranges_from(job):
    value = job.get('ranges', [])
    if isinstance(value, str):
        return selections(value)
    return [(int(a), int(b)) for a, b in value]


def peaks(path, out):
    """Write one byte (0-255) per 10 ms of audio to out. Plain Python: no numpy on Android."""
    info = probe(path)
    proc = subprocess.run([tool('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-i', str(path),
                           '-map', '0:a:0', '-ac', '1', '-ar', str(PEAK_RATE), '-f', 's16le', '-'],
                          capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode('utf-8', 'replace')[-500:] or 'Cannot read the audio.')
    samples = array('h')
    samples.frombytes(proc.stdout[:len(proc.stdout) // 2 * 2])
    if sys.byteorder == 'big':
        samples.byteswap()
    step = PEAK_RATE * PEAK_MS // 1000
    values = [max(max(block), -min(block)) if block else 0
              for block in (samples[i:i + step] for i in range(0, len(samples), step))]
    top = max(values) or 1
    Path(out).write_bytes(bytes(min(255, v * 255 // top) for v in values))
    return info['duration_ms']


def selftest(engine, out):
    send(status='Testing FFmpeg, six formats and editing…')
    tone = out / 'test.wav'
    execute([tool('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
             'sine=frequency=400:duration=2', str(tone)])
    for fmt in FORMATS:
        engine.convert_format(tone, out / ('converted.' + fmt), fmt)
    cut = engine.process_audio(tone, out/'short.wav', [(250, 1250)], True)
    tempo = engine.change_speed(tone, out/'tempo.wav', 2)
    send(status='Testing effects…')
    fx = Effects(normalize=-16., noise=1, pitch=2, eq='voice', fade_in=100, echo=True)
    styled = engine.process_audio(tone, out/'effects.wav', [], effects=fx)
    merged = engine.merge_audio_files([cut, tempo], out/'TrimToFit-check.mp3', crossfade_ms=200)
    if abs(probe(merged)['duration_ms'] - 1800) > 150 or probe(styled)['duration_ms'] < 1900:
        raise RuntimeError('Unexpected test output length.')
    send(status='Checking the offline YouTube components…')
    import yt_dlp
    import yt_dlp_ejs  # noqa: F401
    from trimtofit.core.youtube import options
    config = options(out, 'mp3', None)
    with yt_dlp.YoutubeDL(config) as client:
        if not any(r is not None and r.info and r.info.supported for r in client._js_runtimes.values()):
            raise RuntimeError('JavaScript runtime failed to start.')
    return merged


def run(job):
    """Run one job and return the result fields."""
    out = Path(job['work']).resolve()
    engine = AudioProcessor()
    mode = job['mode']
    progress = lambda value: send(progress=round(float(value), 3))
    if mode == 'check':
        return media(selftest(engine, out))
    paths = job.get('inputs', [])
    if mode == 'peaks':
        target = out / 'peaks.bin'
        return {'output': str(target), 'duration': peaks(paths[0], target), 'kind': 'peaks'}
    if mode == 'silence':
        found = engine.find_silence(paths[0], float(job.get('threshold', -40)),
                                    int(job.get('min_ms', 500)), int(job.get('pad_ms', 100)))
        return {'ranges': [list(r) for r in found], 'kind': 'ranges'}
    fmt = job['format']
    options = {}
    if job.get('bitrate'):
        options['bitrate'] = int(job['bitrate'])
    fx = Effects.from_dict(job['effects']) if job.get('effects') else None
    if mode == 'youtube':
        return media(engine.download_youtube(job['url'], out, fmt, lambda s: send(status=s), **options))
    if fmt not in FORMATS:
        raise ValueError('Select an audio format.')
    base = clean_title(Path(job.get('title') or 'audio').stem)
    if mode == 'parts':
        found = engine.export_parts(paths[0], ranges_from(job), out, base, fmt, progress,
                                    effects=fx, **options)
        return {'outputs': found, 'kind': 'parts'}
    suffix = job.get('suffix') or {'trim': '_edited', 'speed': '_speed', 'convert': '',
                                   'merge': ''}.get(mode, '_' + mode)
    dest = out / (base + suffix + '.' + fmt)
    if mode == 'trim':
        result = engine.process_audio(paths[0], dest, ranges_from(job), bool(job.get('keep')),
                                      progress, effects=fx, **options)
    elif mode == 'speed':
        result = engine.change_speed(paths[0], dest, float(job['speed']), progress, **options)
    elif mode == 'convert':
        result = engine.convert_format(paths[0], dest, fmt, progress, **options)
    elif mode == 'merge':
        result = engine.merge_audio_files(paths, dest, progress, gap_ms=int(job.get('gap_ms', 0)),
                                          crossfade_ms=int(job.get('crossfade_ms', 0)), **options)
    else:
        raise ValueError('Unknown operation.')
    return media(result)


def media(path):
    return {'output': str(path), 'duration': probe(path)['duration_ms'], 'kind': 'media'}


if __name__ == '__main__':
    try:
        result = run(json.load(sys.stdin))
        send(done=True, **result)
    except Exception as exc:
        message = str(exc) or type(exc).__name__
        send(error=re.sub(r'\s+', ' ', message)[-600:])
        sys.exit(1)
