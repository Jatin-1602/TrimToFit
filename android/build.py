"""Build an independent debug APK using Android SDK 35, a JDK and Python 3.10+."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import urllib.request
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / 'build'
CACHE = Path(os.getenv('TRIMTOFIT_CACHE', HERE/'.cache')).resolve()
SDK = Path(os.getenv('ANDROID_HOME') or os.getenv('ANDROID_SDK_ROOT') or 'none')
TOOLS = SDK / 'build-tools/35.0.0'
ANDROID = SDK / 'platforms/android-35/android.jar'
MINSDK = '26'
MAVEN = 'https://repo.maven.apache.org/maven2/io/github/junkfood02/youtubedl-android'
AARS = {
    'library': '579b5fb480892b1abc2b218c2089699d52759cc8d7ba256bf876453f0365faef',
    'ffmpeg': '0a87ffa6cf912b0fe76c1a99b9107f543ee2f247935fae2c71f0822eb7bc5f49',
}
WHEELS = {
    'yt_dlp-2026.12.12-py3-none-any.whl':'76b13e5485f34841bf10807be1103bb9d8e0551c0aef9aedbfd0e8eb69d9d974',
    'yt_dlp_ejs-0.9.0-py3-none-any.whl':'26645e3c6ef8cf9fe1ecd99fbbc56c4e2571ee00d0e405bf042b8ceeed55659b',
}


def call(*args):
    subprocess.run([str(arg) for arg in args],check=True)


def get(name, expected):
    local = CACHE / name
    if not local.exists():
        if name.endswith('.aar'):
            module = local.stem
            url = f'{MAVEN}/{module}/0.18.1/{module}-0.18.1.aar'
        else:
            pkg, version = name.split('-')[:2]
            with urllib.request.urlopen(f'https://pypi.org/pypi/{pkg}/{version}/json',timeout=60) as info:
                url = next(f['url'] for f in json.load(info)['urls'] if f['filename']==name)
        print('Fetching', name, flush=True)
        part = local.with_suffix('.part')
        with urllib.request.urlopen(url,timeout=180) as source, part.open('wb') as output:
            shutil.copyfileobj(source,output)
        part.replace(local)
    h = hashlib.sha256()
    with local.open('rb') as src:
        for buf in iter(lambda: src.read(1024*1024), b''):
            h.update(buf)
    if h.hexdigest() != expected:
        raise ValueError(f'Checksum mismatch for {local}. Remove it and retry.')
    return local


def package_runtime(abi):
    """Keep executables in the native library dir, data in one private archive."""
    aliases, native = [], {}
    runtime = OUT/'engine.zip'
    with ZipFile(runtime,'w',ZIP_DEFLATED,compresslevel=3) as result:
        for module, digest in AARS.items():
            with ZipFile(get(module+'.aar', digest)) as aar:
                prefix = f'jni/{abi}/'
                for name in aar.namelist():
                    if not name.startswith(prefix) or not name.endswith('.so'):
                        continue
                    filename = Path(name).name
                    if not name.endswith('.zip.so'):
                        native[f'lib/{abi}/{filename}'] = aar.read(name)
                        continue
                    group = 'python' if module=='library' else 'ffmpeg'
                    with ZipFile(io.BytesIO(aar.read(name))) as archive:
                        for item in archive.infolist():
                            if item.is_dir():
                                continue
                            path = group + '/' + item.filename
                            if stat.S_ISLNK(item.external_attr>>16):
                                target = archive.read(item).decode()
                                if target.startswith('/') or '..' in target:
                                    raise ValueError(target)
                                aliases.append(path+'\t'+target)
                            else:
                                result.writestr(path, archive.read(item))
        result.writestr('links.tsv','\n'.join(aliases)+'\n')
        for wheel, digest in WHEELS.items():
            with ZipFile(get(wheel,digest)) as package:
                for item in package.infolist():
                    if not item.is_dir():
                        result.writestr('code/'+item.filename,package.read(item))
        for source in [ROOT/'trimtofit/__init__.py', *sorted((ROOT/'trimtofit/core').glob('*.py')),
                       *sorted((ROOT/'trimtofit/utils').glob('*.py'))]:
            result.write(source,'code/'+source.relative_to(ROOT).as_posix())
        result.write(HERE/'worker.py','code/worker.py')
        result.write(ROOT/'LICENSE','LICENSE')
        result.write(HERE/'THIRD_PARTY.md','THIRD_PARTY.md')
        result.write(HERE/'GPL-3.0.txt','GPL-3.0.txt')
    if len(native) != 4:
        raise ValueError('Expected python, ffmpeg, ffprobe and qjs.')
    return runtime, native


def sdk_tool(name):
    return TOOLS/(name+('.exe' if os.name=='nt' else ''))


def build(abi):
    if not ANDROID.is_file() or not TOOLS.is_dir() or not shutil.which('javac'):
        raise SystemExit('Set ANDROID_HOME to the SDK with platform 35 and build-tools 35.0.0. Add JDK 17+ to PATH.')
    CACHE.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(exist_ok=True)
    classes = OUT/'classes'
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir()
    call('javac','--release','8','-encoding','UTF-8','-cp',ANDROID,'-d',classes,*sorted((HERE/'src').glob('*.java')))
    call('java','-cp',TOOLS/'lib/d8.jar','com.android.tools.r8.D8','--min-api',MINSDK,
         '--lib',ANDROID,'--output',OUT,*sorted(classes.rglob('*.class')))
    call(sdk_tool('aapt2'),'compile','--dir',HERE/'res','-o',OUT/'res.zip')
    base = OUT/'unsigned.apk'
    call(sdk_tool('aapt2'),'link','--manifest',HERE/'AndroidManifest.xml','-I',ANDROID,
         '-o',base,OUT/'res.zip')
    runtime, native = package_runtime(abi)
    with ZipFile(base,'a') as apk:
        apk.write(OUT/'classes.dex','classes.dex',ZIP_DEFLATED)
        apk.write(runtime,'assets/engine.zip')
        for name, data in native.items():
            apk.writestr(name,data,ZIP_DEFLATED)
    aligned = OUT/'aligned.apk'
    call(sdk_tool('zipalign'),'-f','4',base,aligned)
    key = HERE/'.debug.keystore'
    if not key.exists():
        call('keytool','-genkeypair','-keystore',key,'-alias','androiddebugkey',
             '-keyalg','RSA','-keysize','2048','-validity','3650','-storepass','android',
             '-keypass','android','-dname','CN=TrimToFit Local Test,O=Android,C=IN')
    signed = OUT/f'TrimToFit-{abi}.apk'
    signer = ['java','-jar',TOOLS/'lib/apksigner.jar']
    call(*signer,'sign','--ks',key,'--ks-pass','pass:android','--ks-key-alias','androiddebugkey',
         '--out',signed,aligned)
    call(*signer,'verify','--verbose',signed)
    call(sdk_tool('zipalign'),'-c','4',signed)
    print('Built', signed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--abi',default='arm64-v8a',choices=['arm64-v8a','armeabi-v7a','x86_64','x86'])
    build(parser.parse_args().abi)
