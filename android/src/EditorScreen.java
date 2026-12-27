package app.trimtofit;

import android.app.AlertDialog;
import android.app.Dialog;
import android.media.MediaPlayer;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** The editor: a big waveform, one transport row, two summary rows, Preview and Save. */
final class EditorScreen extends Screen implements WaveformView.Listener {
    private File source;
    private String sourceName;
    private WaveformView wave;
    private LinearLayout bar, contextStrip, emptyBox, controls, sheetRows, selectionsRow, effectsRow, bottom;
    private TextView timeLabel, hint;
    private ImageButton play, undoBtn, redoBtn;
    private boolean keep;
    private final EffectsSheet effects = new EffectsSheet();
    private final SaveSheet.Choice choice = new SaveSheet.Choice();
    private final List<List<long[]>> history = new ArrayList<>();
    private int historyPos = -1;
    private MediaPlayer player;
    private long playEnd = -1;
    private final Handler ticker = new Handler(Looper.getMainLooper());
    private String lastJob;
    private File lastMedia;
    private Dialog selectionsSheet;

    EditorScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout root = ui.column();
        bar = ui.topBar("Edit", "Choose a file to start", a::back,
                ui.icon("more", "More tools", this::moreMenu));
        root.addView(bar);

        ScrollView scroll = new ScrollView(a);
        scroll.setFillViewport(true);
        LinearLayout body = ui.column();
        body.setPadding(ui.dp(Ui.MARGIN), ui.dp(4), ui.dp(Ui.MARGIN), ui.dp(16));
        scroll.addView(body);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        wave = new WaveformView(a, ui);
        wave.setListener(this);
        wave.setBackground(ui.box(0xff17181a, 16));
        wave.setClipToOutline(true);
        int h = Math.max(ui.dp(190), (int) (a.getResources().getDisplayMetrics().heightPixels * .24));
        body.addView(wave, new LinearLayout.LayoutParams(-1, h));

        // empty state
        emptyBox = ui.column();
        emptyBox.setGravity(Gravity.CENTER_HORIZONTAL);
        TextView emptyText = ui.caption("Open a song, voice note or video. Its waveform appears above.");
        emptyText.setGravity(Gravity.CENTER);
        emptyBox.addView(emptyText);
        Button openBtn = ui.primary("Open a file", this::open);
        ui.add(emptyBox, openBtn, 14);
        ui.add(body, emptyBox, Ui.GAP);

        // controls (shown once a file is open)
        controls = ui.column();
        timeLabel = ui.text("0:00.0 / 0:00.0", 15, Ui.MUTED, false);
        timeLabel.setGravity(Gravity.CENTER);
        ui.add(controls, timeLabel, 12);
        LinearLayout transport = ui.row();
        transport.setGravity(Gravity.CENTER);
        undoBtn = ui.icon("undo", "Undo", this::undo);
        redoBtn = ui.icon("redo", "Redo", this::redo);
        play = ui.roundPlay(this::togglePlay);
        transport.addView(undoBtn);
        LinearLayout.LayoutParams pp = new LinearLayout.LayoutParams(ui.dp(64), ui.dp(64));
        pp.leftMargin = pp.rightMargin = ui.dp(36);
        transport.addView(play, pp);
        transport.addView(redoBtn);
        ui.add(controls, transport, 6);

        contextStrip = ui.row();
        contextStrip.setGravity(Gravity.CENTER);
        hint = ui.caption("Drag on the waveform to select a part");
        hint.setGravity(Gravity.CENTER);
        ui.add(controls, hint, 14);
        ui.add(controls, contextStrip, 10);

        ui.add(controls, ui.segmented(new String[]{"Cut out selected", "Keep selected"}, 0, i -> {
            keep = i == 1;
            wave.setKeepMode(keep);
        }), 18);

        sheetRows = ui.row();
        selectionsRow = tile("Selections", "None", this::openSelections);
        effectsRow = tile("Effects", "None", () -> effects.open(a, this::effectsChanged));
        ui.cell(sheetRows, selectionsRow, 1);
        ui.cell(sheetRows, effectsRow, 1);
        ui.add(controls, sheetRows, 14);
        ui.add(body, controls, 0);

