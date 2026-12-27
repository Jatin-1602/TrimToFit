# TrimToFit 1.1

## Android update for missing output files

Install the supplied 1.1 ARM64 APK directly over 1.0 and choose **Update**. Both builds use the same application ID and signing certificate. If 1.0 already deleted the temporary file, the update cannot restore it. Process the original media again.

The previous cleanup step could delete a finished MP3 when the worker and Android returned different paths to the same file. Version 1.1 verifies the file and moves it into a separate private folder before it removes the working directory. The result survives opening the save picker, closing the app and clearing its cache. **Save copy** exports a separate file to a location you select. Use **×** beside Save copy to clear only the private result. Save anything you want to keep before the next successful job, including Device check.

The uploaded project was a Python and CustomTkinter desktop application. This copy keeps its five screens and adds a separate Android test client that runs the same audio and YouTube processing code. The original Android project was unavailable. This test app has its own package ID, app storage and signing key.

## Test on a phone

1. Install the separately supplied TrimToFit ARM64 test APK on an Android 8.0 or newer phone with a 64-bit ARM operating system. Use the Android installer and allow installation from your file manager only if you trust this build. No PC, server or Python installation is needed on the phone.
2. Open **TrimToFit Test**. Tap **Device check** and **Run offline check**. Keep the app open while it prepares the tools. The first run needs roughly 125 MiB of additional private storage for the runtime, plus working space for your files.
3. After the check passes, tap **Preview** at low volume. You should hear a short test tone. Tap **Save copy** to check the system document picker. The app retains one private result. A new successful job replaces it. Cancelling the picker or encountering a processing failure keeps it available.
4. Choose **Convert / extract audio** from the tool menu, select a local video with sound, choose MP3 and tap **Convert to audio**. Preview and save. This works offline.
5. For an authorised public YouTube video, choose **YouTube**, paste one link and select an audio format or **Video + audio**. Tap **Download** and then **Save copy**. Video export prefers MP4. The actual container depends on the streams. Preview plays the audio track. Open a saved video with a video player.

The offline check does not contact YouTube. Live downloads failed with HTTP 403 in the build environment. A particular video or network may still be unavailable. There is no account login, cookie import, live recording or playlist download. Use only media you have permission to download. If online access fails, use a local copy of your recording in the converter.

Use the Android system picker to choose input files and export destinations. Leave enough free space for temporary input copies, output, any downloaded streams and the saved copy. Keep TrimToFit in the foreground. Screen rotation is handled, but the app does not resume jobs after process termination. Use the source build instructions for other CPU types.

## Windows desktop

Extract the full source ZIP to a writable folder. Install 64-bit Python 3.12 with Tcl/Tk, then double-click **Run-Windows.cmd**. The first run creates a local virtual environment and downloads dependencies, including FFmpeg, FFprobe and Deno on x64 Windows. Later launches reuse it. Run **Update-Windows.cmd** to refresh the desktop downloader. The Android build has its own pinned versions.

On Linux and macOS, install Tk, FFmpeg, FFprobe and Deno or a current Node.js runtime, then use Python 3.12 from the project root.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Desktop edits are saved beside the selected source or the first merge input. For YouTube, the app asks for a destination folder. When a name already exists, the app adds a suffix. Preview on desktop uses the system's default MP3 player.

## Editing tools

| Tool | How it works |
| --- | --- |
| Trim | Add time ranges. Keep only those ranges or remove them. Overlaps are combined once. Android accepts seconds, minutes and seconds, or hours with up to three fractional digits on seconds. Enter one range per line, e.g. `0:10 - 0:15.500`. |
| Speed | Set 0.50× through 2.00×. FFmpeg changes tempo while retaining pitch. |
| Convert | Extract the first audio stream of a local audio or video file into MP3, WAV, FLAC, OGG Vorbis, M4A or AAC. |
| Merge | Combine two or more audio tracks in order, including mixed sample rates. Android has move-up and remove controls. |
| YouTube | Download a single recording as audio or video with sound. Short links, watch URLs and Shorts links are supported. |

Edits re-encode audio. Lossy formats can change quality. Android playback support varies by container and codec. The app checks that the export has a readable audio stream and a positive duration before showing success.

## Files and verification

- `trimtofit/core/` holds the shared FFmpeg and yt-dlp implementations.
- `trimtofit/gui/` contains the original desktop interface with revised event handling.
- `android/` contains the Java test interface, manifest, resources, Python worker and build script.
- `tests/` contains the repeatable checks, including a local HTTP simulation of an unavailable stream.
- [Build guide](BUILD_GUIDE.md) covers APK and Windows packaging.
- [Test results](TEST_RESULTS.md) records the actual checks and open limitations.
