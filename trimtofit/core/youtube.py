"""Download one YouTube item, then verify the actual files produced."""
from pathlib import Path
import re
import tempfile
import time
from urllib.parse import urlsplit, parse_qs

from trimtofit.core.audio_processor import AudioProcessor, Cancelled, FORMATS, check_cancel, notify, probe
from trimtofit.utils.file_utils import clean_title, publish
from trimtofit.utils.system_utils import find_tool, tool


def canonical_url(url):
    url = url.strip()
    parsed = urlsplit(url if '://' in url else 'https://' + url)
    host = parsed.netloc.lower()
    parts = parsed.path.strip('/').split('/')
    video_id = ''
    if host in ('youtu.be', 'www.youtu.be') and len(parts) == 1:
        video_id = parts[0]
    if host in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com',
                'youtube-nocookie.com', 'www.youtube-nocookie.com'):
        if parts == ['watch']:
            video_id = parse_qs(parsed.query).get('v', [''])[0]
        elif len(parts) == 2 and parts[0] in ('shorts', 'embed', 'live', 'v'):
            video_id = parts[1]
    if parsed.scheme not in ('http', 'https') or not re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id):
        raise ValueError('Paste a single YouTube video or Shorts link. Playlists are unsupported.')
    return 'https://www.youtube.com/watch?v=' + video_id


class DownloadLog:
    def __init__(self, callback):
        self.callback = callback
        self.failed = 0

    def debug(self, message):
        pass

    def warning(self, message):
        if 'Unable to download format' in message:
            self.failed += 1
            notify(self.callback, f'Checking another stream… ({self.failed} unavailable)')

    def error(self, message):
        # The exception is reported by download(). Avoid sending signed URLs to the UI.
        pass


def options(work, mode, callback, cancel=None):
    last = 0.
    def progress(event):
        nonlocal last
        check_cancel(cancel)
        if event['status'] == 'downloading' and time.monotonic() - last > .25:
            last = time.monotonic()
            size = event.get('total_bytes') or event.get('total_bytes_estimate')
            n = event.get('downloaded_bytes') or 0
            status = f'{min(100, n*100/size):.1f}%' if size else f'{n/1048576:.1f} MB'
            notify(callback, 'Downloading ' + status)
        if event['status'] == 'finished':
            notify(callback, 'Finishing stream…')

    runtimes = {k: {'path': path} for k, binary in
                [('deno', 'deno'), ('node', 'node'), ('quickjs', 'qjs')]
                if (path := find_tool(binary))}
    if not runtimes:
        raise RuntimeError('Install Deno or Node.js for YouTube, then reopen TrimToFit.')
    tool('ffprobe')
    return {
        'format': ('bv[ext=mp4][vcodec^=avc1]+ba[ext=m4a]/b[ext=mp4]/bv+ba/b'
                   if mode == 'video' else 'ba/b'),
        # Probe selected representations, falling back if a stream is unavailable.
        'check_formats': 'selected',
        'outtmpl': 'source.%(ext)s',
        'paths': {'home': str(work)},
        'ffmpeg_location': tool('ffmpeg'),
        'js_runtimes': runtimes,
        'compat_opts': {'no-certifi'},  # use trusted system roots, keep TLS verification
        'progress_hooks': [progress], 'logger': DownloadLog(callback),
        'noplaylist': True, 'quiet': True, 'noprogress': True, 'no_color': True,
        'socket_timeout': 25, 'retries': 3, 'extractor_retries': 2,
        'fragment_retries': 3, 'skip_unavailable_fragments': False,
        'overwrites': False, 'ignoreerrors': False,
        'cachedir': False,
        'match_filter': _single_recording,
    }


def _single_recording(info, *, incomplete=False):
    if info.get('is_live') or info.get('live_status') in ('is_live', 'is_upcoming'):
        return 'Live streams are unsupported. Choose a recorded video.'


def download(url, folder, mode='mp3', callback=None, bitrate=None, cancel=None):
    url = canonical_url(url)
    if mode not in (*FORMATS, 'video'):
        raise ValueError('Choose an audio format or video.')
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError('Install yt-dlp[default] from requirements.txt to enable YouTube.') from exc
    dest = Path(folder).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    notify(callback, 'Checking video…')
    with tempfile.TemporaryDirectory(prefix='.yt-', dir=dest) as tmp:
        work = Path(tmp)
        try:
            with yt_dlp.YoutubeDL(options(work, mode, callback, cancel)) as ydl:
                info = ydl.extract_info(url, download=True)
        except Cancelled:
            raise
        except yt_dlp.utils.DownloadError as exc:
            if cancel is not None and cancel.is_set():
                raise Cancelled() from exc
            msg = re.sub(r'\x1b\[[\d;]*m', '', str(exc))
            if 'requested format is not available' in msg.lower():
                raise RuntimeError('No playable stream was available for this link. Check video '
                                   'access or convert a local file you own.') from exc
            if '403' in msg or 'sign in' in msg.lower() or 'bot' in msg.lower():
                raise RuntimeError('YouTube refused this request. Check video access and update '
                                   'yt-dlp. You can also convert a local video you own.') from exc
            raise RuntimeError(re.sub(r'https?://\S+', '[URL]', msg)[-650:]) from exc
        check_cancel(cancel)
        if not info:
            raise RuntimeError('No video was returned. Choose an available recorded video.')
        reason = _single_recording(info)
        if reason:
            raise RuntimeError(reason)
        files = [f for f in work.glob('source.*') if f.is_file() and
                 f.suffix.lower() in {'.mp4', '.mkv', '.webm', '.m4a', '.opus', '.ogg',
                                      '.mp3', '.flac', '.wav', '.aac', '.3gp', '.mov'}]
        if len(files) != 1:
            raise RuntimeError('No complete, unambiguous media file was produced. Try again.')
        source = files[0]
        title = clean_title(info.get('title') or info.get('id') or 'YouTube')
        if mode == 'video':
            notify(callback, 'Checking video and audio tracks…')
            probe(source, video=True)
            return publish(source, dest / (title + source.suffix))
        notify(callback, 'Converting to ' + mode.upper() + '…')
        return AudioProcessor().convert_format(source, dest / f'{title}.{mode}', mode,
                                               bitrate=bitrate, cancel=cancel)