        bottom = ui.row();
        bottom.setPadding(ui.dp(Ui.MARGIN), ui.dp(10), ui.dp(Ui.MARGIN), ui.dp(14));
        ui.cell(bottom, ui.secondary("Preview", this::preview), 1);
        ui.cell(bottom, ui.primary("Save", this::save), 1.4f);
        root.addView(bottom);

        showLoaded(false);
        resetHistory();
        return root;
    }

    /** Compact summary tile: name above, value below, tap to open its sheet. */
    private LinearLayout tile(String title, String value, Runnable open) {
        LinearLayout t = ui.column();
        t.setBackground(ui.pressable(Ui.SURFACE, 14));
        t.setPadding(ui.dp(16), ui.dp(12), ui.dp(12), ui.dp(12));
        t.setMinimumHeight(ui.dp(64));
        LinearLayout top = ui.row();
        TextView name = ui.oneLine(ui.text(title, 15, Ui.TEXT, true));
        name.setTag("title");
        top.addView(name, new LinearLayout.LayoutParams(0, -2, 1));
        ImageView chev = new ImageView(a);
        chev.setImageDrawable(new Icons("chevron", Ui.MUTED, ui.dp(16)));
        top.addView(chev, new LinearLayout.LayoutParams(ui.dp(18), ui.dp(18)));
        t.addView(top);
        TextView v = ui.oneLine(ui.caption(value));
        v.setTag("value");
        t.addView(v);
        t.setOnClickListener(x -> open.run());
        return t;
    }

    private static void setTile(LinearLayout tile, String value) {
        TextView v = tile.findViewWithTag("value");
        if (v != null) v.setText(value);
    }

    private void showLoaded(boolean loaded) {
        emptyBox.setVisibility(loaded ? View.GONE : View.VISIBLE);
        controls.setVisibility(loaded ? View.VISIBLE : View.GONE);
        bottom.setVisibility(loaded ? View.VISIBLE : View.GONE);
    }

    @Override View target(String name) {
        switch (name) {
            case "wave": return wave;
            case "sheets": return sheetRows.isShown() ? sheetRows : emptyBox;
            case "save": return bottom.isShown() ? bottom : emptyBox;
            default: return null;
        }
    }

    @Override void busy(boolean on) {
        if (wave == null) return;
        wave.setEditing(!on);
        bottom.setAlpha(on ? .5f : 1);
        for (int i = 0; i < bottom.getChildCount(); i++) bottom.getChildAt(i).setEnabled(!on);
        selectionsRow.setEnabled(!on);
        effectsRow.setEnabled(!on);
        if (!on) updateHistoryButtons();
    }

    // ------------------------------------------------------------- file
    private void open() { a.pick(false, list -> openPicked(list.get(0))); }

    void openPicked(MainActivity.Picked picked) {
        view();
        a.importFile(picked, file -> {
            stopPlayback();
            source = file;
            sourceName = picked.name;
            String stem = picked.name.contains(".") ? picked.name.substring(0, picked.name.lastIndexOf('.')) : picked.name;
            choice.name = stem + "_edited";
            Ui.setTitle(bar, picked.name);
            Ui.setSubtitle(bar, "Reading the waveform…");
            wave.ranges.clear();
            wave.select(null);
            wave.clear("Reading the waveform…");
            refresh();
            resetHistory();
            lastJob = null;
            try {
                a.run("Reading the waveform…", new JSONObject().put("mode", "peaks"), single(file), r -> {
                    wave.load(r.peaks, r.durationMs);
                    Ui.setSubtitle(bar, Ui.time(r.durationMs));
                    showLoaded(true);
                    updateTime();
                });
            } catch (Exception e) { a.error(e); }
        });
    }

    // ------------------------------------------------------------- overflow menu
    private void moreMenu() {
        View anchor = bar.getChildAt(bar.getChildCount() - 1);
        PopupMenu menu = new PopupMenu(a, anchor);
        String[] items = {"Open another file", "Find silence", "Split evenly", "Export parts", "Clear selections", "Help"};
        for (int i = 0; i < items.length; i++) menu.getMenu().add(0, i, i, items[i]);
        menu.setOnMenuItemClickListener(item -> {
            switch (item.getItemId()) {
                case 0: open(); break;
                case 1: findSilence(); break;
                case 2: splitEvenly(); break;
                case 3: exportParts(); break;
                case 4: clearAll(); break;
                default: a.showHelp("trim");
            }
            return true;
        });
        menu.show();
    }

    // ------------------------------------------------------------- selections
    @Override public void changed(boolean finished) {
        refresh();
        if (finished) record();
    }

    @Override public void seek(long ms) {
        if (player != null && player.isPlaying()) {
            player.seekTo(ms, MediaPlayer.SEEK_CLOSEST);
            playEnd = -1;
        }
        updateTime();
    }

    @Override public void selected(long[] range) { refresh(); }

    /** Update the context strip and the Selections summary. */
    private void refresh() {
        if (contextStrip == null) return;
        int n = wave.ranges.size();
        setTile(selectionsRow, n == 0 ? "None" : n == 1 ? "1 part" : n + " parts");
        contextStrip.removeAllViews();
        long[] r = wave.selected;
        if (r != null && wave.ranges.contains(r)) {
            hint.setText(String.format(Locale.US, "%s → %s  ·  %s", Ui.shortTime(r[0]), Ui.shortTime(r[1]),
                    Ui.length(r[1] - r[0])));
            ui.cell(contextStrip, ui.iconText("play", "Play", false, () -> playRange(r)), 1);
            ui.cell(contextStrip, ui.iconText("edit", "Times", false, () -> editRange(r)), 1);
            ui.cell(contextStrip, ui.iconText("trash", "Delete", false, () -> deleteRange(r)), 1);
            contextStrip.setVisibility(View.VISIBLE);
        } else {
            hint.setText(n == 0 ? "Drag on the waveform to select a part"
                    : "Tap a selection to adjust it  ·  drag its dots to resize");
            contextStrip.setVisibility(View.GONE);
        }
        if (selectionsSheet != null && selectionsSheet.isShowing()) fillSelections();
    }

    private void deleteRange(long[] r) {
        wave.ranges.remove(r);
        if (wave.selected == r) wave.select(null);
        wave.invalidate();
        changed(true);
    }

    private LinearLayout selectionsList;

    private void openSelections() {
        LinearLayout body = ui.column();
        selectionsList = ui.column();
        body.addView(selectionsList);
        fillSelections();
        ui.add(body, ui.iconText("plus", "Add at playhead", false, () -> { addRange(); fillSelections(); }), 16);
        selectionsSheet = ui.sheet("Selections", body, null, null);
        selectionsSheet.show();
    }

    private void fillSelections() {
        selectionsList.removeAllViews();
        if (wave.ranges.isEmpty()) {
            selectionsList.addView(ui.caption("No selections yet. Drag on the waveform, or add one at the playhead."));
            return;
        }
        for (int i = 0; i < wave.ranges.size(); i++) {
            long[] r = wave.ranges.get(i);
            LinearLayout row = ui.row();
            row.setBackground(ui.pressable(r == wave.selected ? Ui.RAISED : Ui.SURFACE, 12));
            row.setPadding(ui.dp(12), ui.dp(4), 0, ui.dp(4));
            LinearLayout texts = ui.column();
            texts.addView(ui.oneLine(ui.body(Ui.shortTime(r[0]) + "  →  " + Ui.shortTime(r[1]))));
            texts.addView(ui.caption("#" + (i + 1) + "  ·  " + Ui.length(r[1] - r[0])));
            row.addView(texts, new LinearLayout.LayoutParams(0, -2, 1));
            row.addView(ui.icon("play", "Play this selection", () -> playRange(r)));
            ImageButton more = ui.icon("more", "Options", () -> {});
            more.setOnClickListener(v -> selectionMenu(v, r));
            row.addView(more);
            row.setOnClickListener(v -> { wave.select(r); fillSelections(); });
            ui.add(selectionsList, row, i == 0 ? 0 : 6);
        }
    }

    private void selectionMenu(View anchor, long[] r) {
        PopupMenu menu = new PopupMenu(a, anchor);
        String[] items = {"Edit times", "Start at playhead", "End at playhead", "Delete"};
        for (int i = 0; i < items.length; i++) menu.getMenu().add(0, i, i, items[i]);
        menu.setOnMenuItemClickListener(item -> {
            switch (item.getItemId()) {
                case 0: editRange(r); break;
                case 1: setEdge(r, 0, position()); break;
                case 2: setEdge(r, 1, position()); break;
                default: deleteRange(r);
            }
            return true;
        });
        menu.show();
    }

    private void setEdge(long[] r, int side, long ms) {
        r[side] = Math.min(ms, wave.duration());
        if (r[0] > r[1]) { long t = r[0]; r[0] = r[1]; r[1] = t; }
        wave.sort();
        wave.invalidate();
        changed(true);
    }

    private void editRange(long[] r) {
        wave.select(r);
        LinearLayout box = ui.column();
        box.setPadding(ui.dp(22), ui.dp(8), ui.dp(22), 0);
        EditText start = ui.input("Start, e.g. 1:02.250", InputType.TYPE_CLASS_TEXT);
        EditText end = ui.input("End", InputType.TYPE_CLASS_TEXT);
        start.setText(Ui.time(r[0]));
        end.setText(Ui.time(r[1]));
        box.addView(ui.caption("Start"));
        ui.add(box, start, 6);
        ui.add(box, ui.caption("End"), 14);
        ui.add(box, end, 6);
        new AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Selection times").setView(box)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("OK", (d, w) -> {
                    long s = Ui.parseTime(start.getText().toString()), e = Ui.parseTime(end.getText().toString());
                    if (s < 0 || e < 0 || e <= s) { a.toast("Use times like 1:02.250, with the end after the start."); return; }
                    r[0] = s;
                    r[1] = Math.min(e, wave.duration());
                    wave.sort();
                    wave.invalidate();
                    changed(true);
                }).show();
    }

    private void addRange() {
        if (!wave.loaded()) return;
        long start = Math.min(position(), Math.max(0, wave.duration() - 1000));
        long[] r = {start, Math.min(wave.duration(), start + 5000)};
        wave.ranges.add(r);
        wave.sort();
        wave.select(r);
        changed(true);
    }

    private void clearAll() {
        if (wave.ranges.isEmpty()) return;
        wave.ranges.clear();
        wave.select(null);
        changed(true);
        wave.invalidate();
    }

    private void findSilence() {
        if (!wave.loaded()) { a.toast("Open a file first."); return; }
        LinearLayout box = ui.column();
        box.addView(ui.caption("Each quiet stretch becomes a selection. With 'Cut out selected' the pauses are removed when you save."));
        TextView t1 = ui.body(""), t2 = ui.body(""), t3 = ui.body("");
        SeekBar level = bar(box, t1, 50, 30, v -> "Quieter than " + (v - 70) + " dB");
        SeekBar length = bar(box, t2, 48, 4, v -> String.format(Locale.US, "Longer than %.1f s", .2 + v * .1));
        SeekBar pad = bar(box, t3, 10, 2, v -> String.format(Locale.US, "Keep %.2f s at the edges", v * .05));
        Dialog[] sheet = new Dialog[1];
        ui.add(box, ui.primary("Find silence", () -> {
            sheet[0].dismiss();
            try {
                JSONObject job = new JSONObject().put("mode", "silence")
                        .put("threshold", level.getProgress() - 70)
                        .put("min_ms", Math.round((.2 + length.getProgress() * .1) * 1000))
                        .put("pad_ms", pad.getProgress() * 50);
                a.run("Looking for silence…", job, single(source), r -> {
                    JSONArray found = r.json.optJSONArray("ranges");
                    if (found == null || found.length() == 0) {
                        a.toast("No silence found. Try a higher level or a shorter length.");
                        return;
                    }
                    for (int i = 0; i < found.length(); i++) {
                        JSONArray p = found.optJSONArray(i);
                        wave.ranges.add(new long[]{p.optLong(0), p.optLong(1)});
                    }
                    wave.sort();
                    wave.invalidate();
                    changed(true);
                    a.toast("Found " + found.length() + " silent parts");
                });
            } catch (Exception e) { a.error(e); }
        }), Ui.GAP);
        sheet[0] = ui.sheet("Find silence", box, null, null);
        sheet[0].show();
    }

    private SeekBar bar(LinearLayout box, TextView label, int max, int value, Ui.Format text) {
        ui.add(box, label, 16);
        SeekBar s = ui.seek(max, value);
        label.setText(text.text(value));
        s.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar b, int v, boolean u) { label.setText(text.text(v)); }
            public void onStartTrackingTouch(SeekBar b) {}
            public void onStopTrackingTouch(SeekBar b) {}
        });
        ui.add(box, s, 2);
        return s;
    }

    private void splitEvenly() {
        if (!wave.loaded()) { a.toast("Open a file first."); return; }
        LinearLayout box = ui.column();
        box.addView(ui.caption("Divide the whole file into equal parts. Then use Export parts to save each one."));
        int[] parts = {3};
        LinearLayout stepper = ui.stepper(3, 1, 2, 100, v -> (int) v + " parts", v -> parts[0] = (int) v);
        stepper.setGravity(Gravity.CENTER);
        ui.add(box, stepper, 16);
        Dialog[] sheet = new Dialog[1];
        ui.add(box, ui.primary("Split", () -> {
            sheet[0].dismiss();
            int n = parts[0];
            wave.ranges.clear();
            long total = wave.duration();
            for (int i = 0; i < n; i++) wave.ranges.add(new long[]{total * i / n, total * (i + 1) / n});
            wave.select(null);
            wave.invalidate();
            changed(true);
            a.toast("Made " + n + " parts. Use ⋮ › Export parts to save them.");
        }), Ui.GAP);
        sheet[0] = ui.sheet("Split evenly", box, null, null);
        sheet[0].show();
    }

    private void exportParts() {
        if (source == null) { a.toast("Open a file first."); return; }
        if (wave.ranges.isEmpty()) { a.toast("Add selections first. Each one is saved as its own file."); return; }
        a.pickFolder(tree -> {
            try {
                JSONObject job = new JSONObject().put("mode", "parts").put("title", sourceName)
                        .put("ranges", rangesJson()).put("format", choice.ext(true, sourceName));
                if (choice.bitrate() > 0) job.put("bitrate", choice.bitrate());
                if (effects.active()) job.put("effects", effects.toJson());
                a.run("Exporting " + wave.ranges.size() + " parts…", job, single(source),
                        r -> a.saveAll(r.parts, tree));
            } catch (Exception e) { a.error(e); }
        });
    }

    // ------------------------------------------------------------- undo
    private List<long[]> snapshot() {
        List<long[]> copy = new ArrayList<>();
        for (long[] r : wave.ranges) copy.add(new long[]{r[0], r[1]});
        return copy;
    }

    private static boolean same(List<long[]> x, List<long[]> y) {
        if (x.size() != y.size()) return false;
        for (int i = 0; i < x.size(); i++) if (x.get(i)[0] != y.get(i)[0] || x.get(i)[1] != y.get(i)[1]) return false;
        return true;
    }

    private void record() {
        List<long[]> snap = snapshot();
        if (historyPos >= 0 && same(snap, history.get(historyPos))) return;
        while (history.size() > historyPos + 1) history.remove(history.size() - 1);
        history.add(snap);
        historyPos = history.size() - 1;
        updateHistoryButtons();
    }

    private void resetHistory() {
        history.clear();
        history.add(snapshot());
        historyPos = 0;
        updateHistoryButtons();
    }

    private void restore(List<long[]> snap) {
        wave.ranges.clear();
        for (long[] r : snap) wave.ranges.add(new long[]{r[0], r[1]});
        wave.select(null);
        wave.invalidate();
        refresh();
        updateHistoryButtons();
    }

    private void undo() { if (historyPos > 0) restore(history.get(--historyPos)); }

    private void redo() { if (historyPos < history.size() - 1) restore(history.get(++historyPos)); }

    private void updateHistoryButtons() {
        if (undoBtn == null) return;
        undoBtn.setEnabled(historyPos > 0);
        redoBtn.setEnabled(historyPos < history.size() - 1);
        undoBtn.setAlpha(undoBtn.isEnabled() ? 1 : .3f);
        redoBtn.setAlpha(redoBtn.isEnabled() ? 1 : .3f);
    }

    // ------------------------------------------------------------- effects + render
    private void effectsChanged() {
        int n = effects.summary().size();
        setTile(effectsRow, n == 0 ? "None" : n + " on: " + String.join(", ", effects.summary()));
    }

    private JSONArray rangesJson() {
        JSONArray list = new JSONArray();
        for (long[] r : wave.ranges) if (r[1] > r[0]) list.put(new JSONArray().put(r[0]).put(r[1]));
        return list;
    }

    private void preview() { render(rendered -> a.showResult(true)); }

    private void save() {
        if (!check()) return;
        SaveSheet.open(a, choice, true, true, sourceName, (c, share) -> render(file -> {
            String name = c.name + "." + c.ext(true, sourceName);
            a.showResult(false);
            if (share) a.share(file, name); else a.save(file, name);
        }));
    }

    private boolean check() {
        if (source == null) { a.toast("Open a file first."); return false; }
        JSONArray ranges = rangesJson();
        if (ranges.length() == 0 && !effects.active()) { a.toast("Select a part or turn on an effect first."); return false; }
        if (ranges.length() == 0 && keep) { a.toast("'Keep selected' needs a selection."); return false; }
        return true;
    }

    interface Rendered { void done(File file); }

    /** Make the result with the current choices (reused when nothing changed). */
    private void render(Rendered then) {
        if (!check()) return;
        try {
            JSONArray ranges = rangesJson();
            JSONObject job = new JSONObject().put("mode", "trim").put("title", sourceName)
                    .put("ranges", ranges).put("keep", keep)
                    .put("suffix", ranges.length() > 0 ? "_trimmed" : "_edited")
                    .put("format", choice.ext(true, sourceName));
            if (choice.bitrate() > 0) job.put("bitrate", choice.bitrate());
            if (effects.active()) job.put("effects", effects.toJson());
            String signature = job.toString();
            if (signature.equals(lastJob) && lastMedia != null && ResultStore.readable(lastMedia)) {
                a.output = lastMedia;
                then.done(lastMedia);
                return;
            }
            a.run(ranges.length() > 0 ? "Cutting…" : "Applying effects…", job, single(source), r -> {
                lastJob = signature;
                lastMedia = r.media;
                then.done(r.media);
            });
        } catch (Exception e) { a.error(e); }
    }

    private static List<Object> single(File f) {
        List<Object> list = new ArrayList<>();
        list.add(f);
        return list;
    }

    // ------------------------------------------------------------- playback
    private long position() { return player != null ? player.getCurrentPosition() : wave.playhead(); }

    private void ensurePlayer() throws Exception {
        if (player != null) return;
        player = new MediaPlayer();
        player.setDataSource(source.getAbsolutePath());
        player.setOnCompletionListener(mp -> { wave.setPlayhead(wave.duration(), false); pause(); });
        player.prepare();
    }

    private void setPlayIcon(boolean playing) {
        play.setImageDrawable(new Icons(playing ? "pause" : "play", 0xffffffff, ui.dp(28)));
    }

    private void togglePlay() {
        if (source == null || !wave.loaded()) return;
        if (player != null && player.isPlaying()) { pause(); return; }
        try {
            a.stopPlayback();
            ensurePlayer();
            long from = wave.playhead() >= wave.duration() - 20 ? 0 : wave.playhead();
            player.seekTo(from, MediaPlayer.SEEK_CLOSEST);
            playEnd = -1;
            player.start();
            setPlayIcon(true);
            tick();
        } catch (Exception e) { a.error(e); }
    }

    private void playRange(long[] r) {
        if (source == null) return;
        try {
            a.stopPlayback();
            ensurePlayer();
            wave.select(r);
            player.seekTo(r[0], MediaPlayer.SEEK_CLOSEST);
            playEnd = r[1];
            player.start();
            setPlayIcon(true);
            tick();
        } catch (Exception e) { a.error(e); }
    }

    private void pause() {
        if (player != null && player.isPlaying()) player.pause();
        if (player != null) wave.setPlayhead(player.getCurrentPosition(), false);
        setPlayIcon(false);
        ticker.removeCallbacksAndMessages(null);
        updateTime();
    }

    private void tick() {
        ticker.removeCallbacksAndMessages(null);
        ticker.post(new Runnable() {
            @Override public void run() {
                if (player == null || !player.isPlaying()) return;
                long pos = player.getCurrentPosition();
                if (playEnd > 0 && pos >= playEnd) {
                    pause();
                    wave.setPlayhead(playEnd, false);
                    return;
                }
                wave.setPlayhead(pos, true);
                updateTime();
                ticker.postDelayed(this, 40);
            }
        });
    }

    private void updateTime() {
        timeLabel.setText(Ui.shortTime(position()) + "  /  " + Ui.shortTime(wave.loaded() ? wave.duration() : 0));
    }

    @Override void stopPlayback() {
        ticker.removeCallbacksAndMessages(null);
        if (player != null) {
            try { if (player.isPlaying()) wave.setPlayhead(player.getCurrentPosition(), false); }
            catch (IllegalStateException ignored) {}
            player.release();
            player = null;
        }
        if (play != null) setPlayIcon(false);
    }
}
