import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from android.worker import selections
from trimtofit.core.audio_processor import probe

ROOT = Path(__file__).resolve().parents[1]


class WorkerTest(unittest.TestCase):
    def test_times(self):
        self.assertEqual(selections('0:05 - 1:00.500\n1:02:03 – 1:03:03'),
                         [(5000,60500),(3723000,3783000)])
        for invalid in ('0:65-1:20', 'bad', '', '-2 -3'):
            with self.assertRaises(ValueError):
                selections(invalid)

    def test_offline_check_protocol(self):
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run([sys.executable, str(ROOT/'android/worker.py')],
                input=json.dumps(dict(mode='check', work=work)), capture_output=True, text=True,
                env=dict(os.environ, PYTHONPATH=str(ROOT)+os.pathsep+os.getenv('PYTHONPATH','')))
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            payload = json.loads(result.stdout.splitlines()[-1])
            self.assertEqual(probe(payload['output'])['codec_name'],'mp3')
