import sys


def self_test(report=None):
    """Headless check used to verify an installed copy: tools present, one real edit works."""
    import tempfile
    from pathlib import Path
    from trimtofit import __version__
    from trimtofit.core.audio_processor import AudioProcessor, execute, probe
    from trimtofit.utils import deps
    from trimtofit.utils.system_utils import find_tool, tool

    lines = [f"TrimToFit {__version__} self-test"]
    ok = True
    try:
        status = deps.check()
        for name in ("ffmpeg", "ffprobe", "deno", "node"):
            lines.append(f"{name}: {find_tool(name)}")
        lines.append(f"status: {status}")
        if status["ffmpeg"] != "ok":
            raise RuntimeError("FFmpeg is not available")
        with tempfile.TemporaryDirectory() as tmp:
            tone = Path(tmp) / "tone.wav"
            execute([tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i",
                     "sine=frequency=440:duration=2", str(tone)])
            out = AudioProcessor().process_audio(tone, Path(tmp) / "cut.mp3", [(500, 1500)])
            length = probe(out)["duration_ms"]
            lines.append(f"edit: 2 s tone -> {length} ms mp3")
            if abs(length - 1000) > 120:
                raise RuntimeError("unexpected output length")
        import sounddevice  # noqa: F401  (bundled audio library loads)
        import numpy  # noqa: F401
        lines.append("libraries: ok")
    except Exception as exc:
        ok = False
        lines.append(f"FAILED: {exc}")
    lines.append("PASS" if ok else "FAIL")
    text = "\n".join(lines)
    if report:
        Path(report).write_text(text, encoding="utf-8")
    if sys.stdout:
        print(text)
    return 0 if ok else 1


def repair(report=None):
    """Headless Repair: download and install every missing or broken tool."""
    from pathlib import Path
    from trimtofit.utils import deps

    lines = []
    ok = True
    for name in deps.problems():
        try:
            folder = deps.install(name)
            lines.append(f"{name}: installed in {folder}")
        except Exception as exc:
            ok = False
            lines.append(f"{name}: FAILED: {exc}")
    lines.append(f"status: {deps.check()}")
    text = "\n".join(lines)
    if report:
        Path(report).write_text(text, encoding="utf-8")
    if sys.stdout:
        print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("--self-test", "--repair"):
        command = self_test if sys.argv[1] == "--self-test" else repair
        sys.exit(command(sys.argv[2] if len(sys.argv) > 2 else None))
    from trimtofit.gui.app import AudioTrimmerApp
    app = AudioTrimmerApp()
    app.mainloop()
