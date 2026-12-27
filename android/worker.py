"""Single job JSON protocol for the Android test client. No GUI dependencies."""
import json
import os
from pathlib import Path
import re
import sys
from trimtofit.core.audio_processor import AudioProcessor, FORMATS, execute, probe
from trimtofit.utils.system_utils import tool
from trimtofit.utils.file_utils import clean_title


def send(**message):
    print(json.dumps(message, ensure_ascii=True), flush=True)


def milliseconds(value):
    value = value.strip()
    if not re.fullmatch(r'(?:\d+:){0,2}\d+(?:\.\d{1,3})?', value):
        raise ValueError('Use seconds or h:mm:ss.sss, for example 1:15.250.')
    parts = value.split(':')
    if any(float(n) >= 60 for n in parts[1:]):
        raise ValueError('Minutes and seconds after a colon must be below 60.')
    total = 0.
    for n in parts:
        total = 60 * total + float(n)
    return round(total * 1000)


def selections(lines):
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


def selftest(engine, out):
    send(status='Testing FFmpeg, six formats and editing…')
    tone = out / 'test.wav'
    execute([tool('ffmpeg'), '-v', 'error', '-nostdin', '-f', 'lavfi', '-i',
             'sine=frequency=400:duration=2', str(tone)])
    for fmt in FORMATS:
        engine.convert_format(tone, out / ('converted.' + fmt), fmt)
    cut = engine.process_audio(tone, out/'short.wav', [(250, 1250)], True)
    tempo = engine.change_speed(tone, out/'tempo.wav', 2)
    merged = engine.merge_audio_files([cut, tempo], out/'TrimToFit-check.mp3')
    if abs(probe(merged)['duration_ms'] - 2000) > 150:
        raise RuntimeError('Unexpected test output length.')
    send(status='Checking the offline YouTube components…')
    import yt_dlp
    import yt_dlp_ejs
    from trimtofit.core.youtube import options
    config = options(out, 'mp3', None)
    with yt_dlp.YoutubeDL(config) as client:
        if not any(r is not None and r.info and r.info.supported for r in client._js_runtimes.values()):
            raise RuntimeError('JavaScript runtime failed to start.')
    return merged


def run(job):
    out = Path(job['work']).resolve()
    engine = AudioProcessor()
    mode = job['mode']
    if mode == 'check':
        return selftest(engine, out)
    fmt = job['format']
    if mode == 'youtube':
        return engine.download_youtube(job['url'], out, fmt, lambda s: send(status=s))
    if fmt not in FORMATS:
        raise ValueError('Select an audio format.')
    paths = job['inputs']
    base = clean_title(Path(job['title']).stem)
    dest = out / (base + '_' + mode + '.' + fmt)
    if mode == 'trim':
        return engine.process_audio(paths[0],dest,selections(job['ranges']),job['keep'])
    if mode == 'speed':
        return engine.change_speed(paths[0], dest, float(job['speed']))
    if mode == 'convert':
        return engine.convert_format(paths[0], dest, fmt)
    if mode == 'merge':
        return engine.merge_audio_files(paths, dest)
    raise ValueError('Unknown operation.')


if __name__ == '__main__':
    try:
        path = run(json.load(sys.stdin))
        send(output=str(path), duration=probe(path)['duration_ms'])
    except Exception as exc:
        send(error=str(exc) or type(exc).__name__)
        sys.exit(1)
