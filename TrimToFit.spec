# -*- mode: python ; coding: utf-8 -*-
# One-folder build: dist/TrimToFit/TrimToFit.exe + _internal/. The installers package this folder.
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct,
    VSVersionInfo)

ROOT = Path(SPECPATH)
VERSION = re.search(r'"(.+?)"', (ROOT / 'trimtofit' / '__init__.py').read_text()).group(1)
NUMBERS = tuple(int(n) for n in (VERSION.split('.') + ['0'] * 4)[:4])
ICON = ROOT / 'packaging' / 'trimtofit.ico'

version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=NUMBERS, prodvers=NUMBERS),
    kids=[
        StringFileInfo([StringTable('040904B0', [
            StringStruct('CompanyName', 'TrimToFit'),
            StringStruct('FileDescription', 'TrimToFit audio editor'),
            StringStruct('FileVersion', VERSION),
            StringStruct('InternalName', 'TrimToFit'),
            StringStruct('OriginalFilename', 'TrimToFit.exe'),
            StringStruct('ProductName', 'TrimToFit'),
            StringStruct('ProductVersion', VERSION),
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])]),
    ],
)

datas = [(str(ICON), '.')] if ICON.exists() else []
binaries = []
hiddenimports = ['sounddevice', '_sounddevice', 'truststore', 'certifi', 'mutagen']
for package in ('customtkinter', 'yt_dlp', 'yt_dlp_ejs', '_sounddevice_data'):
    data, binary, hidden = collect_all(package)
    datas += data
    binaries += binary
    hiddenimports += hidden


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Not used by the app: keep the download small.
    excludes=['ffmpeg', 'unittest', 'pydoc', 'test', 'tkinter.test', 'numpy.tests',
              'numpy.f2py', 'PIL.ImageQt', 'IPython', 'matplotlib', 'scipy', 'pytest'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='TrimToFit',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON) if ICON.exists() else None,
    version=version_info,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='TrimToFit',
)
