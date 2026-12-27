# TrimToFit for Android: the complete guide

This guide is written for someone doing Android development for the first time. It explains what is on your PC, how to build and install the app, how signing keys work, and how to share the app.

**Android Studio is not used.** Everything works with the Android command-line tools and one Python script.

---

## 1. What you have now

| Item | Where | Notes |
| --- | --- | --- |
| Latest app (APK) | `dist\installers\TrimToFit-1.3.0-Android-arm64.apk` | 53 MB. Also copied to the phone's `Download` folder. |
| Fresh builds | `android\build\TrimToFit-<version>-arm64-v8a.apk` | Created by every build. Not stored in git. |
| Signing key | `D:\Android\keys\trimtofit-release.jks` | **Back this up** (see section 4). |
| Key password | `D:\Android\keys\trimtofit-release.password.txt` | **Back this up** with the key. |
| Java (JDK 21) | `D:\Android\jdk-21.0.13.1+2` | Portable copy. Nothing was installed system-wide. |
| Android SDK | `D:\Android\sdk` | Platform 35, build-tools 35.0.0, platform-tools (adb), Google USB driver. |
| Downloaded engine parts | `android\.cache\` | Python and FFmpeg for Android, plus yt-dlp. SHA-256 checked. Not in git. |

Everything Android-related takes about 750 MB on drive D:. Drive C: holds only a few KB in `%USERPROFILE%\.android`.

**What the app is.** Package `app.trimtofit`, name "TrimToFit", version 1.3.0, for 64-bit ARM phones (almost all phones from 2017 on) with Android 8.0 or newer.

**Is it a debug or a release app?** It is a **release build**: it is not debuggable and it is signed with your own release key. It is installed directly (sideloaded) rather than from the Play Store.

---

## 2. Build the app (every time you change something)

Open **PowerShell** in the project folder (`D:\Desktop\Python\TrimToFit`) and paste these lines. The first three only last for this window; they do not change Windows settings.

```powershell
$env:JAVA_HOME   = "D:\Android\jdk-21.0.13.1+2"
$env:PATH        = "D:\Android\jdk-21.0.13.1+2\bin;D:\Android\sdk\platform-tools;$env:PATH"
$env:ANDROID_HOME = "D:\Android\sdk"

