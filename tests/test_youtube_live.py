"""Live YouTube download check against a real video.

Runs with the normal suite. It is skipped only when youtube.com cannot be
reached (offline machine). Set TRIMTOFIT_SKIP_LIVE=1 to skip it on purpose,
or TRIMTOFIT_LIVE_URL to test a different video.
"""
import os
from pathlib import Path
import socket
import tempfile
import unittest

from trimtofit.core.audio_processor import AudioProcessor, probe
from trimtofit.core.youtube import canonical_url

LIVE_URL = os.environ.get(
    'TRIMTOFIT_LIVE_URL',
    'https://www.youtube.com/watch?v=7c3-Gei5j4w&list=RD7c3-Gei5j4w&start_radio=1')


def online():
    try:
        socket.create_connection(('www.youtube.com', 443), timeout=5).close()
        return True
    except OSError:
        return False


@unittest.skipIf(os.environ.get('TRIMTOFIT_SKIP_LIVE') == '1', 'TRIMTOFIT_SKIP_LIVE=1')
@unittest.skipUnless(online(), 'youtube.com is not reachable')
class LiveYouTubeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dest = Path(cls.tmp.name)
        cls.engine = AudioProcessor()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_playlist_link_becomes_single_video(self):
        self.assertEqual(canonical_url(LIVE_URL),
                         'https://www.youtube.com/watch?v=' + canonical_url(LIVE_URL)[-11:])
        self.assertNotIn('list=', canonical_url(LIVE_URL))

    def download(self, mode):
        messages = []
        path = self.engine.download_youtube(LIVE_URL, self.dest / mode, mode, messages.append)
        self.assertTrue(Path(path).is_file(), path)
        self.assertTrue(messages)
        # Only the one finished file is left; no temp folders or partial files.
        self.assertEqual([p.name for p in (self.dest / mode).iterdir()], [Path(path).name])
        return path

    def test_mp3(self):
        meta = probe(self.download('mp3'))
        self.assertEqual(meta['codec_name'], 'mp3')
        self.assertGreater(meta['duration_ms'], 10_000)

    def test_video_with_audio(self):
        meta = probe(self.download('video'), video=True)
        self.assertGreater(meta['duration_ms'], 10_000)


if __name__ == '__main__':
    unittest.main()
