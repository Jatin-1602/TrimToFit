"""Check and install the external tools TrimToFit needs (FFmpeg, FFprobe, Deno).

The same pinned downloads are used by the app's Repair, the web installer and the
build script, so every install gets identical, hash-verified files.
"""
import fnmatch
import hashlib
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import urllib.request
import zipfile

from trimtofit.core.audio_processor import Cancelled
from trimtofit.utils.system_utils import app_root, find_tool, user_tools_dir

TOOLS = {
    "ffmpeg": {
        "label": "FFmpeg",
        "purpose": "needed for all editing",
        "required": True,
        "version": "9.1",
        "url": "https://github.com/GyanD/codexffmpeg/releases/download/9.1/"
               "ffmpeg-9.1-essentials_build.zip",
        "sha256": "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd",
        "size": 119467219,
        "files": {"ffmpeg.exe": "*/bin/ffmpeg.exe", "ffprobe.exe": "*/bin/ffprobe.exe"},
        "provides": ("ffmpeg", "ffprobe"),
    },
    "deno": {
        "label": "Deno",
        "purpose": "needed for YouTube downloads",
        "required": False,
        "version": "2.9.10",
        "url": "https://github.com/denoland/deno/releases/download/v2.9.10/"
               "deno-x86_64-pc-windows-msvc.zip",
        "sha256": "a450f28de01bcad49005eb4a1963883e871c19a0a1f642292882e5d079f3482d",
        "size": 44231544,
        "files": {"deno.exe": "deno.exe"},
        "provides": ("deno",),
    },
}
VERSION_ARG = {"ffmpeg": "-version", "ffprobe": "-version", "deno": "--version",
               "node": "--version", "qjs": "--help"}
CHUNK = 1 << 16


def runs(path, name):
    """True if the executable starts and reports its version."""
    try:
        result = subprocess.run([path, VERSION_ARG.get(name, "-version")], capture_output=True,
                                timeout=30, stdin=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _status(names):
    found = [(n, find_tool(n)) for n in names]
    if any(path is None for _, path in found):
        return "missing"
    return "ok" if all(runs(path, n) for n, path in found) else "broken"


def check():
    """{component: 'ok' | 'missing' | 'broken'}. YouTube is satisfied by Deno or Node."""
    result = {"ffmpeg": _status(TOOLS["ffmpeg"]["provides"])}
    deno = _status(("deno",))
    if deno != "ok":
        node = find_tool("node")
        if node and runs(node, "node"):
            deno = "ok"
    result["deno"] = deno
    return result


def problems(include_optional=True):
    """Components that need installing, required ones first."""
    status = check()
    names = [n for n in TOOLS if status[n] != "ok" and (include_optional or TOOLS[n]["required"])]
    return sorted(names, key=lambda n: not TOOLS[n]["required"])


def tools_dir():
    """Where to install: the app's own bin folder if writable, else the user folder."""
    for folder in (app_root() / "bin", user_tools_dir()):
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=folder):
                pass
            return folder
        except OSError:
            continue
    raise RuntimeError("No writable folder for the media tools.")


def ssl_context():
    """Verify HTTPS like Windows does (fetches missing intermediate certificates, honours
    company proxies' certificates). Falls back to Mozilla's list, then Python's default."""
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        pass
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def download(url, target, sha256, progress=None, cancel=None, size=None):
    """Download url to target, verifying SHA-256. Removes the partial file on any failure."""
    target = Path(target)
    part = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    done = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "TrimToFit-installer"})
        context = ssl_context() if url.startswith("https:") else None
        with urllib.request.urlopen(request, timeout=60, context=context) as response, \
                open(part, "wb") as out:
            total = int(response.headers.get("Content-Length") or size or 0)
            while True:
                if cancel is not None and cancel.is_set():
                    raise Cancelled()
                block = response.read(CHUNK)
                if not block:
                    break
                out.write(block)
                digest.update(block)
                done += len(block)
                if progress:
                    progress(done / total if total else 0., done)
        if digest.hexdigest() != sha256.lower():
            raise RuntimeError("The download was damaged or changed (checksum mismatch). "
                               "Please try again.")
        os.replace(part, target)
    finally:
        part.unlink(missing_ok=True)
    return target


def extract(archive, files, dest):
    """Extract {output name: pattern inside zip} into dest, replacing old copies."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        for out_name, pattern in files.items():
            match = next((n for n in names if fnmatch.fnmatch(n, pattern)), None)
            if match is None:
                raise RuntimeError(f"{out_name} is missing from the download.")
            staged = dest / (out_name + ".new")
            with zf.open(match) as src, open(staged, "wb") as out:
                while block := src.read(CHUNK):
                    out.write(block)
            os.replace(staged, dest / out_name)


def install(name, progress=None, cancel=None, dest=None, url=None, sha256=None):
    """Download and install one component. progress(fraction, text) is optional."""
    spec = TOOLS[name]
    dest = Path(dest) if dest else tools_dir()
    label = spec["label"]

    def report(fraction, done):
        if progress:
            mb = done / 1048576
            total = spec["size"] / 1048576
            progress(fraction * .9, f"Downloading {label}... {mb:.0f} of {total:.0f} MB")

    with tempfile.TemporaryDirectory(prefix="trimtofit-dl-") as tmp:
        archive = Path(tmp) / "download.zip"
        download(url or spec["url"], archive, sha256 or spec["sha256"], report, cancel,
                 spec["size"])
        if progress:
            progress(.92, f"Installing {label}...")
        extract(archive, spec["files"], dest)
    for exe in spec["files"]:
        tool_name = Path(exe).stem
        if not runs(str(dest / exe), tool_name):
            raise RuntimeError(f"{label} was installed but does not start on this PC.")
    if progress:
        progress(1., f"{label} installed")
    return dest
