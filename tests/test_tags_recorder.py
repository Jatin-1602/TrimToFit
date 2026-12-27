"""Tag and cover editing for each format, and the recorder (with a fake microphone)."""
import io
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest

import numpy as np
from PIL import Image

from trimtofit.core.audio_processor import probe
from trimtofit.core.recorder import Recorder
from trimtofit.core.tags import read_cover, read_tags, set_cover, write_tags
from trimtofit.utils.system_utils import tool


def fixture(path, *args):
    subprocess.run([tool('ffmpeg'), '-v', 'error', '-nostdin', '-y', *args, str(path)], check=True)


class TagsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        tone = ['-f', 'lavfi', '-i', 'sine=duration=1']
        cls.files = {}
        for ext, codec in (('mp3', 'libmp3lame'), ('flac', 'flac'), ('m4a', 'aac'), ('ogg', 'libvorbis')):
            path = cls.root / f'song.{ext}'
            fixture(path, *tone, '-c:a', codec)
            cls.files[ext] = path
        cls.png = cls.root / 'cover.png'
        Image.new('RGB', (40, 30), 'red').save(cls.png)
        cls.jpg = cls.root / 'cover.jpg'
        Image.new('RGB', (20, 20), 'blue').save(cls.jpg)
        cls.not_image = cls.root / 'notes.txt'
        cls.not_image.write_text('hello')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_round_trip_every_format(self):
        values = {'title': 'Chaand Baaliyan', 'artist': 'Aditya A', 'album': 'Singles',
                  'albumartist': 'Aditya A', 'date': '2022', 'genre': 'Indie',
                  'tracknumber': '3/12', 'comment': 'Trimmed with TrimToFit · हिन्दी'}
        for ext, path in self.files.items():
            with self.subTest(ext=ext):
                write_tags(path, values)
                self.assertEqual(read_tags(path), values)
                write_tags(path, {'comment': '', 'genre': 'Pop'})     # partial update
                got = read_tags(path)
                self.assertEqual((got['comment'], got['genre'], got['title']),
                                 ('', 'Pop', 'Chaand Baaliyan'))
                self.assertAlmostEqual(probe(path)['duration_ms'], 1000, delta=80)  # still plays

    def test_cover_every_format(self):
        for ext, path in self.files.items():
            with self.subTest(ext=ext):
                set_cover(path, self.png)
                data, mime = read_cover(path)
                self.assertEqual(mime, 'image/png')
                self.assertEqual(Image.open(io.BytesIO(data)).size, (40, 30))
                set_cover(path, self.jpg)
                self.assertEqual(read_cover(path)[1], 'image/jpeg')
                set_cover(path, None)
                self.assertIsNone(read_cover(path))
                self.assertAlmostEqual(probe(path)['duration_ms'], 1000, delta=80)

    def test_rejects(self):
        with self.assertRaises(ValueError):
            set_cover(self.files['mp3'], self.not_image)
        with self.assertRaises(ValueError):
            read_tags(self.root / 'cover.png')
        with self.assertRaises(ValueError):
            write_tags(self.files['m4a'], {'tracknumber': 'three'})


class FakeStream:
    """Feeds a 440 Hz tone to the recorder's callback, like a microphone would."""

    def __init__(self, device, channels, callback):
        self.channels, self.callback = channels, callback
        self.running = False
        self.t = 0

    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while self.running:
            n = np.arange(self.t, self.t + 1024)
            tone = (0.5 * np.sin(2 * np.pi * 440 * n / 44100) * 32767).astype('<i2')
            block = np.repeat(tone, self.channels).tobytes()
            self.callback(block, 1024, None, None)
            self.t += 1024
            time.sleep(1024 / 44100)

    def stop(self):
        self.running = False
        self.thread.join()

    def close(self):
        pass


class RecorderTest(unittest.TestCase):
    def test_records_a_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            rec = Recorder(stream_factory=FakeStream)
            rec.start(Path(tmp) / 'take.wav', channels=1)
            time.sleep(1.0)
            self.assertTrue(rec.recording)
            self.assertGreater(rec.level, .4)
            path = rec.stop()
            self.assertFalse(rec.recording)
            info = probe(path)
            self.assertEqual(info['channels'], 1)
            self.assertAlmostEqual(info['duration_ms'], rec.elapsed_ms, delta=30)
            self.assertGreater(info['duration_ms'], 700)
            self.assertGreater(len(rec.peaks), 10)
            self.assertEqual(rec.stop(), path)          # stopping twice is harmless

    def test_failed_start_leaves_no_recording(self):
        def broken(device, channels, callback):
            raise OSError('no microphone')
        with tempfile.TemporaryDirectory() as tmp:
            rec = Recorder(stream_factory=broken)
            with self.assertRaises(OSError):
                rec.start(Path(tmp) / 'x.wav')
            self.assertFalse(rec.recording)


if __name__ == '__main__':
    unittest.main()
