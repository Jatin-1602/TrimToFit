"""Build the TrimToFit Android APK with command-line tools only (no Android Studio).

Needs a JDK 17+ (javac, keytool on PATH), Android SDK platform 35 + build-tools 35.0.0
(ANDROID_HOME) and Python 3.10+.

    python android/build.py [--abi arm64-v8a] [--install] [--run]

--install installs the APK on a phone connected with USB debugging (adb), --run opens it.

Signing key: TRIMTOFIT_KEYSTORE (default D:/Android/keys/trimtofit-release.jks) with its password
in the file next to it. It is created on the first build. Back both files up: updates to an
installed app must be signed with the same key.

The full guide for first-time Android developers is ANDROID_GUIDE.md in the project root.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import secrets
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
sys.path.insert(0, str(ROOT))
from trimtofit import __version__  # noqa: E402
from trimtofit.utils.deps import ssl_context  # noqa: E402  (Windows trust store for downloads)
VERSION_CODE = 3            # raise by one for every release installed over an older one
KEYSTORE = Path(os.getenv('TRIMTOFIT_KEYSTORE', 'D:/Android/keys/trimtofit-release.jks'))
PACKAGE = 'app.trimtofit'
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
            with urllib.request.urlopen(f'https://pypi.org/pypi/{pkg}/{version}/json',timeout=60,
                                        context=ssl_context()) as info:
                url = next(f['url'] for f in json.load(info)['urls'] if f['filename']==name)
        print('Fetching', name, flush=True)
        part = local.with_suffix('.part')
        with urllib.request.urlopen(url,timeout=180,context=ssl_context()) as source, \
                part.open('wb') as output:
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


def resources():
    """Resource folder for aapt2: the source res/ plus the app icon rendered as PNGs."""
    sys.path.insert(0, str(ROOT / 'packaging'))
    from make_icon import draw
    res = OUT / 'res'
    if res.exists():
        shutil.rmtree(res)
    shutil.copytree(HERE / 'res', res)
    image = draw()
    for folder, size in (('mipmap-mdpi', 48), ('mipmap-hdpi', 72), ('mipmap-xhdpi', 96),
                         ('mipmap-xxhdpi', 144), ('mipmap-xxxhdpi', 192)):
        (res / folder).mkdir()
    (res / 'drawable-nodpi').mkdir(exist_ok=True)
    image.resize((192, 192)).save(res / 'drawable-nodpi' / 'icon.png')
    return res


def help_json():
    """Phone help text, from the same file as the desktop help."""
    from trimtofit.gui import help_text as H
    data = dict(H.ANDROID, version=__version__, effects=[list(e) for e in H.EFFECTS])
    return json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8')


def manifest():
    text = (HERE / 'AndroidManifest.xml').read_text(encoding='utf-8')
    text = text.replace('@VERSION_CODE@', str(VERSION_CODE)).replace('@VERSION_NAME@', __version__)
    out = OUT / 'AndroidManifest.xml'
    out.write_text(text, encoding='utf-8')
    return out


def keystore():
    """The release key and its password, created once outside the source tree."""
    secret = KEYSTORE.with_suffix('.password.txt')
    if not KEYSTORE.exists():
        KEYSTORE.parent.mkdir(parents=True, exist_ok=True)
        password = secrets.token_urlsafe(24)
        secret.write_text(password, encoding='utf-8')
        call('keytool', '-genkeypair', '-keystore', KEYSTORE, '-alias', 'trimtofit', '-keyalg', 'RSA',
             '-keysize', '3072', '-validity', '10000', '-storetype', 'PKCS12',
             '-storepass', password, '-keypass', password, '-dname', 'CN=TrimToFit, O=TrimToFit, C=IN')
        print(f'Created signing key {KEYSTORE}. BACK IT UP together with {secret.name}.')
    return KEYSTORE, secret.read_text(encoding='utf-8').strip()


def adb():
    return SDK / 'platform-tools' / ('adb.exe' if os.name == 'nt' else 'adb')


def build(abi):
    if not ANDROID.is_file() or not TOOLS.is_dir() or not shutil.which('javac'):
        raise SystemExit('Set ANDROID_HOME to the SDK with platform 35 and build-tools 35.0.0. Add JDK 17+ to PATH.')
    CACHE.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(exist_ok=True)
    classes = OUT/'classes'
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir()
    call('javac','--release','11','-encoding','UTF-8','-Xlint:-options','-cp',ANDROID,'-d',classes,
         *sorted((HERE/'src').glob('*.java')))
    call('java','-cp',TOOLS/'lib/d8.jar','com.android.tools.r8.D8','--min-api',MINSDK,
         '--lib',ANDROID,'--output',OUT,*sorted(classes.rglob('*.class')))
    call(sdk_tool('aapt2'),'compile','--dir',resources(),'-o',OUT/'res.zip')
    base = OUT/'unsigned.apk'
    call(sdk_tool('aapt2'),'link','--manifest',manifest(),'-I',ANDROID,
         '--min-sdk-version',MINSDK,'--target-sdk-version','35','-o',base,OUT/'res.zip')
    runtime, native = package_runtime(abi)
    with ZipFile(base,'a') as apk:
        apk.write(OUT/'classes.dex','classes.dex',ZIP_DEFLATED)
        apk.write(runtime,'assets/engine.zip')
        apk.writestr('assets/help.json',help_json(),ZIP_DEFLATED)
        for name, data in native.items():
            apk.writestr(name,data,ZIP_DEFLATED)
    aligned = OUT/'aligned.apk'
    call(sdk_tool('zipalign'),'-f','4',base,aligned)
    key, password = keystore()
    signed = OUT/f'TrimToFit-{__version__}-{abi}.apk'
    signer = ['java','-jar',TOOLS/'lib/apksigner.jar']
    subprocess.run([str(a) for a in (*signer,'sign','--ks',key,'--ks-pass','env:TRIMTOFIT_KS_PASS',
                    '--ks-key-alias','trimtofit','--out',signed,aligned)],
                   check=True, env=dict(os.environ, TRIMTOFIT_KS_PASS=password))
    call(*signer,'verify','--verbose',signed)
    call(sdk_tool('zipalign'),'-c','4',signed)
    print('Built', signed)
    return signed


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--abi',default='arm64-v8a',choices=['arm64-v8a','armeabi-v7a','x86_64','x86'])
    parser.add_argument('--install',action='store_true',help='install on the USB-connected phone')
    parser.add_argument('--run',action='store_true',help='open the app after installing')
    args = parser.parse_args()
    apk = build(args.abi)
    if args.install or args.run:
        call(adb(),'install','-r',apk)
    if args.run:
        call(adb(),'shell','am','start','-n',f'{PACKAGE}/.MainActivity')
