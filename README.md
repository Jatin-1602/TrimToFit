# TrimToFit 1.3

An audio editor for **Windows** and **Android**. Cut and polish songs, podcasts and voice recordings on a waveform, add effects, record from a microphone, edit tags, process many files at once and save YouTube audio. It works offline except for YouTube.

## Install on Windows (for people you share it with)

Send **one** of these files from `dist\installers\`:

| File | Size | Use when |
| --- | --- | --- |
| `TrimToFit-1.3.0-Setup-Full.exe` | about 116 MB | Sharing by WhatsApp, Drive or USB. Everything is inside and no internet is needed. |
| `TrimToFit-1.3.0-Setup-Web.exe` | about 33 MB | Smaller download. Setup checks the PC and downloads FFmpeg (114 MB) and, optionally, Deno for YouTube (42 MB). |

The person opens the file and clicks **Next → Install**. No admin password, Python, FFmpeg setup or environment variables are needed. Setup adds TrimToFit to the Start Menu (and the desktop, if ticked) and to **Settings → Apps** for uninstalling.

**"Windows protected your PC"**: the installer is not code-signed, so Windows SmartScreen may show this the first time. Click **More info → Run anyway**.

If a needed part goes missing later, TrimToFit says so when it starts and offers **Install now** to download and repair it. The YouTube screen offers to install Deno if it isn't there. Every download comes from the tool's official GitHub release and is checked against a fixed SHA-256 checksum.

Requirements: Windows 10 or 11, 64-bit.

## Install on Android

Send `dist\installers\TrimToFit-1.3.0-Android-arm64.apk` (53 MB) by WhatsApp, Drive or USB. The person opens it, allows **Install unknown apps** when asked, and taps **Install**. If Play Protect warns that the app is unknown (it isn't from the Play Store), they tap **More details → Install anyway**. Requirements: Android 8.0 or newer on a 64-bit ARM phone.

On Android the app opens on **Home**: a big **Open audio or video** card, the last result, and tool cards for **Edit** (cut and effects), **Convert**, **Speed**, **Merge** and **YouTube**. Every tool works the same way: choose the file and options, tap **Preview** to listen, then **Save** to name it, pick the format and quality, and **Save to phone** or **Share**. You can also share an audio file or a YouTube link from another app to TrimToFit.

Building, signing keys, connecting a phone and sharing updates are all explained step by step in the **[Android guide](ANDROID_GUIDE.md)**.

## Tools

| Screen | What it does |
| --- | --- |
| Trim | Edit on the waveform: drag to select, drag edges to adjust, right-click to delete, Ctrl+wheel to zoom. Type exact times (`1:02.250`) or set them from the playhead. **Find silence** selects pauses automatically, **Split evenly** makes N equal parts and **Export parts** saves each selection as its own file. Remove the selections or keep only them. Undo and redo every change. |
| Trim → Effects | Volume, loudness normalise (-14 / -16 / -23 LUFS), noise reduction (light, medium, strong), pitch (±12 semitones, same speed), speed (same pitch), EQ (bass, treble, voice clarity, low cut), echo, reverse, fade in/out, smooth cuts, mono or swapped channels, sample rate. Without selections, effects apply to the whole file. **Preview Result** plays cuts and effects together. |
| Speed | 0.50× to 2.00× without changing pitch. |
| Convert | Any audio or video file to MP3, WAV, FLAC, OGG, M4A or AAC (extracts a video's soundtrack). |
| Merge | Joins files in the order you set with ↑ ↓, back to back, with a silent gap or with a crossfade. |
| Batch | Applies the same effects and format to many files, saving next to each original or in one folder. Failures are listed per file. |
| Tags & cover | Edits title, artist, album, album artist, year, genre, track and comment, and adds, replaces or removes the cover picture (MP3, FLAC, M4A, OGG). |
| Record | Records from a microphone with a live level meter and waveform, then saves the take or opens it in the Trim editor. |
| YouTube | One recorded video as audio or as video with sound. Use only media you have permission to download. |

Every screen has **Format** and **Quality** choices ("Match source" keeps the original bitrate), a **Save As** dialog and **Cancel** for running jobs. Cover art and title/artist tags are kept for MP3, FLAC and M4A.

**Trim keyboard shortcuts:** Space to play or pause, I and O to set the start and end of a selection at the playhead, ← and → to move 1 s (Shift for 5 s), Home and End, Delete to remove the selected range, Esc to deselect, Ctrl+Z to undo, Ctrl+Y or Ctrl+Shift+Z to redo.

## Help inside the app

- **First launch:** a short tour points out the main controls. Replay it from **Help → Quick tour**.
- **Hover** over any button or option for a one-line explanation.
- **ⓘ** next to each screen's title, or **F1**, opens that screen's guide.
- **Help** (bottom of the sidebar) has guides for every screen, effects explained, keyboard shortcuts, troubleshooting, **Check and repair tools** and **About** (version and open-source credits).

To edit any help wording, change `trimtofit/gui/help_text.py`.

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

- `trimtofit/core/`: FFmpeg editing and effects, waveform data, playback, recording, tags and YouTube download
- `trimtofit/gui/`: the desktop interface
- `trimtofit/utils/deps.py`: pinned tool versions, checks and the hash-verified installer
- `packaging/`: icon, Inno Setup script and the one-step installer build
- `tests/`: unit tests, a GUI test (`desktop_smoke.py`) and a live YouTube test
- `android/`: the Android app. Java interface in `android/src/`, the processing worker `android/worker.py` (it uses the same `trimtofit/core` code) and the build script `android/build.py`. See the [Android guide](ANDROID_GUIDE.md).
- `dist/installers/`: finished Windows installers and the Android APK (not stored in git)
