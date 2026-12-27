"""GUI exercise. Run on a machine with a display and dependencies installed.

Playback is replaced by a recorder, so the test makes no sound.
"""
from functools import partial
import http.server
from pathlib import Path
import subprocess
import sys
import threading
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trimtofit.gui.app import AudioTrimmerApp  # noqa: E402
from test_media import MediaTest, URL  # noqa: E402
from trimtofit.core.audio_processor import Cancelled, probe  # noqa: E402
from trimtofit.core.player import Player  # noqa: E402
from trimtofit.utils.system_utils import tool  # noqa: E402


def main():
    MediaTest.setUpClass()
    # Own settings file, with the first-launch tour already seen (it is tested explicitly below)
    import json, os
    settings_file = MediaTest.root / 'settings.json'
    settings_file.write_text(json.dumps({'tour_done': True}))
    os.environ['TRIMTOFIT_SETTINGS'] = str(settings_file)
    root = MediaTest.root
    saved = root / 'saved'
    saved.mkdir()
    app = AudioTrimmerApp()
    errors, done, plays = [], [], []
    app.report_callback_exception = lambda typ, value, tb: errors.append(f'{typ.__name__}: {value}')

    def wait(test, limit=30):
        stop = time.monotonic() + limit
        while not test():
            app.update()
            if time.monotonic() > stop:
                raise RuntimeError(f'Timeout, errors = {errors}')
            time.sleep(.02)

    def click(action, while_running=None):
        total = len(done)
        action()
        if while_running:
            while_running()
        wait(lambda: len(done) > total or errors)
        if errors:
            raise RuntimeError(errors)

    save_as = []  # next paths the Save As dialog returns

    def fake_save_dialog(**kwargs):
        name = save_as.pop(0)
        return str(saved / name) if name else ''

    def fake_play(self, start_ms=None, end_ms=None):
        plays.append((self.path, start_ms, end_ms))

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0),
        partial(http.server.SimpleHTTPRequestHandler, directory=str(root)))
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with patch('tkinter.messagebox.showinfo', lambda title, msg: done.append(msg)), \
             patch('tkinter.messagebox.showerror', lambda title, msg: errors.append(msg)), \
             patch('tkinter.messagebox.showwarning', lambda title, msg: errors.append(msg)), \
             patch('tkinter.filedialog.asksaveasfilename', fake_save_dialog), \
             patch.object(Player, 'play', fake_play):
            app.update()

            # ---- Trim: waveform, drag to select, typed times, preview, save ----
            v = app.trim_view
            v.set_file(str(MediaTest.audio))
            wait(lambda: v.duration)
            assert abs(v.duration - 4000) < 30, v.duration
            assert v.waveform.peaks is not None and v.waveform.peaks.size > 3900
            app.update()
            wf = v.waveform
            y = wf.winfo_height() // 2 + 10
            x0, x1 = wf.ms_to_x(1000), wf.ms_to_x(2000)
            wf.event_generate('<ButtonPress-1>', x=int(x0), y=y)
            wf.event_generate('<B1-Motion>', x=int((x0 + x1) / 2), y=y)
            wf.event_generate('<B1-Motion>', x=int(x1), y=y)
            wf.event_generate('<ButtonRelease-1>', x=int(x1), y=y)
            app.update()
            assert len(v.ranges) == 1 and len(v.rows) == 1, v.ranges
            start, end = v.ranges[0]
            assert abs(start - 1000) < 20 and abs(end - 2000) < 20, v.ranges[0]

            # A click (no drag) moves the playhead instead of making a range
            wf.event_generate('<ButtonPress-1>', x=int(wf.ms_to_x(3000)), y=y)
            wf.event_generate('<ButtonRelease-1>', x=int(wf.ms_to_x(3000)), y=y)
            assert len(v.ranges) == 1 and abs(wf.playhead - 3000) < 20, wf.playhead

            # Typed times: exact milliseconds, invalid input is flagged, wheel nudges
            row = v.rows[0]
            row.start.delete(0, 'end'); row.start.insert(0, '0:00.750'); row.start._commit()
            row.end.delete(0, 'end'); row.end.insert(0, '1.5'); row.end._commit()
            assert v.get_ranges_in_ms() == [(750, 1500)], v.get_ranges_in_ms()
            row.end.delete(0, 'end'); row.end.insert(0, '0:75'); row.end._commit()
            assert row.end.invalid and v.get_ranges_in_ms() == [(750, 1500)]
            row.end.set_ms(1500)
            assert not row.end.invalid
            row.end._entry.event_generate('<MouseWheel>', delta=120)
            assert v.get_ranges_in_ms() == [(750, 1600)], v.get_ranges_in_ms()
            row.end._entry.event_generate('<MouseWheel>', delta=-120)

            # Play a range and the "set to playhead" button
            v.play_range(v.ranges[0])
            assert plays[-1] == (str(MediaTest.audio), 750, 1500), plays[-1]
            v.add_range()
            assert len(v.ranges) == 2
            v.remove_range(v.ranges[1])
            assert len(v.rows) == 1
            row = v.rows[0]  # the list is rebuilt when ranges are added or removed

            # Preview renders the result and plays it in the app
            def trim_locked():
                for w in (v.save_btn, v.add_btn, v.keep_radio, v.remove_radio, row.remove,
                          row.start, row.end_pin):
                    assert w.cget('state') == 'disabled', w
                assert v.cancel_btn.winfo_manager() == 'grid'
                assert not wf.enabled
            v.on_preview()
            trim_locked()
            wait(lambda: v.preview_player.path)
            assert abs(probe(v.preview_player.path)['duration_ms'] - 3250) < 60
            assert plays[-1][0] == v.preview_player.path
            assert row.start.cget('state') == 'normal' and wf.enabled
            assert v.cancel_btn.winfo_manager() == ''

            # Save As: chosen name, format and quality
            v.options.format_combo.set('MP3')
            v.options.quality_combo.set('128 kbps')
            save_as.append('trim result.mp3')
            click(v.on_save)
            out = saved / 'trim result.mp3'
            assert out.exists() and abs(probe(out)['bitrate'] - 128000) < 8000, probe(out)
            # Cancelling the dialog does nothing
            save_as.append('')
            v.on_save()
            app.update()
            assert not v.busy

            # Keep mode and replacing a file the dialog confirmed
            v.mode_var.set('keep'); v.mode_changed()
            save_as.append('trim result.mp3')
            click(v.on_save)
            assert abs(probe(out)['duration_ms'] - 750) < 80, probe(out)['duration_ms']
            assert not (saved / 'trim result_1.mp3').exists()

            # Cancel a running job
            started = threading.Event()

            def slow_job(*args, cancel=None, **kwargs):
                started.set()
                while not cancel.is_set():
                    time.sleep(.02)
                raise Cancelled()
            with patch.object(app.processor, 'process_audio', slow_job):
                save_as.append('never.mp3')
                v.on_save()
                wait(lambda: started.is_set())
                v.cancel_job()
                wait(lambda: not v.busy)
            assert v.status_label.cget('text') == 'Cancelled'
            assert not (saved / 'never.mp3').exists()
            assert v.save_btn.cget('state') == 'normal'

            # ---- Trim: undo/redo and keyboard shortcuts ----
            class Key:
                def __init__(self, keysym, state=0):
                    self.keysym, self.state = keysym, state
            v.mode_var.set('remove'); v.mode_changed()
            v.restore([]); v.record()
            before = v.snapshot()
            v.add_range()
            assert len(v.ranges) == 1
            assert v.handle_key(Key('z', 0x0004)) and v.snapshot() == before        # Ctrl+Z
            assert v.handle_key(Key('y', 0x0004)) and len(v.ranges) == 1           # Ctrl+Y
            app.focus_set(); app.update()
            v.select_range(None)
            v.seek_to(500)
            assert v.handle_key(Key('i'))                                           # mark in
            v.handle_key(Key('Right'))                                              # +1 s
            assert abs(wf.playhead - 1500) < 5, wf.playhead
            assert v.handle_key(Key('o'))                                           # mark out
            assert [500, 1500] in v.ranges, v.ranges
            assert v.handle_key(Key('Delete')) and [500, 1500] not in v.ranges
            v.handle_key(Key('Home'))
            assert wf.playhead == 0
            row_entry = v.rows[0].start._entry
            row_entry.focus_set(); app.update()
            assert not v.handle_key(Key('i'))          # typing in a time field is left alone
            app.focus_set(); app.update()

            # ---- Trim: effects, find silence, split and export parts ----
            speech = root / 'speech.wav'
            subprocess.run([tool('ffmpeg'), '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'aevalsrc=if(lt(t\\,1)+gt(t\\,2)\\,0.4*sin(2*PI*300*t)\\,0):s=44100:d=3',
                            str(speech)], check=True)
            v.set_file(str(speech))
            wait(lambda: v.duration)
            with patch('trimtofit.gui.views.FindSilenceDialog',
                       lambda master, on_find: on_find(-40, 500, 50)):
                v.find_silence()
                wait(lambda: not v.busy)
            assert len(v.ranges) == 1 and abs(v.ranges[0][0] - 1050) < 40, v.ranges
            assert v.mode_var.get() == 'remove'
            v.tabs.set('Effects')
            v.effects.gain.set(6, notify=True)
            v.effects.fade_in.delete(0, 'end'); v.effects.fade_in.insert(0, '0.5')
            v.effects._changed()
            assert 'Effects (2 on)' in v.tabs._segmented_button._buttons_dict['Effects'].cget('text')
            v.effects.fade_in.delete(0, 'end'); v.effects.fade_in.insert(0, 'abc')
            v.on_save()
            assert errors and 'red' in errors[-1]; errors.clear()
            v.effects.fade_in.delete(0, 'end'); v.effects.fade_in.insert(0, '0.5')
            v.options.format_combo.set('WAV'); v.options._sync()
            save_as.append('no pause.wav')
            click(v.on_save)
            out = saved / 'no pause.wav'
            assert abs(probe(out)['duration_ms'] - 2100) < 80, probe(out)['duration_ms']
            v.effects.reset()
            assert v.current_effects() is None
            with patch('customtkinter.CTkInputDialog.get_input', lambda self: '3'):
                v.split_evenly()
            assert len(v.ranges) == 3 and v.mode_var.get() == 'keep'
            with patch('tkinter.filedialog.askdirectory', return_value=str(saved / 'parts')):
                click(v.export_parts)
            parts = sorted((saved / 'parts').iterdir())
            assert [p.name for p in parts] == ['speech_part1.wav', 'speech_part2.wav',
                                               'speech_part3.wav'] or \
                   [p.name for p in parts] == ['speech_part01.wav', 'speech_part02.wav',
                                               'speech_part03.wav'], parts
            assert all(abs(probe(p)['duration_ms'] - 1000) < 60 for p in parts)
            v.handle_key(Key('z', 0x0004))
            assert len(v.ranges) == 1          # undo the split
            v.tabs.set('Selections')

            # ---- Speed ----
            app.select_speed_view()
            app.speed_view.set_file(str(MediaTest.audio))
            app.speed_view.speed_var.set(1.25)
            save_as.append('faster.wav')
            app.speed_view.options.format_combo.set('WAV')
            click(app.speed_view.on_process)
            assert abs(probe(saved / 'faster.wav')['duration_ms'] - 3200) < 100

            # ---- Convert ----
            app.select_format_view()
            app.format_view.set_file(str(MediaTest.clip))
            app.format_view.format_combo.set('M4A')
            save_as.append('soundtrack.m4a')
            click(app.format_view.on_process)
            assert probe(saved / 'soundtrack.m4a')['codec_name'] == 'aac'

            # ---- Merge ----
            app.select_merger_view()
            m = app.merger_view
            m.selected_files = [str(MediaTest.audio), str(MediaTest.clip)]
            m.update_file_list_display()

            def merge_locked():
                for w in (m.merge_btn, m.add_btn, m.clear_btn):
                    assert w.cget('state') == 'disabled', w
                for r in m.file_list_frame.winfo_children():
                    for w in r.winfo_children():
                        if isinstance(w, type(m.add_btn)):
                            assert w.cget('state') == 'disabled', w
            save_as.append('both.mp3')
            click(m.on_process, merge_locked)
            assert abs(probe(saved / 'both.mp3')['duration_ms'] - 6000) < 150
            assert m.add_btn.cget('state') == 'normal' and m.clear_btn.cget('state') == 'normal'

            # Reorder and crossfade
            m.move_file(1, -1)
            assert m.selected_files == [str(MediaTest.clip), str(MediaTest.audio)]
            m.move_file(0, -1)                       # already first: no change
            assert m.selected_files[0] == str(MediaTest.clip)
            m.join_combo.set('Crossfade'); m.join_changed()
            m.join_seconds.delete(0, 'end'); m.join_seconds.insert(0, 'x')
            m.on_process()
            assert errors and 'seconds' in errors[-1]; errors.clear()
            m.join_seconds.delete(0, 'end'); m.join_seconds.insert(0, '0.5')
            save_as.append('xfade.wav')
            m.options.format_combo.set('WAV'); m.options._sync()
            click(m.on_process)
            assert abs(probe(saved / 'xfade.wav')['duration_ms'] - 5500) < 100

            # ---- Batch ----
            app.show('batch')
            b = app.batch_view
            broken = root / 'broken.mp3'
            broken.write_bytes(b'not audio')
            b.files = [str(MediaTest.audio), str(broken), str(MediaTest.clip)]
            b.output_folder = str(saved / 'batch')
            b.effects.gain.set(-6, notify=True)
            b.options.format_combo.set('MP3'); b.options._sync()
            total = len(done)
            b.on_process()
            wait(lambda: not b.busy)
            outs = sorted(p.name for p in (saved / 'batch').iterdir())
            assert outs == ['clip_edited.mp3', 'tone_edited.mp3'], outs
            assert 'failed' in b.status_label.cget('text'), b.status_label.cget('text')
            errors.clear()   # the warning about the broken file

            # ---- Tags & cover ----
            app.show('tags')
            tv = app.tags_view
            tagged = saved / 'trim result.mp3'
            tv.set_file(str(tagged))
            tv.entries['title'].delete(0, 'end'); tv.entries['title'].insert(0, 'My song')
            tv.entries['artist'].insert(0, 'Me')
            tv.save_tags()
            from trimtofit.core.tags import read_cover, read_tags
            got = read_tags(tagged)
            assert got['title'] == 'My song' and got['artist'] == 'Me', got
            from PIL import Image
            pic = root / 'pic.png'
            Image.new('RGB', (32, 32), 'green').save(pic)
            tv.apply_cover(str(pic))
            assert read_cover(tagged)[1] == 'image/png' and tv.cover_image is not None
            tv.apply_cover(None)
            assert read_cover(tagged) is None
            assert abs(probe(tagged)['duration_ms'] - 750) < 80   # audio untouched

            # ---- Record (fake microphone, nothing is recorded) ----
            from test_tags_recorder import FakeStream
            app.show('record')
            r = app.record_view
            r.recorder.stream_factory = FakeStream
            r.devices = [(0, 'Test microphone')]
            r.device_combo.configure(values=['Test microphone']); r.device_combo.set('Test microphone')
            r.toggle()
            assert r.recorder.recording and r.save_btn.cget('state') == 'disabled'
            stop_at = time.monotonic() + .8
            wait(lambda: time.monotonic() > stop_at)
            r.toggle()
            assert r.take and Path(r.take).exists()
            take_ms = probe(r.take)['duration_ms']
            assert take_ms > 500, take_ms
            save_as.append('voice.mp3')
            click(r.save)
            assert abs(probe(saved / 'voice.mp3')['duration_ms'] - take_ms) < 80
            r.to_editor()
            assert app.current == 'trim'
            wait(lambda: app.trim_view.duration)
            assert abs(app.trim_view.duration - take_ms) < 30

            # ---- YouTube (local HTTP stand-in) ----
            app.select_downloader_view()
            d = app.dl_view
            d.url_entry.insert(0, URL)
            with patch('tkinter.filedialog.askdirectory', return_value=str(root / 'downloads')), \
                    patch('trimtofit.core.youtube.canonical_url',
                          return_value=f'http://127.0.0.1:{server.server_port}/clip.mp4'):
                click(d.on_download)
                d.choice.set("Video + audio (MP4 preferred)")
                d.options._sync()
                assert d.options.quality_combo.cget('state') == 'disabled'
                click(d.on_download)
            assert len(list((root / 'downloads').iterdir())) == 2

            # ---- Error recovery ----
            app.select_format_view()
            app.format_view.set_file(str(MediaTest.silent))
            save_as.append('silent.mp3')
            app.format_view.on_process()
            wait(lambda: errors)
            assert len(errors) == 1 and 'No audio track' in errors[0], errors
            assert app.format_view.process_btn.cget('state') == 'normal'
            errors.clear()

            # ---- Help: tips, F1, help window, tour ----
            from trimtofit.gui.help import HelpWindow, TOPICS
            from trimtofit.gui import help_text
            from trimtofit.utils import settings

            def with_tip(w):
                return sum(hasattr(c, '_trimtofit_tip') for c in [w]) + sum(
                    with_tip(c) for c in w.winfo_children())
            assert with_tip(app) >= 100, with_tip(app)
            for key in help_text.SCREENS:                  # every screen has a header and info
                view = app.views[key]
                assert view.help_key == key and hasattr(view, 'info_btn'), key
            tipper = app.trim_view.silence_btn._trimtofit_tip
            tipper.show(); app.update()
            assert tipper._win is not None and 'quiet' in tipper.text
            tipper.hide(); assert tipper._win is None

            class F1:
                keysym, state = 'F1', 0
            app.show('merge')
            assert app.on_key(F1()) == 'break'
            hw = app.help_window
            assert isinstance(hw, HelpWindow) and hw.current == 'Merge'
            for topic in TOPICS:
                hw.show(topic)
                body = hw.text.get('1.0', 'end')
                assert len(body) > 80, topic
            assert '1.3' in body or 'TrimToFit' in body          # About
            app.open_help('trim'); assert hw.current == 'Trim'
            hw.destroy()

            settings.set('tour_done', False)
            app.start_tour()
            tour = app.tour
            highlighted = 0
            for i in range(len(help_text.TOUR)):
                app.update()
                assert tour.active and tour.index == i
                screen, path, *_ = help_text.TOUR[i]
                if path:
                    assert tour.frame, f'step {i} has no highlight'
                    highlighted += 1
                assert app.on_key(Key('space')) is None      # editor keys are off during the tour
                tour.next()
            assert not tour.active and highlighted == len(help_text.TOUR) - 1
            assert settings.get('tour_done') is True
            app.start_tour(); app.tour.next(); app.tour.back(); assert app.tour.index == 0
            app.tour.finish()

            # ---- Setup check and Repair (downloads replaced by a fake) ----
            from trimtofit.gui.setup_dialog import SetupDialog
            from trimtofit.utils import deps
            installed = []

            def fake_install(name, progress=None, cancel=None, **kw):
                for i in range(1, 5):
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    progress(i / 4, f'Downloading {name}... {i}/4')
                    time.sleep(.05)
                installed.append(name)

            def dialogs():
                return [w for w in app.winfo_children() if isinstance(w, SetupDialog)]

            state = {'ffmpeg': 'broken', 'deno': 'missing'}
            with patch.object(deps, 'check', lambda: dict(state)), \
                    patch.object(deps, 'install', fake_install):
                app.run_setup_check()
                wait(lambda: dialogs())
                dlg = dialogs()[0]
                assert set(dlg.checks) == {'ffmpeg', 'deno'}
                assert dlg.checks['ffmpeg'][1].cget('state') == 'disabled'   # required
                dlg.checks['deno'][0].set(False)                              # optional, untick
                dlg.install()
                wait(lambda: not dialogs())
                assert installed == ['ffmpeg'], installed

                # Optional-only problems do not interrupt startup
                state.update(ffmpeg='ok')
                app.run_setup_check()
                for _ in range(20):
                    app.update(); time.sleep(.02)
                assert not dialogs()

                # Cancelling an install keeps the dialog open with "Try again"
                app.run_setup_check(['deno'])
                wait(lambda: dialogs())
                dlg = dialogs()[0]
                dlg.install()
                dlg.cancel()
                wait(lambda: dlg.install_btn.cget('text') == 'Try again')
                dlg.later()
                wait(lambda: not dialogs())

            # YouTube banner shows only when no JavaScript runtime exists
            with patch('trimtofit.utils.system_utils.find_tool', lambda name: None):
                app.dl_view.refresh_runtime_banner()
                assert app.dl_view.banner.winfo_manager() == 'grid'
            app.dl_view.refresh_runtime_banner()
            assert app.dl_view.banner.winfo_manager() == ''
            assert not errors, errors
            print('All eight screens passed: waveform editing, undo and shortcuts, effects, find '
                  'silence, split/export, merge reorder and crossfade, batch, tags and cover, '
                  'recording, downloads, setup check and error recovery.')
    finally:
        server.shutdown()
        server.server_close()
        t.join()
        app.destroy()
        MediaTest.tearDownClass()


if __name__ == '__main__':
    main()
