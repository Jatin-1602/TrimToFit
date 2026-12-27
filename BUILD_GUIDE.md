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

## Windows executable, optional

Start with the Windows launcher in the README to create the virtual environment. Then run these commands in Command Prompt in the project folder.

```bat
.venv\Scripts\python.exe -m pip install pyinstaller
.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm TrimToFit.spec
.venv\Scripts\python.exe -c "from trimtofit.utils.system_utils import tool; import shutil; [shutil.copy2(tool(x), 'dist/'+x+'.exe') for x in ('ffmpeg', 'ffprobe', 'deno')]"
```

Keep the three tool executables next to the desktop executable. Test the folder on a Windows machine before sharing. The spec collects CustomTkinter, yt-dlp and the JavaScript support files. Build a new desktop executable to update the bundled downloader. The launch scripts can also run the source directly.

## Repeat the checks

With the dependencies installed and the environment activated, run the following commands from the project root. To run both Android file-lifecycle tests, put a JDK on PATH and use a filesystem supporting symbolic links. The GUI smoke test needs a desktop display. The automated HTTP fixture uses only local, generated media.

```sh
python -m unittest discover -s tests -v
python tests/desktop_smoke.py
```

`tests/test_youtube_live.py` downloads a real YouTube video as MP3 and as video on every run. It is skipped only when youtube.com cannot be reached. Set `TRIMTOFIT_SKIP_LIVE=1` to skip it, or `TRIMTOFIT_LIVE_URL` to test another video. A failure here usually means YouTube changed something: run `Update-Windows.cmd` to update yt-dlp.

If desktop media tools are in custom locations, the app accepts absolute executable paths in TRIMTOFIT_FFMPEG, TRIMTOFIT_FFPROBE, TRIMTOFIT_DENO, TRIMTOFIT_NODE and TRIMTOFIT_QJS. Individual tool overrides take priority over the bin folder and PATH.
