"""Tool checks and the hash-verified installer, using a local HTTP server and a small test zip."""
import functools
import hashlib
import http.server
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

from trimtofit.core.audio_processor import Cancelled
from trimtofit.utils import deps


class DepsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.zip = cls.root / 'tools.zip'
        with zipfile.ZipFile(cls.zip, 'w') as zf:
            zf.writestr('ffmpeg-x/bin/ffmpeg.exe', b'fake ffmpeg' * 50000)
            zf.writestr('ffmpeg-x/bin/ffprobe.exe', b'fake ffprobe')
            zf.writestr('ffmpeg-x/bin/ffplay.exe', b'not wanted')
            zf.writestr('ffmpeg-x/README.txt', b'docs')
        cls.sha = hashlib.sha256(cls.zip.read_bytes()).hexdigest()
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(cls.root))
        handler.log_message = lambda *a: None
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/tools.zip'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def test_pinned_specs(self):
        for name, spec in deps.TOOLS.items():
            self.assertTrue(spec['url'].startswith('https://github.com/'), name)
            self.assertEqual(len(spec['sha256']), 64)
            self.assertIn(spec['version'], spec['url'])
        self.assertTrue(deps.TOOLS['ffmpeg']['required'])
        self.assertFalse(deps.TOOLS['deno']['required'])

    def test_check_statuses(self):
        paths = {'ffmpeg': 'C:/x/ffmpeg.exe', 'ffprobe': 'C:/x/ffprobe.exe', 'deno': None,
                 'node': None}
        with patch.object(deps, 'find_tool', paths.get), patch.object(deps, 'runs', lambda p, n: True):
            self.assertEqual(deps.check(), {'ffmpeg': 'ok', 'deno': 'missing'})
            self.assertEqual(deps.problems(), ['deno'])
            self.assertEqual(deps.problems(include_optional=False), [])
        with patch.object(deps, 'find_tool', paths.get), \
                patch.object(deps, 'runs', lambda p, n: n != 'ffprobe'):
            self.assertEqual(deps.check()['ffmpeg'], 'broken')
        paths['node'] = 'C:/node.exe'
        with patch.object(deps, 'find_tool', paths.get), patch.object(deps, 'runs', lambda p, n: True):
            self.assertEqual(deps.check()['deno'], 'ok')   # Node also works for YouTube
        paths['ffprobe'] = None
        with patch.object(deps, 'find_tool', paths.get), patch.object(deps, 'runs', lambda p, n: True):
            self.assertEqual(deps.problems()[0], 'ffmpeg')   # required first

    def test_install_extracts_only_needed_files(self):
        dest = self.root / 'installed'
        steps = []
        with patch.object(deps, 'runs', lambda p, n: True):
            deps.install('ffmpeg', lambda f, t: steps.append((f, t)), dest=dest, url=self.url,
                         sha256=self.sha)
        self.assertEqual(sorted(p.name for p in dest.iterdir()), ['ffmpeg.exe', 'ffprobe.exe'])
        self.assertEqual((dest / 'ffprobe.exe').read_bytes(), b'fake ffprobe')
        self.assertEqual(steps[-1][0], 1.)
        self.assertTrue(any('Downloading FFmpeg' in t for _, t in steps))

    def test_wrong_checksum_changes_nothing(self):
        dest = self.root / 'bad'
        dest.mkdir()
        (dest / 'ffmpeg.exe').write_bytes(b'old working copy')
        with self.assertRaises(RuntimeError) as ctx:
            deps.install('ffmpeg', dest=dest, url=self.url, sha256='0' * 64)
        self.assertIn('checksum', str(ctx.exception))
        self.assertEqual([p.name for p in dest.iterdir()], ['ffmpeg.exe'])
        self.assertEqual((dest / 'ffmpeg.exe').read_bytes(), b'old working copy')

    def test_cancel(self):
        stop = threading.Event()
        stop.set()
        dest = self.root / 'cancelled'
        with self.assertRaises(Cancelled):
            deps.install('ffmpeg', dest=dest, url=self.url, sha256=self.sha, cancel=stop)
        self.assertFalse(dest.exists() and any(dest.iterdir()))

    def test_broken_after_install_is_reported(self):
        with patch.object(deps, 'runs', lambda p, n: False):
            with self.assertRaises(RuntimeError) as ctx:
                deps.install('ffmpeg', dest=self.root / 'nostart', url=self.url, sha256=self.sha)
        self.assertIn('does not start', str(ctx.exception))

    def test_tools_dir_falls_back_to_user_folder(self):
        blocker = self.root / 'app-file'
        blocker.write_text('a file, so app/bin cannot be created')
        user = self.root / 'user-bin'
        with patch.object(deps, 'app_root', lambda: blocker), \
                patch.object(deps, 'user_tools_dir', lambda: user):
            self.assertEqual(deps.tools_dir(), user)


if __name__ == '__main__':
    unittest.main()
