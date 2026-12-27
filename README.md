# TrimToFit 1.2

A Windows audio editor. Cut parts out of a song or recording on its waveform, change speed, convert formats, join files and save YouTube audio. It works offline except for YouTube.

## Install (for people you share it with)

Send **one** of these files from `dist\installers\`:

| File | Size | Use when |
| --- | --- | --- |
| `TrimToFit-1.2.0-Setup-Full.exe` | about 116 MB | Sharing by WhatsApp, Drive or USB. Everything is inside and no internet is needed. |
| `TrimToFit-1.2.0-Setup-Web.exe` | about 33 MB | Smaller download. Setup checks the PC and downloads FFmpeg (114 MB) and, optionally, Deno for YouTube (42 MB). |

The person opens the file and clicks **Next → Install**. No admin password, Python, FFmpeg setup or environment variables are needed. Setup adds TrimToFit to the Start Menu (and the desktop, if ticked) and to **Settings → Apps** for uninstalling.

**"Windows protected your PC"**: the installer is not code-signed, so Windows SmartScreen may show this the first time. Click **More info → Run anyway**.

If a needed part goes missing later, TrimToFit says so when it starts and offers **Install now** to download and repair it. The YouTube screen offers to install Deno if it isn't there. Every download comes from the tool's official GitHub release and is checked against a fixed SHA-256 checksum.

Requirements: Windows 10 or 11, 64-bit.

## Tools

| Screen | What it does |
| --- | --- |
| Trim | Shows the waveform. Drag to select parts, drag edges to adjust, Ctrl+wheel to zoom, Space to play. Type exact times (for example `1:02.250`) or set them from the playhead. Remove the selections or keep only them, preview the result, then **Save As**. |
| Speed | 0.50× to 2.00× without changing pitch. |
| Convert | Any audio or video file to MP3, WAV, FLAC, OGG, M4A or AAC (extracts a video's soundtrack). |
| Merge | Joins two or more files in order, including different sample rates. |
| YouTube | One recorded video as audio or as video with sound. Use only media you have permission to download. |

Every screen has **Format** and **Quality** choices ("Match source" keeps the original bitrate), a **Save As** dialog and **Cancel** for running jobs. Cover art and title/artist tags are kept for MP3, FLAC and M4A.

## Run from source (developers)

Install 64-bit Python 3.12 with Tcl/Tk, then double-click **Run-Windows.cmd**. It creates `.venv` and installs the dependencies, including FFmpeg, FFprobe and Deno. Run **Update-Windows.cmd** after pulling changes. Or do it by hand:

```sh
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

`main.py --self-test` checks the tools and runs one real edit. `main.py --repair` installs any missing tools without opening the window.

To build the installers, see the [Build guide](BUILD_GUIDE.md).

## Project layout

- `trimtofit/core/`: FFmpeg editing, waveform data, playback and YouTube download
- `trimtofit/gui/`: the desktop interface
- `trimtofit/utils/deps.py`: pinned tool versions, checks and the hash-verified installer
- `packaging/`: icon, Inno Setup script and the one-step installer build
- `tests/`: unit tests, a GUI test (`desktop_smoke.py`) and a live YouTube test
- `android/`: a separate Android test client that uses the same processing code (see [Build guide](BUILD_GUIDE.md) and [Test results](TEST_RESULTS.md))
