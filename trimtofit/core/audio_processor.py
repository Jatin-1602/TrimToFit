"""Disk-backed, sample-accurate audio editing using FFmpeg and FFprobe."""
import json
import math
from pathlib import Path
import subprocess
import tempfile
import time

from trimtofit.core.effects import SMOOTH_MS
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
# Lossy outputs follow the source bitrate within these limits (bits per second).
DEFAULT_BITRATE, MIN_BITRATE, MAX_BITRATE = 192000, 64000, 320000
# Containers that can carry cover art copied from the source.
ART_FORMATS = {'mp3', 'flac', 'm4a'}


def notify(callback, value):
    if callback:
        callback(value)


class Cancelled(Exception):
    """Raised when the user cancels a running job."""

    def __init__(self, message='Cancelled.'):
        super().__init__(message)


def check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled()


def execute(cmd, timeout=None, cancel=None, want_stderr=False):
    """Run a tool and return its output (and stderr if want_stderr).

    cancel is an optional threading.Event that stops it."""
    check_cancel(cancel)
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    deadline = None if timeout is None else time.monotonic() + timeout
    while True:
        try:
            out, err = proc.communicate(timeout=.2)
            break
        except subprocess.TimeoutExpired:
            stop = cancel is not None and cancel.is_set()
            late = deadline is not None and time.monotonic() > deadline
            if stop or late:
                proc.kill()
                proc.communicate()
                if stop:
                    raise Cancelled()
                raise RuntimeError('Timed out reading the media file.')
    if proc.returncode:
        raise RuntimeError(err.strip()[-1200:] or 'Media processing failed.')
    return (out, err) if want_stderr else out