.venv\Scripts\python.exe android\build.py
```

The last line prints `Built …\android\build\TrimToFit-1.3.0-arm64-v8a.apk`.

Useful options:

| Command | What it does |
| --- | --- |
| `android\build.py --install` | Builds, then installs on the phone connected by USB |
| `android\build.py --run` | Builds, installs and opens the app |
| `android\build.py --abi x86_64` | Builds for an emulator on a PC (not needed for phones) |

The build does these steps:
1. Compiles the Java code (`android/src/*.java`).
2. Adds the app icon (drawn by `packaging/make_icon.py`) and the help text (exported from `trimtofit/gui/help_text.py`).
3. Packs the processing engine: the same Python code as the desktop app (`trimtofit/core`), plus Python, FFmpeg and yt-dlp for Android.
4. Signs the APK with your release key.

**Check the APK on the PC (optional).** This runs the exact Python code inside the APK with the desktop FFmpeg: trim, effects, speed, convert, merge, waveform and silence detection.

```powershell
.venv\Scripts\python.exe tests\check_apk.py
```

---

## 3. Version numbers (before you share an update)

Android uses two numbers, and both must change for an update:

| Number | Where | Rule |
| --- | --- | --- |
| **versionName** (what people see, for example 1.3.0) | `trimtofit/__init__.py` (`__version__`) | Shared with the Windows app. |
| **versionCode** (a whole number Android compares) | `android/build.py` (`VERSION_CODE = 3`) | **Raise it by 1 for every APK you give out.** Android refuses to install an update whose versionCode is not higher than the installed one. |

Example for the next release: set `__version__ = "1.3.1"` and `VERSION_CODE = 4`, then build.

---

## 4. The signing key (very important)

**What it is.** Every Android app is signed. The signature proves that an update comes from the same author as the installed app. The first build created your key:

- Key file: `D:\Android\keys\trimtofit-release.jks` (PKCS12 format, alias `trimtofit`, RSA 3072-bit, valid for about 27 years)
- Password: in `D:\Android\keys\trimtofit-release.password.txt` (random, created by the build)
- Certificate fingerprint (SHA-256, public, safe to share):
  `b8edc5b651ccbc0ac9cb730632dbe28d899c924fc1f35fc9e1e4c6f202095a0e`

**Why it matters.** Phones install an update only if it is signed with **the same key** as the installed app.

- If the key is **lost**: you can never update TrimToFit on any phone. People would have to uninstall it, which deletes its data, and install a new app.
- If the key is **stolen**: someone else could make "updates" that phones would accept.

**What to do now.**
1. Copy **both files** from `D:\Android\keys\` to two safe places, such as a USB stick and private cloud storage (Google Drive or OneDrive).
2. Never put them in git, never email or share them, and never put them in the project folder. `.gitignore` already blocks `*.jks` files in the project.
3. To build on another PC, copy both files to that PC and point the build at them:
   `$env:TRIMTOFIT_KEYSTORE = "E:\keys\trimtofit-release.jks"` (the password file must sit next to it).

To check which key signed an APK:

```powershell
java -jar D:\Android\sdk\build-tools\35.0.0\lib\apksigner.jar verify --print-certs dist\installers\TrimToFit-1.3.0-Android-arm64.apk
```

**Old test app.** "TrimToFit Test" (`app.trimtofit.check`) from the earlier test client was signed with a different, throwaway key and is a separate app. Uninstall it from the phone; it is not needed.

---

## 5. Connect your phone for testing (USB debugging)

One-time setup on the phone (OnePlus):
1. **Settings → About device → Version** → tap **Build number** 7 times. It says "You are now a developer".
2. **Settings → Additional settings → Developer options** → turn on **USB debugging**.
3. Connect the USB cable. On the "Allow USB debugging?" prompt, tick **Always allow from this computer** and tap **Allow**.

Check the connection in PowerShell, after the three `$env:` lines from section 2:

```powershell
adb devices          # shows your phone's id followed by "device"
```

| Message | Fix |
| --- | --- |
| `unauthorized` | Accept the prompt on the phone. |
| `offline` | Wait a few seconds, or replug the cable. |
| Nothing listed | Try another cable or port, choose **File transfer** in the phone's USB notification, and toggle USB debugging off and on. |

Handy commands:

| Command | What it does |
| --- | --- |
| `adb install -r dist\installers\TrimToFit-1.3.0-Android-arm64.apk` | Install or update the app (`-r` keeps its data) |
| `adb shell am start -n app.trimtofit/.MainActivity` | Open the app |
| `adb logcat -b crash -d` | Show recent crashes, including the exact Java line |
| `adb exec-out screencap -p > screen.png` | Save a screenshot of the phone |
| `adb push file.mp3 /sdcard/Download/` | Copy a file to the phone's Download folder |

When you are not developing, you can turn USB debugging off again.

---

## 6. Share the app with other people

1. Send `dist\installers\TrimToFit-1.3.0-Android-arm64.apk` by WhatsApp, Drive, email or USB.
2. On their phone they open the file. Android asks to allow **Install unknown apps** for the app they opened it from (Files, WhatsApp, Chrome). They allow it and tap **Install**.
3. **Play Protect** may warn that the app is unknown, because it isn't from the Play Store. They tap **More details → Install anyway**.

**Which phones work:** Android 8.0 or newer with a 64-bit ARM processor, which covers almost every phone from the last 7 years. If someone has an old 32-bit phone, build `--abi armeabi-v7a` and send them that APK.

**Updates:** build with a higher `VERSION_CODE` (section 3) and the **same key** (section 4), then send the new APK. Installing it over the old one keeps the person's data.

**Play Store (later, optional):** this needs a Google Play developer account (one-time fee), an Android App Bundle (.aab) instead of an APK, a privacy policy, and store screenshots. Google re-signs the app through Play App Signing, but your key stays your upload key. Note that Google Play does not allow apps that download from YouTube, so a Play Store version would have to leave out the YouTube tool.

---

## 7. How the app works inside

```
Java interface (android/src)  ──JSON job──▶  Python worker (android/worker.py)
   Home, Edit, Convert, …                       uses trimtofit/core (same code as desktop)
   MediaPlayer playback                          runs FFmpeg/FFprobe for Android
   ◀──── progress lines, then the result ────
```

| Part | Files |
| --- | --- |
| Screens | `HomeScreen`, `EditorScreen`, `ConvertScreen`, `SpeedScreen`, `MergeScreen`, `YouTubeScreen`, `HelpScreen` |
| Sheets | `EffectsSheet`, `SaveSheet` |
| Building blocks | `Ui.java` (colours, buttons, chips, sheets), `Icons.java` (line icons), `WaveformView.java` (touch waveform) |
| Engine bridge | `Engine.java` runs `worker.py` in its own process. Cancel stops that process. |
| Safe results | `ResultStore.java` keeps the latest result in private storage until the next one replaces it. |
| Sharing | `ResultProvider.java` gives other apps read-only access to the result you choose to share, and nothing else. |
| Opening files from other apps | `AndroidManifest.xml` accepts "Open with" for audio and video files, and "Share" for files and YouTube links. |
| Help text | Written in `trimtofit/gui/help_text.py` (`ANDROID`). Edit it there and rebuild. |

**Permissions:** only **Internet**, for YouTube. Files are opened and saved through Android's own file picker, so the app needs no storage permission and cannot see other files.

**First run:** the app unpacks its tools (about 125 MB of private storage) once per installed version. This takes a few seconds.

---

## 8. Updating the engine parts

The Android engine comes from pinned, checksum-verified downloads listed in `android/build.py`:

- `AARS`: Python and FFmpeg for Android, from youtubedl-android 0.18.1
- `WHEELS`: yt-dlp and yt-dlp-ejs

To update yt-dlp (for example when YouTube downloads start failing):
1. Get the new wheel file names and their SHA-256 from pypi.org.
2. Replace both entries in `WHEELS`.
3. Build, run `tests\check_apk.py`, and test a real YouTube link on the phone.

---

## 9. Testing checklist before sharing a new version

1. On the PC, all pass:
   - `.venv\Scripts\python.exe -m unittest discover -s tests`
   - `tests\check_apk.py`
2. `android\build.py --run`, with the phone connected, then:
   - **Home** → Open your test song → select a part → **Preview** (you should hear the cut).
   - **Effects:** Normalise and Fade in → **Save** → name it → **Save to phone**. Then play the file in the phone's Files app.
   - **Share** from the result panel opens the share menu.
   - **Convert** to M4A, **Speed** at 1.5×, **Merge** with a crossfade, **YouTube** with a link you are allowed to download.
   - **Help → Device check** passes.
3. `adb logcat -b crash -d` shows no new TrimToFit crashes.
4. Raise `VERSION_CODE`, rebuild, and copy the APK to `dist\installers\`.

---

## 10. Troubleshooting

| Problem | Fix |
| --- | --- |
| `Set ANDROID_HOME …` when building | Run the three `$env:` lines from section 2 in this PowerShell window. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | The phone has a copy signed with another key. Uninstall it first (this deletes its data), or build with the original key. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | Raise `VERSION_CODE` in `android/build.py`. |
| Certificate or SSL errors during the first build | The build uses Windows' certificate store, so check your internet connection or proxy, then build again. |
| App crashes | `adb logcat -b crash -d` shows the exact Java file and line. |
| "Device check" fails on a phone | The message names the failing step. Check free storage (at least 300 MB). |
| `sdkmanager` warns it is deprecated | Google replaced it with `android.exe sdk`. Package names use `/`, for example `D:\Android\sdk\cmdline-tools\latest\bin\android.exe --sdk=D:\Android\sdk sdk install platforms/android-36`. |
