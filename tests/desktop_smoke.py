"""GUI exercise. Run on a machine with a display and dependencies installed."""
import os
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import AudioTrimmerApp
from test_media import MediaTest, URL
from trimtofit.core.audio_processor import probe
import http.server
import threading
from functools import partial


def main():
    MediaTest.setUpClass()
    root = MediaTest.root
    app = AudioTrimmerApp()
    errors, done = [], []
    app.report_callback_exception = lambda typ, value, tb: errors.append(str(value))
    def wait(test):
        stop = time.monotonic() + 30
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
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0),
        partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
    t = threading.Thread(target=server.serve_forever,daemon=True)
    t.start()
    try:
        with patch('tkinter.messagebox.showinfo', lambda title, msg: done.append(msg)), \
             patch('tkinter.messagebox.showerror', lambda title, msg: errors.append(msg)), \
             patch('tkinter.messagebox.showwarning', lambda title, msg: errors.append(msg)), \
             patch('trimtofit.gui.views.open_utils_safe',lambda path: done.append(path)):
            app.update()
            v=app.trim_view
            v.selected_file_path = str(MediaTest.audio)
            end = v.range_rows[0]['end']
            end.ss_spin.set_val(1)
            end.ms_spin.set_val(250)
            assert v.get_ranges_in_ms() == [(0, 1250)], v.get_ranges_in_ms()
            end.hh_spin.set_val(99)
            assert end.get_milliseconds() == 99 * 3600000 + 1250
            end.hh_spin.set_val(0)
            end.ms_spin.entry.delete(0, 'end')
            end.ms_spin.entry.insert(0, '5000')  # typed, not yet validated
            assert end.ms_spin.get() == 999
            end.ms_spin.set_val(250)

            def trim_locked():
                row = v.range_rows[0]
                for w in (v.save_btn, v.add_btn, v.keep_radio, v.remove_radio, row['remove'],
                          row['start'].ss_spin.entry, row['end'].ms_spin.add_button):
                    assert w.cget('state') == 'disabled', w
            click(v.on_preview, trim_locked)
            assert abs(probe(done[-1])['duration_ms'] - 2750) < 50, probe(done[-1])['duration_ms']
            assert v.range_rows[0]['end'].ms_spin.entry.cget('state') == 'normal'
            click(v.on_save)
            app.select_speed_view()
            app.speed_view.selected_file_path = str(MediaTest.audio)
            app.speed_view.speed_var.set(1.25)
            click(app.speed_view.on_process)
            app.select_format_view()
            app.format_view.selected_file_path = str(MediaTest.clip)
            app.format_view.format_combo.set('m4a')
            click(app.format_view.on_process)
            app.select_merger_view()
            m = app.merger_view
            m.selected_files=[str(MediaTest.audio),str(MediaTest.clip)]
            m.update_file_list_display()

            def merge_locked():
                for w in (m.merge_btn, m.add_btn, m.clear_btn):
                    assert w.cget('state') == 'disabled', w
                for row in m.file_list_frame.winfo_children():
                    for w in row.winfo_children():
                        if hasattr(w, 'cget') and isinstance(w, type(m.add_btn)):
                            assert w.cget('state') == 'disabled', w
            click(m.on_process, merge_locked)
            assert m.add_btn.cget('state') == 'normal' and m.clear_btn.cget('state') == 'normal'
            app.select_downloader_view()
            v=app.dl_view
            v.url_entry.insert(0,URL)
            with patch('tkinter.filedialog.askdirectory',return_value=str(root/'downloads')), \
                    patch('trimtofit.core.youtube.canonical_url',
                          return_value=f'http://127.0.0.1:{server.server_port}/clip.mp4'):
                click(v.on_download)
                v.choice.set("Video + audio (MP4 preferred)")
                click(v.on_download)
            assert len(list((root/'downloads').iterdir())) == 2
            app.select_format_view()
            app.format_view.selected_file_path=str(MediaTest.silent)
            app.format_view.on_process()
            wait(lambda: errors)
            assert len(errors)==1 and 'No audio track' in errors[0], errors
            assert app.format_view.process_btn.cget('state')=='normal'
            print('All five views, preview, video and audio downloads, and error recovery passed.')
    finally:
        server.shutdown()
        server.server_close()
        t.join()
        app.destroy()
        MediaTest.tearDownClass()


if __name__ == '__main__':
    main()
