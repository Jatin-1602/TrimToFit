"""The Android worker: JSON protocol and every job mode, run here with desktop Python."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from android.worker import selections
from trimtofit.core.audio_processor import probe
from trimtofit.utils.system_utils import tool

ROOT = Path(__file__).resolve().parents[1]


def run_worker(job):
    """Run worker.py like the Android app does. Returns (exit code, list of JSON events)."""
    result = subprocess.run([sys.executable, str(ROOT / 'android/worker.py')],
                            input=json.dumps(job), capture_output=True, text=True,
                            env=dict(os.environ, PYTHONPATH=str(ROOT) + os.pathsep + os.getenv('PYTHONPATH', '')))
    events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    return result.returncode, events, result.stderr


class WorkerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.speech = cls.root / 'speech.wav'     # tone 0-1 s, silence 1-2 s, tone 2-3 s
        subprocess.run([tool('ffmpeg'), '-v', 'error', '-y', '-f', 'lavfi', '-i',
                        'aevalsrc=if(lt(t\\,1)+gt(t\\,2)\\,0.5*sin(2*PI*300*t)\\,0):s=44100:d=3',
                        str(cls.speech)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def job(self, **fields):
        work = Path(tempfile.mkdtemp(dir=self.root))
        code, events, err = run_worker(dict(work=str(work), **fields))
        self.assertEqual(code, 0, f'{events} {err}')
        done = events[-1]
        self.assertTrue(done.get('done'), events)
        return done, events

    def test_times(self):
        self.assertEqual(selections('0:05 - 1:00.500\n1:02:03 – 1:03:03'),
                         [(5000, 60500), (3723000, 3783000)])
        for invalid in ('0:65-1:20', 'bad', '', '-2 -3'):
            with self.assertRaises(ValueError):
                selections(invalid)

    def test_offline_check(self):
        done, events = self.job(mode='check')
        self.assertEqual(probe(done['output'])['codec_name'], 'mp3')
        self.assertTrue(any('status' in e for e in events))

    def test_peaks(self):
        done, _ = self.job(mode='peaks', inputs=[str(self.speech)])
        data = Path(done['output']).read_bytes()
        self.assertAlmostEqual(len(data), 300, delta=2)          # one byte per 10 ms
        self.assertAlmostEqual(done['duration'], 3000, delta=10)
        self.assertGreater(min(data[10:90]), 200)                # loud first second
        self.assertLess(max(data[110:190]), 3)                   # silence
        self.assertEqual(max(data), 255)

    def test_trim_with_effects_and_quality(self):
        done, events = self.job(mode='trim', inputs=[str(self.speech)], title='Speech.wav',
                                format='mp3', bitrate=128000, keep=False,
                                ranges=[[1000, 2000]],
                                effects={'gain_db': -3, 'fade_out': 200, 'smooth_cuts': True})
        info = probe(done['output'])
        self.assertTrue(done['output'].endswith('Speech_edited.mp3'))
        self.assertAlmostEqual(info['duration_ms'], 2000, delta=80)
        self.assertAlmostEqual(info['bitrate'] / 1000, 128, delta=8)
        self.assertTrue(any('progress' in e for e in events))

    def test_text_ranges_still_work(self):
        done, _ = self.job(mode='trim', inputs=[str(self.speech)], title='a.wav', format='wav',
                           ranges='0:00.5 - 0:01.5', keep=True)
        self.assertAlmostEqual(done['duration'], 1000, delta=20)

    def test_silence_and_parts(self):
        done, _ = self.job(mode='silence', inputs=[str(self.speech)], threshold=-40, min_ms=500,
                           pad_ms=50)
        self.assertEqual(len(done['ranges']), 1)
        self.assertAlmostEqual(done['ranges'][0][0], 1050, delta=40)
        done, _ = self.job(mode='parts', inputs=[str(self.speech)], title='Speech.wav',
                           format='wav', ranges=[[0, 1000], [2000, 3000]])
        names = [Path(p).name for p in done['outputs']]
        self.assertEqual(names, ['Speech_part01.wav', 'Speech_part02.wav'])

    def test_merge_crossfade(self):
        done, _ = self.job(mode='merge', inputs=[str(self.speech), str(self.speech)],
                           title='merged', format='mp3', crossfade_ms=500)
        self.assertAlmostEqual(done['duration'], 5500, delta=100)

    def test_errors_are_reported(self):
        work = tempfile.mkdtemp(dir=self.root)
        code, events, _ = run_worker(dict(work=work, mode='trim', inputs=[str(self.speech)],
                                          title='x', format='mp3', ranges=[[0, 3000]], keep=False))
        self.assertEqual(code, 1)
        self.assertIn('no audio', events[-1]['error'].lower())


if __name__ == '__main__':
    unittest.main()
