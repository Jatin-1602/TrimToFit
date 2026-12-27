import functools
import http.server
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from trimtofit.core.audio_processor import AudioProcessor, FORMATS, encoder_args, probe
from trimtofit.core.youtube import canonical_url, options
from trimtofit.utils.system_utils import tool

URL = "https://youtu.be/abcdefghijk?si=abc"


def fixture(path, *args):
    subprocess.run([tool('ffmpeg'), '-v', 'error', '-nostdin', *args, str(path)], check=True)


class MediaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project = tempfile.TemporaryDirectory()
        cls.root = Path(cls.project.name) / 'Trim test हिन्दी % space'
        cls.root.mkdir()
        cls.audio = cls.root / 'tone.wav'
        cls.clip = cls.root / 'clip.mp4'
        cls.silent = cls.root / 'silent.mp4'
        fixture(cls.audio, '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4:sample_rate=44100')
        fixture(cls.clip, '-f', 'lavfi', '-i', 'color=c=blue:s=160x120:d=2',
                '-f', 'lavfi', '-i', 'sine=frequency=750:duration=2:sample_rate=48000',
                '-ac', '2', '-c:v', 'mpeg4', '-c:a', 'aac')
        fixture(cls.silent, '-i', str(cls.clip), '-an', '-c:v', 'copy')
        cls.engine = AudioProcessor()

    @classmethod
    def tearDownClass(cls):
        cls.project.cleanup()

    def test_remove_overlaps(self):
        ranges = [(2000, 3100), (500, 2500), (500, 700)]
        result = self.engine.process_audio(self.audio, self.root/'cut.wav', ranges)
        self.assertAlmostEqual(probe(result)['duration_ms'], 1400, delta=2)
        self.assertEqual(ranges[0], (2000, 3100))

    def test_keep_multiple(self):
        result = self.engine.process_audio(self.audio, self.root/'keep.wav',
            [(3000, 5000), (25, 1025), (750, 1500)], True)
        self.assertAlmostEqual(probe(result)['duration_ms'], 2475, delta=2)

    def test_keep_one(self):
        result = self.engine.process_audio(self.audio, self.root/'one.wav', [(125, 725)], True)
        self.assertAlmostEqual(probe(result)['duration_ms'], 600, delta=1)

    def test_invalid_ranges(self):
        for values in [[(500, 300)], [(-1, 50)], [(4000, 5000)], [(0, 4000)]]:
            with self.assertRaises(ValueError):
                self.engine.process_audio(self.audio, self.root/'empty.wav', values)
        self.assertFalse((self.root/'empty.wav').exists())

    def test_speeds(self):
        for factor in (0.5, 1, 1.35, 2):
            p = self.engine.change_speed(self.audio, self.root/'tempo.m4a', factor)
            self.assertAlmostEqual(probe(p)['duration_ms'], 4000/factor, delta=100)
        for invalid in (0.4, 2.1, float('nan')):
            with self.assertRaises(ValueError):
                self.engine.change_speed(self.audio, self.root/'out.mp3', invalid)

    def test_extract_all_formats(self):
        for fmt, codec in zip(FORMATS, ('mp3','pcm_s16le','flac','vorbis','aac','aac')):
            with self.subTest(fmt=fmt):
                p = self.engine.convert_format(self.clip, self.root/('nested/converted.'+fmt), fmt)
                self.assertEqual(probe(p)['codec_name'], codec)
                self.assertAlmostEqual(probe(p)['duration_ms'], 2000, delta=150)
                with self.assertRaises(ValueError):
                    probe(p, video=True)

    def test_merger(self):
        result = self.engine.merge_audio_files([self.audio, self.clip], self.root/'merge.mp3')
        self.assertAlmostEqual(probe(result)['duration_ms'], 6000, delta=100)
        self.assertEqual(probe(result)['channels'], 2)

    def test_missing_input_not_skipped(self):
        with self.assertRaises(FileNotFoundError):
            self.engine.merge_audio_files([self.audio,self.root/'missing.wav'], self.root/'bad.mp3')
        self.assertFalse((self.root/'bad.mp3').exists())

    def test_silent_and_corrupt(self):
        broken = self.root/'broken.wav'
        broken.write_bytes(b'bad')
        for file in (broken, self.silent):
            with self.assertRaises((RuntimeError,ValueError)):
                self.engine.convert_format(file, self.root/'bad.mp3', 'mp3')
        self.assertFalse((self.root/'bad.mp3').exists())

    def test_collision(self):
        dest = self.root/'untouched.mp3'
        dest.write_bytes(b'original')
        result = self.engine.convert_format(self.audio, dest, 'mp3')
        self.assertEqual(Path(result).name,'untouched_1.mp3')
        self.assertEqual(dest.read_bytes(), b'original')

    def test_links(self):
        for link in (URL,'www.youtube.com/shorts/abcdefghijk','https://music.youtube.com/watch?v=abcdefghijk&list=123',
                     'http://m.youtube.com/watch?v=abcdefghijk','youtube.com/embed/abcdefghijk'):
            self.assertEqual(canonical_url(link), 'https://www.youtube.com/watch?v=abcdefghijk')
        for link in ('file:///music.mp3','youtube.com.evil/watch?v=abcdefghijk',
                     'youtube.com/playlist?list=a','https://youtu.be/xx','https://youtube.com@elsewhere/watch?v=abcdefghijk'):
            with self.assertRaises(ValueError):
                canonical_url(link)

    def test_options(self):
        opts = options(self.root, 'video', None)
        self.assertNotIn('extractor_args', opts)
        self.assertFalse(opts.get('nocheckcertificate'))
        self.assertTrue(opts['noplaylist'])
        self.assertTrue(opts['js_runtimes'])
        self.assertIsNotNone(opts['match_filter']({'is_live': True}))

    def test_real_local_http_download(self):
        # Only replace the URL boundary. yt-dlp, HTTP, filesystem, FFmpeg and FFprobe are real.
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(self.root))
        server = http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            link = f'http://127.0.0.1:{server.server_port}/clip.mp4'
            with patch('trimtofit.core.youtube.canonical_url', return_value=link):
                for mode in ('video','mp3','m4a','mp3'):
                    msgs = []
                    result = self.engine.download_youtube(URL,self.root/'downloads',mode,msgs.append)
                    meta = probe(result,video=mode=='video')
                    self.assertAlmostEqual(meta['duration_ms'],2000,delta=150)
                    self.assertTrue(msgs)
                    if mode == 'mp3':
                        self.assertEqual(meta['codec_name'],'mp3')
            self.assertEqual(len(list((self.root/'downloads').iterdir())),4)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_no_false_success(self):
        from yt_dlp import YoutubeDL
        with patch.object(YoutubeDL, 'extract_info', return_value={'title':'missing'}):
            with self.assertRaises(RuntimeError):
                self.engine.download_audio_from_youtube(URL,self.root/'incomplete')
        self.assertEqual(list((self.root/'incomplete').iterdir()),[])

    def test_separate_streams_and_fallback(self):
        """Reject the preferred audio stream, then fetch and mux the available pair."""
        from yt_dlp import YoutubeDL
        fixture(self.root/'voice.m4a', '-i', str(self.clip), '-vn', '-c:a','copy')
        requests = []
        class Handler(http.server.SimpleHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                if self.path == '/unavailable.m4a':
                    return self.send_error(403)
                super().do_GET()
            def log_message(self,*args):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1',0),
            functools.partial(Handler, directory=str(self.root)))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}/'
        def synthetic(client, url, download):
            return client.process_ie_result({
                'id':'abcdefghijk', 'title':'Split | clip', 'extractor':'test', 'extractor_key':'Test',
                'webpage_url': URL, 'formats': [
                  dict(format_id='V',url=base+'silent.mp4',ext='mp4',vcodec='mpeg4',acodec='none'),
                  dict(format_id='A',url=base+'voice.m4a',ext='m4a',vcodec='none',acodec='aac',abr=96),
                  dict(format_id='B',url=base+'unavailable.m4a',ext='m4a',vcodec='none',acodec='aac',abr=192),
                ]}, download=download)
        try:
            with patch.object(YoutubeDL,'extract_info',synthetic):
                result=self.engine.download_youtube(URL, self.root/'stream-merge','video')
                self.assertIn('/unavailable.m4a',requests)
                self.assertIn('/voice.m4a',requests)
                self.assertIn('/silent.mp4',requests)
                self.assertAlmostEqual(probe(result,video=True)['duration_ms'],2000,delta=150)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


