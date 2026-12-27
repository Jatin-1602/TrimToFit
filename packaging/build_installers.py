"""Build both TrimToFit installers in one step.

    .venv\\Scripts\\python packaging\\build_installers.py [--skip-app] [--only full|web]

1. draws the icon            packaging/trimtofit.ico
2. builds the app folder     dist/TrimToFit/   (PyInstaller, one-folder)
3. fetches pinned tools      packaging/.cache/  (SHA-256 checked, from trimtofit/utils/deps.py)
4. runs Inno Setup twice     dist/installers/TrimToFit-<ver>-Setup-Full.exe and -Web.exe

Needs Inno Setup 6 (winget install JRSoftware.InnoSetup). Recipients need nothing.
"""
import argparse
import fnmatch
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from trimtofit import __version__  # noqa: E402
from trimtofit.utils import deps  # noqa: E402

PACKAGING = ROOT / "packaging"
CACHE = PACKAGING / ".cache"
TOOLS_DIR = CACHE / "tools"
OUT = ROOT / "dist" / "installers"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def find_iscc():
    candidates = [os.environ.get("INNO_ISCC"),
                  Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Inno Setup 6/ISCC.exe",
                  Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6/ISCC.exe",
                  Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6/ISCC.exe",
                  shutil.which("ISCC")]
    for c in candidates:
        if c and Path(c).is_file():
            return str(c)
    sys.exit("Inno Setup 6 not found. Install it: winget install JRSoftware.InnoSetup")


def fetch_tools():
    """Download each pinned archive once, then extract the exe files the Full installer ships."""
    CACHE.mkdir(parents=True, exist_ok=True)
    inner_dirs = {}
    for name, spec in deps.TOOLS.items():
        archive = CACHE / f"{name}-{spec['version']}.zip"
        if not (archive.exists() and sha256(archive) == spec["sha256"]):
            print(f"Downloading {spec['label']} {spec['version']}...")
            deps.download(spec["url"], archive, spec["sha256"], size=spec["size"])
        deps.extract(archive, spec["files"], TOOLS_DIR)
        with zipfile.ZipFile(archive) as zf:
            first = next(n for n in zf.namelist()
                         if fnmatch.fnmatch(n, next(iter(spec["files"].values()))))
        inner_dirs[name] = first.split("/")[0] if "/" in first else ""
        print(f"  {spec['label']} {spec['version']} ok")
    return inner_dirs


def build_app():
    subprocess.run([sys.executable, str(PACKAGING / "make_icon.py")], check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm",
                    str(ROOT / "TrimToFit.spec")], cwd=ROOT, check=True)
    result = subprocess.run([str(ROOT / "dist/TrimToFit/TrimToFit.exe"), "--self-test"],
                            capture_output=True, text=True)
    if result.returncode:
        sys.exit("The built app failed its self-test:\n" + result.stdout + result.stderr)
    print("App build ok")


def defines(inner_dirs):
    ff, dn = deps.TOOLS["ffmpeg"], deps.TOOLS["deno"]
    return [f"/DAppVersion={__version__}",
            f"/DFfmpegVersion={ff['version']}", f"/DFfmpegUrl={ff['url']}",
            f"/DFfmpegSha={ff['sha256']}", f"/DFfmpegMB={round(ff['size'] / 1048576)}",
            f"/DFfmpegDir={inner_dirs['ffmpeg']}",
            f"/DDenoVersion={dn['version']}", f"/DDenoUrl={dn['url']}",
            f"/DDenoSha={dn['sha256']}", f"/DDenoMB={round(dn['size'] / 1048576)}",
            f"/DToolsDir={TOOLS_DIR}"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-app", action="store_true", help="reuse dist/TrimToFit")
    parser.add_argument("--only", choices=["full", "web"])
    args = parser.parse_args()

    if not args.skip_app:
        build_app()
    inner = fetch_tools()
    iscc = find_iscc()
    OUT.mkdir(parents=True, exist_ok=True)
    kinds = [args.only] if args.only else ["full", "web"]
    for kind in kinds:
        flags = defines(inner) + (["/DFULL"] if kind == "full" else [])
        print(f"Building {kind} installer...")
        subprocess.run([iscc, "/Qp", *flags, str(PACKAGING / "TrimToFit.iss")], check=True)
    print()
    for kind in kinds:
        path = OUT / f"TrimToFit-{__version__}-Setup-{kind.capitalize()}.exe"
        print(f"{path}\n  {path.stat().st_size / 1048576:.1f} MB  sha256 {sha256(path)}")


if __name__ == "__main__":
    main()
