package app.trimtofit;

import android.app.AlertDialog;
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

/** The waveform editor: select parts, add effects, preview and save. */
final class TrimScreen extends Screen implements WaveformView.Listener {
    private File source;
    private String sourceName;
    private WaveformView wave;
    private TextView fileName, timeLabel, effectsLabel;
    private LinearLayout rangeList;
    private RadioButton removeMode, keepMode;
    private Button openBtn, playBtn, addBtn, silenceBtn, splitBtn, exportBtn, clearBtn, undoBtn, redoBtn,
            effectsBtn, previewBtn, saveBtn;
    private Output output;
    private final EffectsSheet effects = new EffectsSheet();
    private final List<List<long[]>> history = new ArrayList<>();
    private int historyPos = -1;
    private MediaPlayer player;
    private long playEnd = -1;
    private final Handler ticker = new Handler(Looper.getMainLooper());
    private String lastJob;          // job text of the last rendered result, to reuse it for Save
    private File lastMedia;

    TrimScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout body = ui.column();

        LinearLayout fileCard = ui.card();
        LinearLayout fileRow = ui.row();
        openBtn = ui.primary("Choose audio or video", this::open);
        openBtn.setTooltipText("Pick the song, recording or video to edit");
        ui.cell(fileRow, openBtn, 1);
        fileCard.addView(fileRow);
        fileName = ui.hint("No file chosen");
        ui.add(fileCard, fileName, 6);
        ui.add(body, fileCard, 0);

        LinearLayout waveCard = ui.card();
        wave = new WaveformView(a, ui);
        wave.setListener(this);
        waveCard.addView(wave, new LinearLayout.LayoutParams(-1, ui.dp(180)));
        LinearLayout transport = ui.row();
        playBtn = ui.icon("▶", "Play or pause from the playhead", this::togglePlay);
        ui.cell(transport, playBtn, 0);
        timeLabel = ui.text("0:00.0 / 0:00.0", 14, Ui.TEXT, false);
        timeLabel.setSingleLine(true);
        timeLabel.setGravity(Gravity.CENTER);
        ui.cell(transport, timeLabel, 1);
        ui.cell(transport, ui.icon("−", "Zoom out", () -> wave.zoom(2)), 0);
        ui.cell(transport, ui.icon("+", "Zoom in (or pinch)", () -> wave.zoom(.5)), 0);
        ui.cell(transport, ui.icon("⤢", "Show the whole file", () -> wave.fit()), 0);
        ui.add(waveCard, transport, 8);
        ui.add(waveCard, ui.hint("Drag to select · drag the dots to adjust · tap to move the playhead · "
                + "long-press a selection to delete · pinch to zoom"), 6);
        ui.add(body, waveCard, 10);

        LinearLayout selCard = ui.card();
        selCard.addView(ui.title("Selections"));
        LinearLayout tools1 = ui.row();
        addBtn = ui.button("+ Add", Ui.GREEN, this::addRange);
        addBtn.setTooltipText("Add a 5-second selection at the playhead");
        silenceBtn = ui.plain("Find silence", this::findSilence);
        silenceBtn.setTooltipText("Select quiet parts automatically");
        splitBtn = ui.plain("Split evenly", this::splitEvenly);
        splitBtn.setTooltipText("Divide the file into equal parts");
        ui.cell(tools1, addBtn, 1);
        ui.cell(tools1, silenceBtn, 1.3f);
        ui.cell(tools1, splitBtn, 1.3f);
        ui.add(selCard, tools1, 8);
        LinearLayout tools2 = ui.row();
        exportBtn = ui.plain("Export", this::exportParts);
        exportBtn.setTooltipText("Save each selection as its own file");
        clearBtn = ui.plain("Clear", this::clearAll);
        clearBtn.setTooltipText("Remove all selections");
        undoBtn = ui.plain("Undo", this::undo);
        undoBtn.setTooltipText("Undo the last change to the selections");
        redoBtn = ui.plain("Redo", this::redo);
        redoBtn.setTooltipText("Redo");
        ui.cell(tools2, exportBtn, 1.4f);
        ui.cell(tools2, clearBtn, .9f);
        ui.cell(tools2, undoBtn, .9f);
        ui.cell(tools2, redoBtn, .9f);
        ui.add(selCard, tools2, 6);
        rangeList = ui.column();
        ui.add(selCard, rangeList, 8);
        RadioGroup mode = new RadioGroup(a);
        mode.setOrientation(RadioGroup.VERTICAL);
        removeMode = radio("Remove selections");
        keepMode = radio("Keep only selections");
        mode.addView(removeMode);
        mode.addView(keepMode);
        removeMode.setChecked(true);
        mode.setOnCheckedChangeListener((g, id) -> wave.setKeepMode(keepMode.isChecked()));
        ui.add(selCard, mode, 8);
        ui.add(body, selCard, 10);

