"""Effects, silence detection, part export and merge gaps/crossfades, measured on real audio."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import numpy as np

from trimtofit.core.audio_processor import AudioProcessor, execute, probe
from trimtofit.core.effects import Effects
from trimtofit.utils.system_utils import tool


def fixture(path, *args):
    subprocess.run([tool('ffmpeg'), '-v', 'error', '-nostdin', '-y', *args, str(path)], check=True)


def samples(path, channels=2, rate=44100):
    raw = subprocess.run([tool('ffmpeg'), '-v', 'error', '-i', str(path), '-f', 's16le', '-ac',
                          str(channels), '-ar', str(rate), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, '<i2').astype(np.float32).reshape(-1, channels) / 32768


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) if x.size else 0.


def peak_hz(mono, rate=44100):
    spectrum = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
    return float(np.fft.rfftfreq(len(mono), 1 / rate)[np.argmax(spectrum)])


def loudness(path):
    _, err = execute([tool('ffmpeg'), '-hide_banner', '-nostdin', '-v', 'info', '-i', str(path),
                      '-af', 'ebur128', '-f', 'null', '-'], want_stderr=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', err)[-1])


class EffectsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.tone = cls.root / 'tone.wav'          # 440 Hz, 4 s, stereo
        fixture(cls.tone, '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4:sample_rate=44100',
                '-ac', '2')
        cls.left = cls.root / 'left.wav'          # tone only in the left channel
        fixture(cls.left, '-f', 'lavfi', '-i',
                'aevalsrc=0.5*sin(2*PI*440*t)|0:s=44100:d=2')
        cls.halves = cls.root / 'halves.wav'      # tone for 1 s, then silence for 1 s
        fixture(cls.halves, '-f', 'lavfi', '-i',
                'aevalsrc=if(lt(t\\,1)\\,0.5*sin(2*PI*440*t)\\,0):s=44100:d=2', '-ac', '2')
        cls.noisy = cls.root / 'noisy.wav'       # tone every other second, steady hiss throughout
        fixture(cls.noisy, '-f', 'lavfi', '-i',
                'aevalsrc=if(lt(mod(t\\,2)\\,1)\\,0.3*sin(2*PI*300*t)\\,0)+0.01*(random(0)*2-1)'
                ':s=44100:d=4', '-ac', '2')
        cls.engine = AudioProcessor()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_fx(self, name, src=None, ranges=(), keep=False, ext='wav', **fx):
        out = self.engine.process_audio(src or self.tone, self.root / f'{name}.{ext}', list(ranges),
                                        keep, effects=Effects(**fx), overwrite=True)
        return Path(out)

    def test_inactive_effects_change_nothing(self):
        self.assertFalse(Effects().active())
        self.assertEqual(Effects().summary(), [])
        out = self.run_fx('plain')
        self.assertAlmostEqual(probe(out)['duration_ms'], 4000, delta=5)

    def test_whole_file_with_no_ranges(self):
        out = self.run_fx('louder', gain_db=6)
        self.assertAlmostEqual(rms(samples(out)) / rms(samples(self.tone)), 2., delta=.05)

    def test_tempo_and_pitch(self):
        out = self.run_fx('fast', tempo=2)
        self.assertAlmostEqual(probe(out)['duration_ms'], 2000, delta=60)
        self.assertAlmostEqual(peak_hz(samples(out)[:, 0]), 440, delta=8)
        up = self.run_fx('octave', pitch=12)
        self.assertAlmostEqual(probe(up)['duration_ms'], 4000, delta=80)
        self.assertAlmostEqual(peak_hz(samples(up)[4410:-4410, 0]), 880, delta=12)

    def test_fades(self):
        level = rms(samples(self.tone)[:, 0])
        out = self.run_fx('faded', fade_in=1000, fade_out=1000)
        x = samples(out)[:, 0]
        self.assertLess(rms(x[:2205]), level * .1)           # first 50 ms nearly silent
        self.assertLess(rms(x[-2205:]), level * .1)          # last 50 ms nearly silent
        self.assertAlmostEqual(rms(x[66150:110250]), level, delta=level * .02)   # middle untouched

    def test_fade_after_cuts_uses_result_length(self):
        out = self.run_fx('cutfade', ranges=[(1000, 3000)], fade_out=500, smooth_cuts=True)
        self.assertAlmostEqual(probe(out)['duration_ms'], 2000, delta=10)
        level = rms(samples(self.tone)[:, 0])
        x = samples(out)[:, 0]
        self.assertLess(rms(x[-1000:]), level * .1)
        self.assertAlmostEqual(rms(x[22050:44100]), level, delta=level * .02)

    def test_normalize(self):
        quiet = self.root / 'quiet.wav'
        fixture(quiet, '-i', str(self.tone), '-af', 'volume=-20dB')
        out = self.run_fx('norm', src=quiet, normalize=-16.)
        self.assertAlmostEqual(loudness(out), -16, delta=1.5)
        self.assertEqual(int(probe(out)['sample_rate']), 44100)   # not loudnorm's 192 kHz

    def test_noise_reduction_lowers_noise(self):
        before = samples(self.noisy)[:, 0]
        gap, tone = slice(int(1.2 * 44100), int(1.8 * 44100)), slice(int(.2 * 44100), int(.8 * 44100))
        previous = rms(before[gap])
        for strength in (1, 2, 3):
            x = samples(self.run_fx(f'denoised{strength}', src=self.noisy, noise=strength))[:, 0]
            self.assertLess(rms(x[gap]), previous)                      # stronger = quieter hiss
            self.assertAlmostEqual(rms(x[tone]), rms(before[tone]), delta=rms(before[tone]) * .05)
            previous = rms(x[gap])
        self.assertLess(previous, rms(before[gap]) * .1)               # strong: at least 20 dB

    def test_reverse(self):
        out = self.run_fx('reversed', src=self.halves, reverse=True)
        x = samples(out)[:, 0]
        self.assertLess(rms(x[:30000]), .01)      # the silent half now comes first
        self.assertGreater(rms(x[-30000:]), .2)

    def test_channels_and_rate(self):
        swapped = samples(self.run_fx('swapped', src=self.left, channels='swap'))
        self.assertLess(rms(swapped[:, 0]), .01)
        self.assertGreater(rms(swapped[:, 1]), .2)
        mono = self.run_fx('mono', channels='mono', sample_rate=22050)
        self.assertEqual(probe(mono)['channels'], 1)
        self.assertEqual(int(probe(mono)['sample_rate']), 22050)

    def test_eq_and_echo_render(self):
        for preset in ('bass', 'treble', 'voice', 'lowcut'):
            with self.subTest(preset=preset):
                out = self.run_fx('eq_' + preset, ext='mp3', eq=preset, echo=True)
                # the echo adds a short tail
                self.assertTrue(4000 <= probe(out)['duration_ms'] <= 4300, probe(out)['duration_ms'])

    def test_everything_at_once(self):
        fx = dict(gain_db=-3, normalize=-14., noise=1, pitch=-2, tempo=1.25, eq='voice', echo=True,
                  fade_in=300, fade_out=300, smooth_cuts=True, channels='mono', sample_rate=48000)
        out = self.run_fx('all', ranges=[(500, 1000), (2000, 2500)], ext='m4a', **fx)
        self.assertTrue(2400 <= probe(out)['duration_ms'] <= 2700)   # + echo tail
        self.assertEqual(len(Effects(**fx).summary()), 12)

    def test_invalid_values(self):
        for bad in (dict(gain_db=40), dict(pitch=13), dict(tempo=3), dict(eq='loud'),
                    dict(noise=5), dict(channels='quad'), dict(fade_in=-1)):
            with self.assertRaises(ValueError, msg=bad):
                Effects(**bad).validate()


class ToolsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        # 1 s tone, 1 s silence, 1 s tone, 0.2 s silence (too short), 0.8 s tone
        cls.speech = cls.root / 'speech.wav'
        fixture(cls.speech, '-f', 'lavfi', '-i',
                'aevalsrc=if(lt(t\\,1)+between(t\\,2\\,3)+gt(t\\,3.2)\\,0.5*sin(2*PI*300*t)\\,0)'
                ':s=44100:d=4')
        cls.tone = cls.root / 'tone.wav'
        fixture(cls.tone, '-f', 'lavfi', '-i', 'sine=frequency=440:duration=2:sample_rate=44100')
        cls.engine = AudioProcessor()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_find_silence(self):
        found = self.engine.find_silence(self.speech, -40, 500, 100)
        self.assertEqual(len(found), 1, found)
        start, end = found[0]
        self.assertAlmostEqual(start, 1100, delta=30)
        self.assertAlmostEqual(end, 1900, delta=30)
        self.assertEqual(len(self.engine.find_silence(self.speech, -40, 150, 0)), 2)
        self.assertEqual(self.engine.find_silence(self.tone, -40, 500), [])

    def test_remove_found_silence(self):
        silence = self.engine.find_silence(self.speech, -40, 500, 0)
        out = self.engine.process_audio(self.speech, self.root / 'tight.wav', silence)
        self.assertAlmostEqual(probe(out)['duration_ms'], 3000, delta=60)

    def test_export_parts(self):
        folder = self.root / 'parts'
        paths = self.engine.export_parts(self.speech, [(2000, 3000), (0, 1000), (3200, 4000)],
                                         folder, 'speech', 'mp3')
        self.assertEqual([Path(p).name for p in paths],
                         ['speech_part01.mp3', 'speech_part02.mp3', 'speech_part03.mp3'])
        lengths = [probe(p)['duration_ms'] for p in paths]
        for got, want in zip(lengths, (1000, 1000, 800)):
            self.assertAlmostEqual(got, want, delta=60)
        with self.assertRaises(ValueError):
            self.engine.export_parts(self.speech, [], folder, 'x', 'mp3')

    def test_merge_gap_and_crossfade(self):
        gap = self.engine.merge_audio_files([self.tone, self.tone, self.tone],
                                            self.root / 'gap.wav', gap_ms=500)
        self.assertAlmostEqual(probe(gap)['duration_ms'], 7000, delta=30)
        x = samples(gap, 1)[:, 0]
        self.assertLess(rms(x[int(2.1 * 44100):int(2.4 * 44100)]), .01)   # the gap is silent
        fade = self.engine.merge_audio_files([self.tone, self.tone, self.tone],
                                             self.root / 'xfade.wav', crossfade_ms=500)
        self.assertAlmostEqual(probe(fade)['duration_ms'], 5000, delta=30)
        with self.assertRaises(ValueError):
            self.engine.merge_audio_files([self.tone, self.tone], self.root / 'bad.wav',
                                          crossfade_ms=2500)
        with self.assertRaises(ValueError):
            self.engine.merge_audio_files([self.tone, self.tone], self.root / 'bad.wav',
                                          gap_ms=100, crossfade_ms=100)


if __name__ == '__main__':
    unittest.main()
