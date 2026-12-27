# Build and run

## Android test APK

This standalone test client uses the Android SDK command-line tools directly. It is separate from any existing Android Studio project. The Java client invokes the shared Python worker locally. It has no backend, secret configuration or API key.

Install Python 3.12, JDK 17 or 21, Android SDK Platform 35 and Build Tools 35.0.0. Put the JDK bin folder on PATH. Set ANDROID_HOME to the SDK folder. From the extracted project root, run the following commands.

```sh
python android/build.py
python tests/check_apk.py
```

The second command is optional. It requires local FFmpeg, FFprobe and Deno or Node and tests the code in the APK on the build computer. It cannot verify Android runtime behaviour.

The build writes `android/build/TrimToFit-arm64-v8a.apk`. Use `python android/build.py --abi x86_64` for a compatible emulator, or specify `armeabi-v7a` for a 32-bit ARM device. Each invocation generates a single-architecture package. The script uses a local Android test key in `android/.debug.keystore`. Do not distribute that key or use it for production. A rebuild signed by a different key cannot update the supplied test APK in place. Save any results before uninstalling the test app. The package name is `app.trimtofit.check`.

On the first build the script downloads the pinned runtime AARs and Python wheels into `android/.cache` and verifies their SHA-256 digests. Subsequent builds can reuse the cache. The APK embeds FFmpeg, FFprobe, CPython 3.12, QuickJS, yt-dlp and its EJS component. When updating yt-dlp for Android, review the matching yt-dlp-ejs version, replace both entries and hashes in WHEELS in the build script, rebuild, and repeat the device and link tests. The build packages the Python processing files directly from this tree.

The Android client copies selected documents into its own cache, invokes `worker.py` with JSON on standard input, then offers preview and export via the document picker. After validation with FFprobe, ResultStore verifies the output belongs to that job and moves it to no-backup storage before scratch cleanup. The app restores the last result using a small pointer file. The package requests INTERNET for YouTube. Local editing uses app-private storage and the system file picker. Review [third-party components](android/THIRD_PARTY.md) before distribution.

## Windows installers (release)

One-time setup on the build PC:

```bat
winget install JRSoftware.InnoSetup
.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
```

Make a release:

1. Set the new version in `trimtofit/__init__.py` (`__version__ = "1.2.1"`).
2. Run the following command.

   ```bat
   .venv\Scripts\python.exe packaging\build_installers.py
   ```

   It draws the icon, builds `dist\TrimToFit\` (PyInstaller, one-folder) and checks it with `--self-test`. It then downloads the pinned FFmpeg and Deno archives into `packaging\.cache` (SHA-256 checked, reused on later builds) and runs Inno Setup twice. The last lines print both installer paths, sizes and SHA-256.
3. Test on a PC without Python or FFmpeg (see below). Then share `dist\installers\TrimToFit-<version>-Setup-Full.exe` or `-Web.exe`.

Options: `--skip-app` reuses the last app build. `--only full` or `--only web` builds one installer.

**Updating FFmpeg or Deno:** change the `version`, `url`, `sha256` and `size` in `trimtofit/utils/deps.py`. That file is the single source for the app's Repair, the web installer and the full installer. Get the hash from the release page or with `certutil -hashfile <zip> SHA256`. Rebuild and run the full test suite, because FFmpeg updates can change behaviour.

**How it fits together**

- `packaging/TrimToFit.iss` installs per user (`%LOCALAPPDATA%\Programs\TrimToFit`, no admin). It adds Start Menu and optional desktop shortcuts and an uninstaller, and upgrades in place because the AppId is fixed.
- The Full installer copies `ffmpeg.exe`, `ffprobe.exe` and `deno.exe` into `{app}\bin`.
- The Web installer shows a "Checking your PC" page. Inno downloads the missing archives with SHA-256 checks and PowerShell `Expand-Archive` unpacks them into `{app}\bin`. If a download fails, the user can retry or continue. The app then offers the install at start-up.
- The app finds tools in `{app}\bin`, then `%LOCALAPPDATA%\TrimToFit\bin`, then PATH (`trimtofit/utils/system_utils.py`). It needs no environment variables.

**Silent install for testing.** Run it from PowerShell or cmd. Git Bash rewrites `/SWITCHES` into paths.

```bat
TrimToFit-1.2.0-Setup-Full.exe /VERYSILENT /SUPPRESSMSGBOXES /DIR=C:\Temp\ttf /MERGETASKS=!desktopicon
C:\Temp\ttf\TrimToFit.exe --self-test C:\Temp\ttf-report.txt
C:\Temp\ttf\unins000.exe /VERYSILENT
```

The web installer also accepts `/NODENO` to skip YouTube support in a silent install.

**Checklist on a clean PC** (no Python, no FFmpeg):

1. Run the Full installer, keep the defaults and launch TrimToFit. No setup dialog should appear.
2. Trim a song: check the waveform, playback, Preview and Save As.
3. Uninstall from Settings → Apps. The folder and shortcuts should be gone.
4. Run the Web installer with internet access, untick Deno and launch the app. The YouTube screen should show the Install banner. Click it and download a video.
5. Delete `%LOCALAPPDATA%\Programs\TrimToFit\bin\ffprobe.exe` and start the app. It should offer **Install now** and work afterwards.

## Repeat the checks

With the dependencies installed and the environment activated, run the following commands from the project root. To run both Android file-lifecycle tests, put a JDK on PATH and use a filesystem supporting symbolic links. The GUI smoke test needs a desktop display. The automated HTTP fixture uses only local, generated media.

```sh
python -m unittest discover -s tests -v
python tests/desktop_smoke.py
```

`tests/test_youtube_live.py` downloads a real YouTube video as MP3 and as video on every run. It is skipped only when youtube.com cannot be reached. Set `TRIMTOFIT_SKIP_LIVE=1` to skip it, or `TRIMTOFIT_LIVE_URL` to test another video. A failure here usually means YouTube changed something: run `Update-Windows.cmd` to update yt-dlp.

If desktop media tools are in custom locations, the app accepts absolute executable paths in TRIMTOFIT_FFMPEG, TRIMTOFIT_FFPROBE, TRIMTOFIT_DENO, TRIMTOFIT_NODE and TRIMTOFIT_QJS. Individual tool overrides take priority over the bin folder and PATH.
