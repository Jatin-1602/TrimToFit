# Test record · TrimToFit 1.3.0 · 27 December 2026

## Windows desktop

| Check | Result |
| --- | --- |
| Unit tests (`python -m unittest discover -s tests`) | 72 tests, all pass, including the live YouTube download. The two Android storage tests run when a JDK is on PATH; with the JDK, one passes and one is skipped because it needs symbolic-link rights on Windows. |
| GUI smoke test (`tests/desktop_smoke.py`) | Passes. |
| Installers | The full and web 1.3.0 installers install, pass `--self-test` and uninstall (tested when they were built). |

## Android (OnePlus Nord CE 4 Lite, Android 16, over USB)

| Check | Result |
| --- | --- |
| Install and launch | Installs as a release-signed app (`app.trimtofit` 1.3.0, version code 3); no crashes. |
| Device check (Help) | Passes: all six formats, trim, speed, crossfade merge, effects and the YouTube components. |
| Edit | Waveform of a 2:01.5 MP3. Swipe to select, drag to move, long-press to delete, undo/redo, zoom buttons and find silence work. Cut 9.7 s, normalise to −16 and fade in 2 s: saved 1:51.9, −15.2 LUFS, silent start, 192 kbps. |
| Save and Share | The Save sheet works (name, format, quality). Save to phone writes through Android's dialog. Share opens Android's share menu with the right file. |
| Convert / Speed / Merge | MP3 to M4A gives 2:01.5. 1.5× gives 1:21.0. Two copies with a 1 s crossfade give 4:02.1. |
| YouTube | A shared link downloads as MP3 (2:01.5) in about 50 s. |
| Help and tour | All help pages open; the 5-step tour highlights the real controls. |
| Large text (130%) and a narrow screen | No clipped controls after the auto-size fix. Content scrolls on very narrow screens. |
| APK engine on the PC (`tests/check_apk.py`) | check, trim, effects, speed, convert, merge, waveform (without numpy) and silence pass. |

**Not yet tested on a phone:** pinch-zoom (adb can only simulate one finger), and Find silence, Split evenly and Export parts from the new ⋮ menu. These passed on the phone before the redesign, and the engine code is unchanged.

APK SHA-256: `8b4966af180bd1d1f335eb538b9d4c4bf93bb26dd96db1fef23537a7ab124cec`
