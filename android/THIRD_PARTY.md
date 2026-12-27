# Android app: third-party components

The desktop application retains Jatin Gupta’s MIT notice at the project root.
The Android app (`app.trimtofit`) includes separate third-party components. Preserve their licensing and source requirements when redistributing. GPL-3.0.txt accompanies the app.

* Native runtime packages from [youtubedl-android 0.18.1](https://github.com/yausername/youtubedl-android) (GPL-3.0). See the upstream [FFmpeg](https://github.com/yausername/youtubedl-android/blob/master/BUILD_FFMPEG.md) and [Python](https://github.com/yausername/youtubedl-android/blob/master/BUILD_PYTHON.md) build instructions, [Termux packages](https://github.com/termux/termux-packages), [Python](https://www.python.org/psf/license/), [QuickJS](https://bellard.org/quickjs/) and [FFmpeg](https://ffmpeg.org/). The pinned Maven packages contain these runtimes and dependent shared libraries. The Java/Kotlin wrapper classes and the old bundled downloader are not included.
* [yt-dlp](https://github.com/yt-dlp/yt-dlp/tree/2026.12.12) and [yt-dlp-ejs](https://github.com/yt-dlp/ejs) are included from Python wheels, with their package metadata and license files. See build.py for exact inputs, checksums and packaging.
* Before public distribution (for example a store listing), review the third-party licence obligations and arrange the corresponding source for all GPL binaries. The in-app About page lists these components.
