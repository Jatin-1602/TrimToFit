"""Small per-user settings file (%APPDATA%\\TrimToFit\\settings.json)."""
import json
import os
from pathlib import Path


def path():
    if custom := os.environ.get("TRIMTOFIT_SETTINGS"):
        return Path(custom)
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "TrimToFit" / "settings.json"


def load():
    try:
        return json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def get(key, default=None):
    return load().get(key, default)


def set(key, value):  # noqa: A001 (mirrors get)
    data = load()
    data[key] = value
    target = path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass   # settings are a convenience; never block the app
