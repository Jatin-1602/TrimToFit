# Test record · Android 1.1 · 26 December 2026

The original ZIP contained a Windows desktop app only. The Android package is a separate test client. No physical Android phone or usable Android emulator was available for this run.

| Check | Result |
| --- | --- |
| Python 3.12, FFmpeg and FFprobe 7.1.6, yt-dlp 2026.12.12 and Deno 2.9.10 | 17 existing tests and 2 new storage tests passed on Linux. |
| Editing | Verified keep/remove ranges, non-mutating overlap handling, empty selections, 0.50× through 2.00× tempo, mixed-rate merge, six format exports from a video, invalid files, no audio and repeated output names. |
| Reproduction on 1.0 | Generated a 1-second MP3 and used two paths to the same job directory. The Java filename comparison rejected the 25,747-byte result and the original cleanup removed it. |
| Android 1.1 storage | Ran the Java class compiled into the APK on a host JVM with both direct and aliased paths. Verified the result survived cleanup, its preview descriptor opened, reopening the store restored it and an export matched byte for byte. Empty or misplaced outputs preserved the prior result. A repeated filename, clearing the private copy and reopening a missing result were also tested. |
| Installation | Confirmed the APK has the original app ID and signing certificate, with version code increased from 1 to 2. |
| Desktop interface (previous release, unchanged) | All five screens exercised under a virtual Linux display. Verified preview generation, save, speed, conversion, merge, both download modes from a local fixture and recovery after an error. The player launch and modal dialogs were intercepted. |
| HTTP download | Real yt-dlp and FFmpeg processed locally generated audio and video. One fixture returned 403 for the preferred audio stream. The downloader picked a working alternate and muxed it with the separate video track. A missing output was rejected. |
| Live YouTube (previous release, unchanged) | One public test video was unavailable. A second link returned metadata for 17 formats. The media requests for MP3 and video were refused with HTTP 403. Checking the available audio and combined streams also produced no downloadable result. No live download succeeded in this environment. |
| Android build | Compiled for Android API 35, minimum API 26, ARM64. APK signature schemes v2 and v3 verified. Zip alignment, archive integrity, launcher and native architecture checked. |
| Packaged worker | Extracted the actual Python code and downloader from the signed APK. Ran it on Linux with the host Python and media executables. Offline test output measured 2.038 s, trim 1.500 s, tempo 1.997 s, conversion 3.018 s and merged result 6.037 s. |
| Still unverified | Android launch, native execution, phone storage picker, Android playback, live YouTube downloads and Windows installer or executable behaviour. |

## Phone test sequence

1. Install 1.1 as an update. Run **Device check**, tap **Preview**, open **Save copy** and cancel. Reopen the app, then save the tone and confirm that Files plays it.
2. Convert a local video with sound to MP3. Save it and reopen it from Files.
3. Trim the file, try both selection modes, then adjust speed and merge two clips.
4. Test one public link you are authorised to use in both YouTube modes. A 403 or unavailable stream can occur even after the offline check passes.
5. If a step fails, record the device model, Android version, tool, output format and exact error message. Do not share authentication details or private media URLs.

The APK is signed for private testing. Its SHA-256 digest is `15f0e1365e6ad798f81e322e51a204d1ac8f3f2004bbd99c5c60d5c2767a7538`.
