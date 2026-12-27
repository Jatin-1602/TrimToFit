"""Locate the actual tools, including an unpacked Windows desktop bundle."""
import os
from pathlib import Path
import shutil
import sys


def app_root():
    """The installed app folder, or the project folder when run from source."""
    return (Path(sys.executable).parent if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[2])


def user_tools_dir():
    """Per-user tools folder, used when the app folder is not writable."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    return Path(base) / "TrimToFit" / "bin"


def find_tool(name):
    if path := os.environ.get("TRIMTOFIT_" + name.upper()):
        return path if Path(path).is_file() else None
    root = app_root()
    filename = name + (".exe" if os.name == "nt" else "")
    for directory in (root, root / "bin", user_tools_dir()):
        candidate = directory / filename
        if candidate.is_file():
            return str(candidate)
    if name in ("ffmpeg", "ffprobe") and os.name == "nt":
        try:
            import ffmpeg
            binary = getattr(ffmpeg, name.upper() + "_PATH", None)
            if binary and Path(binary).is_file():
                return str(binary)
        except ImportError:
            pass
    for directory in (Path(sys.executable).parent, Path(sys.prefix) / "Scripts",
                      Path(sys.prefix) / "bin"):
        candidate = directory / filename
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def tool(name):
    path = find_tool(name)
    if not path:
        raise RuntimeError(f"Cannot find {name}. Install it or put it in the app's bin folder.")
    return path


def check_ffmpeg_availability():
    return bool(find_tool("ffmpeg") and find_tool("ffprobe"))
