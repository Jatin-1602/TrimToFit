"""Disk-backed, sample-accurate audio editing using FFmpeg and FFprobe."""
import json
import math
from pathlib import Path
import subprocess
import tempfile

from trimtofit.utils.file_utils import publish
from trimtofit.utils.system_utils import tool

FORMATS = {
    'mp3': ['-c:a', 'libmp3lame', '-b:a', '192k'],
    'wav': ['-c:a', 'pcm_s16le', '-rf64', 'auto'],
    'flac': ['-c:a', 'flac'],
    'ogg': ['-c:a', 'libvorbis', '-q:a', '5'],
    'm4a': ['-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-f', 'ipod'],
    'aac': ['-c:a', 'aac', '-b:a', '192k', '-f', 'adts'],
}


def notify(callback, value):
    if callback:
        callback(value)


def execute(cmd, timeout=None):
    try:
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, encoding="utf-8", errors="replace",
                                timeout=timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('Timed out reading the media file.') from exc
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[-1200:] or 'Media processing failed.')
    return result.stdout


def probe(path, video=False):
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f'File not found: {path.name}')
    if not path.stat().st_size:
        raise ValueError(f'{path.name} is empty.')
    info = json.loads(execute([
        tool('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-show_entries', 'stream=codec_type,codec_name,duration,sample_rate,channels:stream_disposition=attached_pic:format=duration',
        '-of', 'json', str(path)], timeout=90))
    streams = info.get('streams', [])
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
    if audio is None:
        raise ValueError(f'No audio track in {path.name}. Choose a file with sound.')
    if video and not any(s.get('codec_type') == 'video' and
                         not s.get('disposition', {}).get('attached_pic') for s in streams):
        raise ValueError('Download did not contain a video track.')
    for duration in (audio.get('duration'), info.get('format', {}).get('duration')):
        try:
            ms = round(float(duration) * 1000)
            if ms > 0:
                return dict(audio, duration_ms=ms)
        except (TypeError, ValueError, OverflowError):
            continue
    raise ValueError(f'Cannot read a positive duration from {path.name}.')


def normalized(ranges, duration):
    merged = []
    for start, end in sorted(ranges):
        if not 0 <= start < end or start >= duration:
            raise ValueError(f'Invalid range {start/1000:g}–{end/1000:g} s for {duration/1000:g} s of audio.')
        end = min(end, duration)
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def render(paths, output, filters, progress):
    dest = Path(output).absolute()
    ext = dest.suffix[1:].lower()
    if ext not in FORMATS:
        raise ValueError('Choose MP3, WAV, FLAC, OGG, M4A or AAC for audio output.')
    dest.parent.mkdir(parents=True, exist_ok=True)
    args = [tool('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'error', '-xerror']
    for path in paths:
        args += ['-protocol_whitelist', 'file,pipe', '-i', str(Path(path).resolve())]
    with tempfile.TemporaryDirectory(prefix='.trim-', dir=dest.parent) as work:
        staged = Path(work) / ('audio.' + ext)
        notify(progress, .35)
        execute(args + filters + ['-vn', '-sn', '-dn', '-map_chapters', '-1'] +
                FORMATS[ext] + [str(staged)])
        notify(progress, .9)
        probe(staged)
        actual = publish(staged, dest)
    notify(progress, 1.)
    return actual


class AudioProcessor:
    def invert_ranges(self, remove_ranges, total_duration_ms):
        result, cursor = [], 0
        for start, end in normalized(remove_ranges, total_duration_ms):
            if start > cursor:
                result.append((cursor, start))
            cursor = end
        if cursor < total_duration_ms:
            result.append((cursor, total_duration_ms))
        return result

    def process_audio(self, input_path, output_path, remove_ranges_ms,
                      keep_selected_ranges=False, progress_callback=None):
        notify(progress_callback, .05)
        total = probe(input_path)['duration_ms']
        ranges = (normalized(remove_ranges_ms, total) if keep_selected_ranges
                  else self.invert_ranges(remove_ranges_ms, total))
        if not ranges:
            raise ValueError('This selection leaves no audio. Adjust the ranges or change mode.')
        count = len(ranges)
        graph = ['[0:a:0]asetpts=N/SR/TB,asplit=' + str(count) +
                 ''.join(f'[in{i}]' for i in range(count))]
        for i, (start, end) in enumerate(ranges):
            until = '' if end == total else f':end={end/1000:.3f}'
            graph.append(f'[in{i}]atrim=start={start/1000:.3f}{until},asetpts=PTS-STARTPTS[p{i}]')
        graph.append(''.join(f'[p{i}]' for i in range(count)) + f'concat=n={count}:v=0:a=1[out]')
        return render([input_path], output_path, ['-filter_complex', ';'.join(graph), '-map', '[out]'],
                      progress_callback)

    def change_speed(self, input_path, output_path, speed_factor, progress_callback=None):
        if not math.isfinite(speed_factor) or not 0.5 <= speed_factor <= 2:
            raise ValueError('Choose a speed between 0.5× and 2×.')
        notify(progress_callback, .05)
        probe(input_path)
        return render([input_path], output_path, ['-map', '0:a:0', '-af', f'atempo={speed_factor}'],
                      progress_callback)

    def convert_format(self, input_path, output_path, target_format, progress_callback=None):
        fmt = target_format.lower()
        if fmt not in FORMATS or Path(output_path).suffix.lower() != '.' + fmt:
            raise ValueError('The output extension must match a supported audio format.')
        notify(progress_callback, .05)
        probe(input_path)
        return render([input_path], output_path, ['-map', '0:a:0'], progress_callback)

    def merge_audio_files(self, input_paths, output_path, progress_callback=None):
        paths = list(input_paths)
        if len(paths) < 2:
            raise ValueError('Select at least two files.')
        sources = []
        for i, path in enumerate(paths):
            notify(progress_callback, .3 * i / len(paths))
            sources.append(probe(path))
        rate = min(48000, int(sources[0]['sample_rate']))
        layout = 'mono' if all(s['channels'] == 1 for s in sources) else 'stereo'
        graph = [f'[{i}:a:0]aresample={rate},aformat=channel_layouts={layout},asetpts=N/SR/TB[p{i}]'
                 for i in range(len(paths))]
        graph.append(''.join(f'[p{i}]' for i in range(len(paths))) +
                     f'concat=n={len(paths)}:v=0:a=1[out]')
        return render(paths, output_path, ['-filter_complex', ';'.join(graph), '-map', '[out]'],
                      progress_callback)

    def download_audio_from_youtube(self, youtube_url, output_folder, progress_callback=None):
        return self.download_youtube(youtube_url, output_folder, 'mp3', progress_callback)

    def download_youtube(self, url, folder, mode='mp3', progress_callback=None):
        from trimtofit.core.youtube import download
        return download(url, folder, mode, progress_callback)