class QualityTest(unittest.TestCase):
    """Lossy output follows the source bitrate, and cover art survives edits."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.cover = cls.root / 'cover.jpg'
        fixture(cls.cover, '-f', 'lavfi', '-i', 'color=c=red:s=64x64', '-frames:v', '1')
        # Noise makes the encoder actually use the bitrate it is given.
        noise = ['-f', 'lavfi', '-i', 'anoisesrc=duration=4:amplitude=0.3:sample_rate=44100']
        cls.hq = cls.root / 'hq.mp3'
        fixture(cls.hq, *noise, '-i', str(cls.cover), '-map', '0', '-map', '1', '-c:a', 'libmp3lame',
                '-b:a', '320k', '-c:v', 'copy', '-disposition:v', 'attached_pic',
                '-id3v2_version', '3', '-metadata', 'title=Song', '-metadata', 'artist=Singer')
        cls.lq = cls.root / 'lq.mp3'
        fixture(cls.lq, *noise, '-c:a', 'libmp3lame', '-b:a', '96k')
        cls.wav = cls.root / 'lossless.wav'
        fixture(cls.wav, *noise, '-ac', '2')
        cls.engine = AudioProcessor()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def kbps(self, path):
        return probe(path)['bitrate'] / 1000

    def test_bitrate_follows_source(self):
        trimmed = self.engine.process_audio(self.hq, self.root / 'hq_cut.mp3', [(500, 1500)])
        self.assertAlmostEqual(self.kbps(trimmed), 320, delta=10)
        faster = self.engine.change_speed(self.lq, self.root / 'lq_fast.mp3', 1.5)
        self.assertAlmostEqual(self.kbps(faster), 96, delta=10)
        # FFmpeg's AAC encoder undershoots its target, so check the request and beat the old 192k.
        self.assertIn('320k', encoder_args('m4a', [probe(self.hq)]))
        aac = self.engine.convert_format(self.hq, self.root / 'hq.m4a', 'm4a')
        self.assertGreater(self.kbps(aac), 200)
        self.assertIn('192k', encoder_args('mp3', [{'bitrate': None}]))

    def test_lossless_source_capped(self):
        mp3 = self.engine.convert_format(self.wav, self.root / 'from_wav.mp3', 'mp3')
        self.assertAlmostEqual(self.kbps(mp3), 320, delta=10)

    def test_merge_uses_best_source(self):
        merged = self.engine.merge_audio_files([self.lq, self.hq], self.root / 'merged.mp3')
        self.assertAlmostEqual(self.kbps(merged), 320, delta=10)

    def test_cover_art_and_tags_kept(self):
        for ext in ('mp3', 'flac', 'm4a'):
            with self.subTest(ext=ext):
                out = self.engine.process_audio(self.hq, self.root / f'art.{ext}', [(0, 1000)])
                self.assertIsNotNone(probe(out)['art'])
        tags = subprocess.run([tool('ffprobe'), '-v', 'error', '-show_entries',
                               'format_tags=title,artist', '-of', 'default=nw=1', str(self.root / 'art.mp3')],
                              capture_output=True, text=True, check=True).stdout
        self.assertIn('Song', tags)
        self.assertIn('Singer', tags)

    def test_formats_without_art_still_work(self):
        for ext in ('ogg', 'aac', 'wav'):
            with self.subTest(ext=ext):
                out = self.engine.convert_format(self.hq, self.root / f'noart.{ext}', ext)
                self.assertIsNone(probe(out)['art'])
                self.assertAlmostEqual(probe(out)['duration_ms'], 4000, delta=150)
