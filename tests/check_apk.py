"""Check the exact Python files inside the APK using desktop tools. No Android emulation."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from trimtofit.utils.system_utils import tool
from trimtofit.core.audio_processor import probe


def validate(path):
    env = os.environ.copy()
    env.pop('PYTHONPATH',None)
    env.update(TRIMTOFIT_FFMPEG=tool('ffmpeg'), TRIMTOFIT_FFPROBE=tool('ffprobe'))
    with ZipFile(path) as app, tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        assert app.testzip() is None
        assert {'classes.dex','AndroidManifest.xml','assets/engine.zip'} <= set(app.namelist())
        for name in ('libpython.so','libffmpeg.so','libffprobe.so','libqjs.so'):
            assert any(n.endswith('/'+name) for n in app.namelist())
        with ZipFile(io.BytesIO(app.read('assets/engine.zip'))) as engine:
            assert engine.testzip() is None
            for name in engine.namelist():
                if name.startswith('code/'):
                    engine.extract(name,root)
            for p in (ROOT/'trimtofit/core').glob('*.py'):
                assert p.read_bytes()==(root/'code/trimtofit/core'/p.name).read_bytes()
            assert (ROOT/'android/worker.py').read_bytes()==(root/'code/worker.py').read_bytes()
        source=root/'input-0.media'
        subprocess.run([tool('ffmpeg'),'-v','error','-f','lavfi','-i','color=d=3:s=160x120',
                        '-f','lavfi','-i','sine=frequency=350:duration=3','-c:v','mpeg4','-c:a','aac',
                        '-f','mp4',str(source)],check=True)
        for mode,seconds in [('check',2),('trim',1.5),('speed',2),('convert',3),('merge',6)]:
            work = root/mode
            work.mkdir()
            job = dict(mode=mode, work=str(work), format='m4a', title='voice.mp4',
                       inputs=[str(source),str(source)], speed=1.5,keep=True, ranges='0 - 0.5\n1 - 2')
            proc = subprocess.run([sys.executable,'-S','-B',str(root/'code/worker.py')],
                cwd=work,input=json.dumps(job),text=True,env=env,capture_output=True)
            assert proc.returncode == 0, proc.stdout + proc.stderr
            result = json.loads(proc.stdout.splitlines()[-1])
            ms = probe(result['output'])['duration_ms']
            assert abs(ms-1000*seconds) < 180, (mode,ms)
            print(f'{mode} OK ({ms} ms)')


if __name__ == '__main__':
    validate(sys.argv[1] if len(sys.argv)>1 else ROOT/'android/build/TrimToFit-arm64-v8a.apk')