def probe(path, video=False):
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f'File not found: {path.name}')
    if not path.stat().st_size:
        raise ValueError(f'{path.name} is empty.')
    info = json.loads(execute([
        tool('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-show_entries', 'stream=index,codec_type,codec_name,duration,sample_rate,channels,bit_rate:stream_disposition=attached_pic:format=duration,bit_rate,format_name',
        '-of', 'json', str(path)], timeout=90))
    streams = info.get('streams', [])
    audio = next((s for s in streams if s.get('codec_type') == 'audio'), None)
    if audio is None:
        raise ValueError(f'No audio track in {path.name}. Choose a file with sound.')
    if video and not any(s.get('codec_type') == 'video' and
                         not s.get('disposition', {}).get('attached_pic') for s in streams):
        raise ValueError('Download did not contain a video track.')
    durations = [audio.get('duration'), info.get('format', {}).get('duration')]
    if info.get('format', {}).get('format_name') == 'aac':
        # Raw ADTS AAC has no length header and FFprobe only estimates it. Count frames instead.
        durations.insert(0, _counted_aac_duration(path, audio))
    for duration in durations:
        try:
            ms = round(float(duration) * 1000)
            if ms > 0:
                return dict(audio, duration_ms=ms, bitrate=_audio_bitrate(audio, info, streams),
                            art=next((s['index'] for s in streams if s.get('codec_type') == 'video'
                                      and s.get('disposition', {}).get('attached_pic')), None))
        except (TypeError, ValueError, OverflowError):
            continue
    raise ValueError(f'Cannot read a positive duration from {path.name}.')


def _counted_aac_duration(path, audio):
    try:
        out = json.loads(execute([
            tool('ffprobe'), '-v', 'error', '-select_streams', 'a:0', '-count_packets',
            '-show_entries', 'stream=nb_read_packets', '-of', 'json', str(path)], timeout=90))
        packets = int(out['streams'][0]['nb_read_packets'])
        return packets * 1024 / int(audio['sample_rate'])   # AAC frames hold 1024 samples
    except (KeyError, IndexError, TypeError, ValueError, RuntimeError):
        return None


def _audio_bitrate(audio, info, streams):
    # The container bitrate includes any real video track, so only trust it for audio-only files.
    has_video = any(s.get('codec_type') == 'video' and not s.get('disposition', {}).get('attached_pic')
                    for s in streams)
    for value in (audio.get('bit_rate'), None if has_video else info.get('format', {}).get('bit_rate')):
        try:
            bps = int(value)
        except (TypeError, ValueError):
            continue
        if bps > 0:
            return bps
    return None


def encoder_args(ext, sources, bitrate=None):
    """Codec options for ext. The bitrate is the one chosen, else matched to the best source."""
    args = list(FORMATS[ext])
    if '-b:a' in args:
        rates = [s['bitrate'] for s in sources if s.get('bitrate')]
        if bitrate:
            bps = max(MIN_BITRATE, min(MAX_BITRATE, int(bitrate)))
        else:
            bps = max(MIN_BITRATE, min(MAX_BITRATE, max(rates))) if rates else DEFAULT_BITRATE
        args[args.index('-b:a') + 1] = f'{bps // 1000}k'
    return args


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


def render(paths, output, filters, progress, sources=(), bitrate=None, cancel=None,
           overwrite=False):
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
        codec = encoder_args(ext, sources, bitrate)
        tail = ['-sn', '-dn', '-map_chapters', '-1'] + codec + [str(staged)]
        art = sources[0].get('art') if sources else None
        if art is not None and ext in ART_FORMATS:
            keep_art = ['-map', f'0:{art}', '-c:v', 'copy', '-disposition:v:0', 'attached_pic']
            if ext == 'mp3':
                keep_art += ['-id3v2_version', '3']
            try:
                execute(args + filters + keep_art + tail, cancel=cancel)
            except RuntimeError:
                # Some pictures cannot go into some containers. Keep the audio rather than fail.
                Path(staged).unlink(missing_ok=True)
                execute(args + filters + ['-vn'] + tail, cancel=cancel)
        else:
            execute(args + filters + ['-vn'] + tail, cancel=cancel)
        notify(progress, .9)
        probe(staged)
        check_cancel(cancel)
        actual = publish(staged, dest, overwrite)
    notify(progress, 1.)
    return actual


class AudioProcessor:
    """Editing operations. Each one also accepts these keyword options:

    bitrate   -- bits per second for MP3/M4A/AAC, instead of matching the source
    cancel    -- threading.Event; setting it stops the job and raises Cancelled
    overwrite -- replace an existing output file instead of adding a _1 suffix
    """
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
                      keep_selected_ranges=False, progress_callback=None, effects=None,
                      **options):
        """Cut, then apply effects (an Effects object) in one pass.

        With no ranges in remove mode the whole file is kept, so this also applies
        effects to a whole file.
        """
        notify(progress_callback, .05)
        source = probe(input_path)
        total = source['duration_ms']
        ranges = (normalized(remove_ranges_ms, total) if keep_selected_ranges
                  else self.invert_ranges(remove_ranges_ms, total))
        if not ranges:
            raise ValueError('This selection leaves no audio. Adjust the ranges or change mode.')
        count = len(ranges)
        smooth = effects is not None and effects.smooth_cuts
        graph = ['[0:a:0]asetpts=N/SR/TB,asplit=' + str(count) +
                 ''.join(f'[in{i}]' for i in range(count))]
        for i, (start, end) in enumerate(ranges):
            until = '' if end == total else f':end={end/1000:.3f}'
            fades = ''
            length = end - start
            if smooth and length > 4 * SMOOTH_MS:
                fades = (f',afade=t=in:st=0:d={SMOOTH_MS/1000:.3f}'
                         f',afade=t=out:st={(length - SMOOTH_MS)/1000:.3f}:d={SMOOTH_MS/1000:.3f}')
            graph.append(f'[in{i}]atrim=start={start/1000:.3f}{until},'
                         f'asetpts=PTS-STARTPTS{fades}[p{i}]')
        extra = []
        chain = []
        if effects is not None and effects.active():
            kept = sum(end - start for start, end in ranges)
            chain, extra = effects.chain(kept, int(source.get('channels') or 2),
                                         int(source.get('sample_rate') or 44100))
        joined = ''.join(f'[p{i}]' for i in range(count)) + f'concat=n={count}:v=0:a=1'
        graph.append(joined + ('[cat];[cat]' + ','.join(chain) + '[out]' if chain else '[out]'))
        return render([input_path], output_path,
                      ['-filter_complex', ';'.join(graph), '-map', '[out]'] + extra,
                      progress_callback, [source], **options)

    def export_parts(self, input_path, ranges_ms, folder, stem, ext, progress_callback=None,
                     effects=None, cancel=None, **options):
        """Save each range as its own file: <stem>_part01.<ext>, ... Returns the paths."""
        ranges = sorted(ranges_ms)
        if not ranges:
            raise ValueError('Add at least one selection to export.')
        width = max(2, len(str(len(ranges))))
        paths = []
        for i, rng in enumerate(ranges):
            check_cancel(cancel)

            def part_progress(value, i=i):
                notify(progress_callback, (i + value) / len(ranges))
            out = Path(folder) / f'{stem}_part{i + 1:0{width}d}.{ext}'
            paths.append(self.process_audio(input_path, out, [rng], True, part_progress,
                                            effects=effects, cancel=cancel, **options))
        return paths

    def find_silence(self, input_path, threshold_db=-40., min_ms=500, pad_ms=100, cancel=None):
        """Quiet stretches as [(start_ms, end_ms)], shrunk by pad_ms on each side."""
        duration = probe(input_path)['duration_ms']
        _, err = execute([tool('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'info', '-i',
                          str(Path(input_path).resolve()), '-map', '0:a:0', '-af',
                          f'silencedetect=noise={threshold_db:g}dB:d={min_ms / 1000:.3f}',
                          '-f', 'null', '-'], cancel=cancel, want_stderr=True)
        found, start = [], None
        for line in err.splitlines():
            if 'silence_start:' in line:
                start = max(0., float(line.split('silence_start:')[1].split()[0]))
            elif 'silence_end:' in line and start is not None:
                end = float(line.split('silence_end:')[1].split()[0])
                found.append((start, end))
                start = None
        if start is not None:   # silent until the end
            found.append((start, duration / 1000))
        ranges = []
        for a, b in found:
            a_ms = round(a * 1000) + (pad_ms if a > 0 else 0)
            b_ms = round(b * 1000) - (pad_ms if round(b * 1000) < duration else 0)
            b_ms = min(b_ms, duration)
            if b_ms - a_ms >= 20:
                ranges.append((a_ms, b_ms))
        return ranges

    def change_speed(self, input_path, output_path, speed_factor, progress_callback=None,
                     **options):
        if not math.isfinite(speed_factor) or not 0.5 <= speed_factor <= 2:
            raise ValueError('Choose a speed between 0.5× and 2×.')
        notify(progress_callback, .05)
        source = probe(input_path)
        return render([input_path], output_path, ['-map', '0:a:0', '-af', f'atempo={speed_factor}'],
                      progress_callback, [source], **options)

    def convert_format(self, input_path, output_path, target_format, progress_callback=None,
                       **options):
        fmt = target_format.lower()
        if fmt not in FORMATS or Path(output_path).suffix.lower() != '.' + fmt:
            raise ValueError('The output extension must match a supported audio format.')
        notify(progress_callback, .05)
        source = probe(input_path)
        return render([input_path], output_path, ['-map', '0:a:0'], progress_callback, [source], **options)

    def merge_audio_files(self, input_paths, output_path, progress_callback=None, gap_ms=0,
                          crossfade_ms=0, **options):
        """Join files in order. gap_ms adds silence between them; crossfade_ms overlaps them."""
        paths = list(input_paths)
        if len(paths) < 2:
            raise ValueError('Select at least two files.')
        if gap_ms < 0 or crossfade_ms < 0 or (gap_ms and crossfade_ms):
            raise ValueError('Choose either a gap or a crossfade.')
        sources = []
        for i, path in enumerate(paths):
            notify(progress_callback, .3 * i / len(paths))
            sources.append(probe(path))
        if crossfade_ms:
            for i, src in enumerate(sources):
                needed = crossfade_ms * (1 if i in (0, len(sources) - 1) else 2)
                if src['duration_ms'] <= needed:
                    raise ValueError(f'{Path(paths[i]).name} is too short for a '
                                     f'{crossfade_ms / 1000:g} s crossfade.')
        rate = min(48000, int(sources[0]['sample_rate']))
        layout = 'mono' if all(s['channels'] == 1 for s in sources) else 'stereo'
        n = len(paths)
        graph = []
        for i in range(n):
            pad = f',apad=pad_dur={gap_ms / 1000:.3f}' if gap_ms and i < n - 1 else ''
            graph.append(f'[{i}:a:0]aresample={rate},aformat=channel_layouts={layout},'
                         f'asetpts=N/SR/TB{pad}[p{i}]')
        if crossfade_ms:
            last = 'p0'
            for i in range(1, n):
                label = 'out' if i == n - 1 else f'x{i}'
                graph.append(f'[{last}][p{i}]acrossfade=d={crossfade_ms / 1000:.3f}'
                             f':c1=tri:c2=tri[{label}]')
                last = label
        else:
            graph.append(''.join(f'[p{i}]' for i in range(n)) + f'concat=n={n}:v=0:a=1[out]')
        return render(paths, output_path, ['-filter_complex', ';'.join(graph), '-map', '[out]'],
                      progress_callback, sources, **options)

    def download_audio_from_youtube(self, youtube_url, output_folder, progress_callback=None):
        return self.download_youtube(youtube_url, output_folder, 'mp3', progress_callback)

    def download_youtube(self, url, folder, mode='mp3', progress_callback=None, **options):
        """options: bitrate, cancel (see render)."""
        from trimtofit.core.youtube import download
        return download(url, folder, mode, progress_callback, **options)