        LinearLayout fxCard = ui.card();
        effectsBtn = ui.plain("Effects…", () -> effects.open(a, this::effectsChanged));
        effectsBtn.setTooltipText("Volume, fades, noise reduction, pitch and more");
        fxCard.addView(effectsBtn);
        effectsLabel = ui.hint("No effects");
        ui.add(fxCard, effectsLabel, 6);
        output = new Output(fxCard, true, 12);
        ui.add(body, fxCard, 10);

        LinearLayout actions = ui.row();
        previewBtn = ui.plain("Preview", () -> render(false));
        previewBtn.setTooltipText("Make the result and play it");
        saveBtn = ui.primary("Save as…", () -> render(true));
        saveBtn.setTooltipText("Make the result and choose where to save it");
        ui.cell(actions, previewBtn, 1);
        ui.cell(actions, saveBtn, 1);
        ui.add(body, actions, 14);

        refreshRows();
        resetHistory();
        return page(body);
    }

    private RadioButton radio(String label) {
        RadioButton r = new RadioButton(a);
        r.setText(label);
        r.setTextColor(Ui.TEXT);
        r.setButtonTintList(android.content.res.ColorStateList.valueOf(Ui.ACCENT));
        r.setId(View.generateViewId());
        return r;
    }

    @Override View target(String name) {
        switch (name) {
            case "open": return openBtn;
            case "wave": return wave;
            case "effects": return effectsBtn;
            case "save": return (View) saveBtn.getParent();
            default: return null;
        }
    }

    @Override void busy(boolean on) {
        if (openBtn == null) return;
        for (View v : new View[]{openBtn, addBtn, silenceBtn, splitBtn, exportBtn, clearBtn, effectsBtn,
                previewBtn, saveBtn, removeMode, keepMode}) v.setEnabled(!on);
        output.enable(!on);
        wave.setEditing(!on);
        if (!on) updateHistoryButtons();
        else { undoBtn.setEnabled(false); redoBtn.setEnabled(false); }
    }

    // ------------------------------------------------------------- file
    private void open() {
        a.pick(false, list -> openPicked(list.get(0)));
    }

    /** Load a file chosen in the picker, or shared from another app. */
    void openPicked(MainActivity.Picked picked) {
        view();
        a.importFile(picked, file -> {
            stopPlayback();
            source = file;
            sourceName = picked.name;
            fileName.setText(sourceName);
            wave.ranges.clear();
            wave.select(null);
            wave.clear("Reading the waveform…");
            refreshRows();
            resetHistory();
            lastJob = null;
            try {
                JSONObject job = new JSONObject().put("mode", "peaks");
                List<Object> inputs = new ArrayList<>();
                inputs.add(file);
                a.run("Reading the waveform…", job, inputs, r -> {
                    wave.load(r.peaks, r.durationMs);
                    fileName.setText(sourceName + "  ·  " + Ui.time(r.durationMs));
                    updateTime();
                });
            } catch (Exception e) { a.error(e); }
        });
    }

    // ------------------------------------------------------------- selections
    @Override public void changed(boolean finished) {
        refreshRows();
        if (finished) record();
    }

    @Override public void seek(long ms) {
        if (player != null && player.isPlaying()) {
            player.seekTo(ms, MediaPlayer.SEEK_CLOSEST);
            playEnd = -1;
        }
        updateTime();
    }

    @Override public void selected(long[] range) { refreshRows(); }

    private void refreshRows() {
        if (rangeList == null) return;
        rangeList.removeAllViews();
        if (wave.ranges.isEmpty()) {
            rangeList.addView(ui.hint("No selections yet. Drag across the waveform, tap + Add or "
                    + "Find silence. Without selections, effects apply to the whole file."));
            return;
        }
        for (int i = 0; i < wave.ranges.size(); i++) {
            long[] r = wave.ranges.get(i);
            LinearLayout row = ui.row();
            row.setPadding(ui.dp(8), ui.dp(2), 0, ui.dp(2));
            if (r == wave.selected) row.setBackground(ui.box(Ui.PANEL2, 8));
            LinearLayout texts = ui.column();
            TextView times = ui.text(String.format(Locale.US, "#%d  %s → %s", i + 1, Ui.time(r[0]),
                    Ui.time(r[1])), 14, Ui.TEXT, false);
            times.setSingleLine(true);
            texts.addView(times);
            texts.addView(ui.hint(Ui.length(r[1] - r[0]) + "  ·  tap to edit"));
            View label = texts;
            label.setOnClickListener(v -> editRange(r));
            label.setTooltipText("Tap to type exact times");
            ui.cell(row, label, 1);
            ui.cell(row, ui.icon("▶", "Play just this selection", () -> playRange(r)), 0);
            ui.cell(row, ui.icon("✕", "Delete this selection", () -> {
                wave.ranges.remove(r);
                if (wave.selected == r) wave.select(null);
                wave.invalidate();
                changed(true);
            }), 0);
            ui.add(rangeList, row, 4);
        }
    }

    private void editRange(long[] r) {
        wave.select(r);
        LinearLayout box = ui.column();
        box.setPadding(ui.dp(20), ui.dp(6), ui.dp(20), 0);
        EditText start = ui.input("Start, e.g. 1:02.250", false), end = ui.input("End", false);
        start.setInputType(InputType.TYPE_CLASS_TEXT);
        end.setInputType(InputType.TYPE_CLASS_TEXT);
        start.setText(Ui.time(r[0]));
        end.setText(Ui.time(r[1]));
        ui.add(box, ui.hint("Start"), 0);
        ui.add(box, start, 4);
        ui.add(box, ui.hint("End"), 10);
        ui.add(box, end, 4);
        Button fromPlayhead = ui.plain("Use playhead for start", () -> start.setText(Ui.time(position())));
        ui.add(box, fromPlayhead, 10);
        Button toPlayhead = ui.plain("Use playhead for end", () -> end.setText(Ui.time(position())));
        ui.add(box, toPlayhead, 6);
        new AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Selection times").setView(box)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("OK", (d, w) -> {
                    long s = Ui.parseTime(start.getText().toString()), e = Ui.parseTime(end.getText().toString());
                    if (s < 0 || e < 0 || e <= s) { a.toast("Use times like 1:02.250, with the end after the start."); return; }
                    if (wave.loaded()) e = Math.min(e, wave.duration());
                    r[0] = s;
                    r[1] = e;
                    wave.sort();
                    wave.invalidate();
                    changed(true);
                }).show();
    }

    private void addRange() {
        if (!wave.loaded()) { a.toast("Choose a file first."); return; }
        long start = Math.min(wave.playhead(), Math.max(0, wave.duration() - 1000));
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
    }

    private void findSilence() {
        if (!wave.loaded()) { a.toast("Choose a file first."); return; }
        LinearLayout box = ui.column();
        box.setPadding(ui.dp(20), ui.dp(4), ui.dp(20), 0);
        box.addView(ui.hint("Each quiet stretch becomes a selection. With 'Remove selections' the "
                + "pauses are cut out when you save."));
        TextView t1 = ui.text("", 15, Ui.TEXT, false), t2 = ui.text("", 15, Ui.TEXT, false),
                t3 = ui.text("", 15, Ui.TEXT, false);
        SeekBar level = bar(box, t1, 50, 30, v -> "Quieter than " + (v - 70) + " dB");
        SeekBar length = bar(box, t2, 48, 4, v -> String.format(Locale.US, "Longer than %.1f s", .2 + v * .1));
        SeekBar pad = bar(box, t3, 10, 2, v -> String.format(Locale.US, "Keep %.2f s at the edges", v * .05));
        new AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Find silence").setView(box)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Find", (d, w) -> {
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
                            removeMode.setChecked(true);
                            changed(true);
                            wave.invalidate();
                            a.toast("Found " + found.length() + " silent parts");
                        });
                    } catch (Exception e) { a.error(e); }
                }).show();
    }

    private SeekBar bar(LinearLayout box, TextView label, int max, int value, EffectsSheet.Label text) {
        ui.add(box, label, 12);
        SeekBar s = ui.seek(max, value);
        label.setText(text.text(value));
        s.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar b, int v, boolean u) { label.setText(text.text(v)); }
            public void onStartTrackingTouch(SeekBar b) {}
            public void onStopTrackingTouch(SeekBar b) {}
        });
        ui.add(box, s, 0);
        return s;
    }

    private void splitEvenly() {
        if (!wave.loaded()) { a.toast("Choose a file first."); return; }
        EditText count = ui.input("Number of parts (2–100)", true);
        count.setInputType(InputType.TYPE_CLASS_NUMBER);
        LinearLayout box = ui.column();
        box.setPadding(ui.dp(20), ui.dp(6), ui.dp(20), 0);
        box.addView(count);
        new AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Split evenly").setView(box)
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Split", (d, w) -> {
                    int n;
                    try { n = Integer.parseInt(count.getText().toString().trim()); }
                    catch (NumberFormatException e) { n = -1; }
                    if (n < 2 || n > 100) { a.toast("Enter a whole number from 2 to 100."); return; }
                    wave.ranges.clear();
                    long total = wave.duration();
                    for (int i = 0; i < n; i++) wave.ranges.add(new long[]{total * i / n, total * (i + 1) / n});
                    wave.select(null);
                    keepMode.setChecked(true);
                    changed(true);
                    a.toast("Made " + n + " parts. Tap Export parts to save each one.");
                }).show();
    }

    private void exportParts() {
        if (source == null) { a.toast("Choose a file first."); return; }
        if (wave.ranges.isEmpty()) { a.toast("Add selections first. Each one is saved as its own file."); return; }
        a.pickFolder(tree -> {
            try {
                JSONObject job = new JSONObject().put("mode", "parts").put("title", sourceName)
                        .put("ranges", rangesJson());
                output.apply(job, sourceName);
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
        refreshRows();
        updateHistoryButtons();
    }

    private void undo() { if (historyPos > 0) restore(history.get(--historyPos)); }

    private void redo() { if (historyPos < history.size() - 1) restore(history.get(++historyPos)); }

    private void updateHistoryButtons() {
        undoBtn.setEnabled(historyPos > 0);
        redoBtn.setEnabled(historyPos < history.size() - 1);
        undoBtn.setAlpha(undoBtn.isEnabled() ? 1 : .4f);
        redoBtn.setAlpha(redoBtn.isEnabled() ? 1 : .4f);
    }

    // ------------------------------------------------------------- effects + render
    private void effectsChanged() {
        List<String> on = effects.summary();
        effectsBtn.setText(on.isEmpty() ? "Effects…" : "Effects… (" + on.size() + " on)");
        effectsLabel.setText(on.isEmpty() ? "No effects" : "On: " + String.join(", ", on));
        effectsLabel.setTextColor(on.isEmpty() ? Ui.MUTED : Ui.TEXT);
    }

    private JSONArray rangesJson() {
        JSONArray list = new JSONArray();
        for (long[] r : wave.ranges) if (r[1] > r[0]) list.put(new JSONArray().put(r[0]).put(r[1]));
        return list;
    }

    private void render(boolean thenSave) {
        if (source == null) { a.toast("Choose a file first."); return; }
        JSONArray ranges = rangesJson();
        if (ranges.length() == 0 && !effects.active()) { a.toast("Add a selection or turn on an effect first."); return; }
        if (ranges.length() == 0 && keepMode.isChecked()) { a.toast("'Keep only selections' needs a selection."); return; }
        try {
            JSONObject job = new JSONObject().put("mode", "trim").put("title", sourceName)
                    .put("ranges", ranges).put("keep", keepMode.isChecked())
                    .put("suffix", ranges.length() > 0 ? "_trimmed" : "_edited");
            output.apply(job, sourceName);
            if (effects.active()) job.put("effects", effects.toJson());
            String signature = job.toString();
            if (signature.equals(lastJob) && lastMedia != null && lastMedia.isFile()) {
                if (thenSave) a.save(lastMedia); else a.showResult(lastMedia, -1, true);
                return;
            }
            a.run(ranges.length() > 0 ? "Cutting and saving…" : "Applying effects…", job, single(source), r -> {
                lastJob = signature;
                lastMedia = r.media;
                if (thenSave) a.save(r.media); else a.showResult(r.media, r.durationMs, true);
            });
        } catch (Exception e) { a.error(e); }
    }

    private static List<Object> single(File f) {
        List<Object> list = new ArrayList<>();
        list.add(f);
        return list;
    }

    // ------------------------------------------------------------- playback
    private long position() {
        return player != null ? player.getCurrentPosition() : wave.playhead();
    }

    private void ensurePlayer() throws Exception {
        if (player != null) return;
        player = new MediaPlayer();
        player.setDataSource(source.getAbsolutePath());
        player.setOnCompletionListener(mp -> { wave.setPlayhead(wave.duration(), false); pause(); });
        player.prepare();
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
            playBtn.setText("❚❚");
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
            playBtn.setText("❚❚");
            tick();
        } catch (Exception e) { a.error(e); }
    }

    private void pause() {
        if (player != null && player.isPlaying()) player.pause();
        if (player != null) wave.setPlayhead(player.getCurrentPosition(), false);
        playBtn.setText("▶");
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
        timeLabel.setText(Ui.shortTime(position()) + " / " + Ui.shortTime(wave.loaded() ? wave.duration() : 0));
    }

    @Override void stopPlayback() {
        ticker.removeCallbacksAndMessages(null);
        if (player != null) {
            try { if (player.isPlaying()) wave.setPlayhead(player.getCurrentPosition(), false); }
            catch (IllegalStateException ignored) {}
            player.release();
            player = null;
        }
        if (playBtn != null) playBtn.setText("▶");
    }
}
