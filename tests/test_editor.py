"""Waveform data, playback, time codes, and the engine's save options (bitrate, replace, cancel)."""
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest

import numpy as np

from trimtofit.core.audio_processor import AudioProcessor, Cancelled, probe
from trimtofit.core.waveform import column_peaks, load_peaks
from trimtofit.utils.system_utils import tool
from trimtofit.utils.timecode import format_length, format_time, parse_time


def fixture(path, *args):
    subprocess.run([tool('ffmpeg'), '-v', 'error', '-nostdin', *args, str(path)], check=True)


class TimecodeTest(unittest.TestCase):
    def test_parse(self):
        cases = {'10': 10000, '10.5': 10500, '0:10.5': 10500, '1:02.250': 62250,
                 '1:02:03.25': 3723250, ' 2:00 ': 120000, '0.001': 1}
        for text, ms in cases.items():
            self.assertEqual(parse_time(text), ms, text)
        for bad in ('', 'abc', '1:60', '1:2:3:4', '-5', '1.2345', '1:75.0'):
            with self.assertRaises(ValueError, msg=bad):
                parse_time(bad)

    def test_format_round_trip(self):
        for ms in (0, 1, 999, 10500, 62250, 3599999, 3723250):
            self.assertEqual(parse_time(format_time(ms)), ms)
        self.assertEqual(format_time(62250), '1:02.250')
        self.assertEqual(format_time(62250, hours=True), '0:01:02.250')
        self.assertEqual(format_time(3723250), '1:02:03.250')
        self.assertEqual(format_length(7500), '7.5 s')
        self.assertEqual(format_length(123000), '2:03.0')


class WaveformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        # 1 s loud tone, 1 s silence, 1 s quiet tone
        cls.wav = cls.root / 'shape.wav'
        fixture(cls.wav, '-f', 'lavfi', '-i',
                'aevalsrc=if(lt(t\\,1)\\,0.9*sin(2*PI*440*t)\\,if(lt(t\\,2)\\,0\\,0.2*sin(2*PI*440*t))):s=44100:d=3')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_peaks_follow_the_audio(self):
        peaks = load_peaks(self.wav)
        self.assertAlmostEqual(peaks.size, 3000, delta=2)
        self.assertAlmostEqual(float(peaks.max()), 1.0, places=3)
        loud, silent, quiet = peaks[100:900].mean(), peaks[1100:1900].mean(), peaks[2100:2900].mean()
        self.assertGreater(loud, .8)
        self.assertLess(silent, .01)
        self.assertAlmostEqual(quiet / loud, .2 / .9, delta=.05)

    def test_columns(self):
        peaks = load_peaks(self.wav)
        cols = column_peaks(peaks, 0, peaks.size, 300)
        self.assertEqual(cols.size, 300)
        self.assertLess(cols[150], .01)       # silence in the middle
        self.assertGreater(cols[50], .8)
        zoomed = column_peaks(peaks, 1000, 1010, 500)   # more pixels than milliseconds
        self.assertEqual(zoomed.size, 500)
        self.assertTrue(np.all(np.isfinite(zoomed)))

    def test_cancel_and_errors(self):
        stop = threading.Event()
        stop.set()
        with self.assertRaises(Cancelled):
            load_peaks(self.wav, stop)
        bad = self.root / 'bad.mp3'
        bad.write_bytes(b'not audio')
        with self.assertRaises((RuntimeError, ValueError)):
            load_peaks(bad)


class SaveOptionsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.src = cls.root / 'noise.wav'
        fixture(cls.src, '-f', 'lavfi', '-i', 'anoisesrc=duration=4:amplitude=0.3', '-ac', '2')
        cls.engine = AudioProcessor()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_chosen_bitrate(self):
        for kbps in (128, 256):
            out = self.engine.convert_format(self.src, self.root / f'q{kbps}.mp3', 'mp3',
                                             bitrate=kbps * 1000)
            self.assertAlmostEqual(probe(out)['bitrate'] / 1000, kbps, delta=8)

    def test_overwrite_only_when_asked(self):
        dest = self.root / 'same.mp3'
        dest.write_bytes(b'old')
        first = self.engine.process_audio(self.src, dest, [(0, 1000)])
        self.assertEqual(Path(first).name, 'same_1.mp3')
        self.assertEqual(dest.read_bytes(), b'old')
        second = self.engine.process_audio(self.src, dest, [(0, 1000)], overwrite=True)
        self.assertEqual(Path(second), dest)
        self.assertAlmostEqual(probe(dest)['duration_ms'], 3000, delta=80)

    def test_cancel_before_and_during(self):
        stop = threading.Event()
        stop.set()
        with self.assertRaises(Cancelled):
            self.engine.change_speed(self.src, self.root / 'never.mp3', 1.5, cancel=stop)
        # A long job stopped part way leaves no output and no temporary folder behind
        long_src = self.root / 'long.wav'
        fixture(long_src, '-f', 'lavfi', '-i', 'anoisesrc=duration=1800:sample_rate=22050', '-ac', '1')
        folder = self.root / 'cancelled'
        stop = threading.Event()
        threading.Timer(.5, stop.set).start()
        started = time.monotonic()
        with self.assertRaises(Cancelled):
            self.engine.change_speed(long_src, folder / 'slow.flac', .75, cancel=stop)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(list(folder.iterdir()), [])


class PlayerTest(unittest.TestCase):
    """Plays silence, so nothing is heard. Skipped without an audio output device."""

    def test_play_range_and_stop(self):
        import sounddevice as sd
        try:
            sd.query_devices(kind='output')
        except Exception as exc:
            self.skipTest(f'no audio output: {exc}')
        from trimtofit.core.player import Player
        with tempfile.TemporaryDirectory() as tmp:
            quiet = Path(tmp) / 'quiet.wav'
            fixture(quiet, '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', '5')
            finished = []
            player = Player(on_finish=finished.append)
            player.load(quiet)
            player.play(1000, 1600)
            self.assertTrue(player.playing)
            deadline = time.monotonic() + 5
            while player.playing and time.monotonic() < deadline:
                time.sleep(.05)
            self.assertFalse(player.playing)
            self.assertEqual(finished, [None])
            self.assertEqual(player.position(), 1600)
            player.play(2000)
            time.sleep(.6)
            player.stop()
            self.assertFalse(player.playing)
            self.assertGreaterEqual(player.position(), 2000)
            self.assertLess(player.position(), 3500)
            self.assertEqual(finished, [None])   # stop() does not report an end


if __name__ == '__main__':
    unittest.main()
