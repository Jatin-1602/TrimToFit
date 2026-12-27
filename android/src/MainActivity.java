package app.trimtofit;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.graphics.drawable.GradientDrawable;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONObject;

/** Hosts the screens, runs jobs through the engine and keeps the latest result. */
public class MainActivity extends Activity {
    static final class Picked {
        final Uri uri;
        final String name;
        Picked(Uri uri, String name) { this.uri = uri; this.name = name; }
    }

    /** What a finished job produced. */
    static final class Result {
        JSONObject json;
        File media;            // published result (Preview / Save as)
        long durationMs;
        List<File> parts = new ArrayList<>();
        byte[] peaks;
    }

    interface Done { void done(Result result); }

    private static final int PICK = 10, SAVE = 11, TREE = 12;
    private static final ExecutorService QUEUE = Executors.newSingleThreadExecutor();
    Ui ui;
    Engine engine;
    ResultStore results;
    JSONObject help;
    SharedPreferences prefs;
    private FrameLayout overlay, content;
    private LinearLayout statusBar, resultBar, nav;
    private TextView statusText, resultText, headerTitle, headerSummary;
    private ProgressBar statusProgress;
    private Button playResult;
    private final Map<String, Screen> screens = new LinkedHashMap<>();
    private final Map<String, Button> tabs = new LinkedHashMap<>();
    String current;
    boolean busy;
    private File output;
    private MediaPlayer player;
    private Consumer<List<Picked>> onPicked;
    private Consumer<Uri> onFolder;
    private File pendingSave;
    private Tour tour;

    // ------------------------------------------------------------------ setup
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ui = new Ui(this);
        engine = new Engine(this);
        results = new ResultStore(getNoBackupFilesDir());
        prefs = getSharedPreferences("trimtofit", MODE_PRIVATE);
        help = loadHelp();
        getWindow().setStatusBarColor(Ui.BG);
        getWindow().setNavigationBarColor(Ui.PANEL);
        File cache = getCacheDir();
        QUEUE.execute(() -> {
            results.tidy();
            File[] stale = cache.listFiles(f -> (f.getName().startsWith("job-") || f.getName().startsWith("parts-"))
                    && f.lastModified() < System.currentTimeMillis() - 86400000L);
            if (stale != null) for (File f : stale) ResultStore.remove(f);
        });

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Ui.BG);
        LinearLayout frame = ui.column();
        root.addView(frame, new FrameLayout.LayoutParams(-1, -1));
        overlay = new FrameLayout(this);
        overlay.setVisibility(View.GONE);
        root.addView(overlay, new FrameLayout.LayoutParams(-1, -1));
        root.setOnApplyWindowInsetsListener((v, insets) -> {
            frame.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(root);

        // header: app name, screen title + info, one-line summary
        LinearLayout header = ui.column();
        header.setPadding(ui.dp(18), ui.dp(10), ui.dp(18), ui.dp(6));
        LinearLayout titleRow = ui.row();
        headerTitle = ui.text("", 22, Ui.TEXT, true);
        titleRow.addView(headerTitle, new LinearLayout.LayoutParams(0, -2, 1));
        Button info = ui.icon("ⓘ", "How to use this screen", () -> showHelp(current));
        info.setBackground(null);
        info.setTextColor(Ui.MUTED);
        ui.cell(titleRow, info, 0);
        header.addView(titleRow);
        headerSummary = ui.hint("");
        header.addView(headerSummary);
        frame.addView(header);

        content = new FrameLayout(this);
        frame.addView(content, new LinearLayout.LayoutParams(-1, 0, 1));

        // status bar (while a job runs)
        statusBar = ui.row();
        statusBar.setBackgroundColor(Ui.PANEL);
        statusBar.setPadding(ui.dp(14), ui.dp(8), ui.dp(10), ui.dp(8));
        LinearLayout statusCol = ui.column();
        statusText = ui.text("", 14, Ui.TEXT, false);
        statusCol.addView(statusText);
        statusProgress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        statusProgress.setMax(1000);
        statusProgress.setProgressTintList(android.content.res.ColorStateList.valueOf(Ui.ACCENT));
        statusCol.addView(statusProgress);
        statusBar.addView(statusCol, new LinearLayout.LayoutParams(0, -2, 1));
        Button cancel = ui.button("Cancel", 0xff8b2f2f, () -> {
            engine.cancel();
            statusText.setText("Cancelling…");
        });
        ui.cell(statusBar, cancel, 0).getLayoutParams().width = ui.dp(86);
        statusBar.setVisibility(View.GONE);
        frame.addView(statusBar);

        // result bar (latest result)
        resultBar = ui.row();
        resultBar.setBackgroundColor(0xff23262b);
        resultBar.setPadding(ui.dp(14), ui.dp(6), ui.dp(10), ui.dp(6));
        resultText = ui.text("", 13, Ui.TEXT, false);
        resultText.setMaxLines(2);
        resultText.setEllipsize(android.text.TextUtils.TruncateAt.END);
        resultBar.addView(resultText, new LinearLayout.LayoutParams(0, -2, 1));
        playResult = ui.icon("▶", "Play the result", this::togglePlayResult);
        ui.cell(resultBar, playResult, 0);
        Button saveBtn = ui.button("Save as…", Ui.ACCENT, () -> save(output));
        saveBtn.setTooltipText("Choose where to save the result");
        ui.cell(resultBar, saveBtn, 0).getLayoutParams().width = ui.dp(96);
        Button discard = ui.icon("✕", "Clear this result", this::discardResult);
        ui.cell(resultBar, discard, 0);
        resultBar.setVisibility(View.GONE);
        frame.addView(resultBar);

        // bottom navigation
        nav = ui.row();
        nav.setBackgroundColor(Ui.PANEL);
        nav.setPadding(ui.dp(4), ui.dp(2), ui.dp(4), ui.dp(2));
        frame.addView(nav);
        addScreen("trim", "✂", "Trim", new TrimScreen(this));
        addScreen("convert", "⇄", "Convert", new ConvertScreen(this));
        addScreen("merge", "⧉", "Merge", new MergeScreen(this));
        addScreen("youtube", "⤓", "YouTube", new YouTubeScreen(this));
        addScreen("help", "?", "Help", new HelpScreen(this));

        show("trim");
        output = results.current();
        if (output != null) showResult(output, -1, false);
        boolean incoming = handleIncoming(getIntent());
        if (!incoming && !prefs.getBoolean("tour_done", false)) content.postDelayed(this::startTour, 600);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncoming(intent);
    }

    /** A file shared to, or opened with, TrimToFit goes straight into the Trim editor. */
    private boolean handleIncoming(Intent intent) {
        if (intent == null) return false;
        Uri uri = null;
        if (Intent.ACTION_VIEW.equals(intent.getAction())) uri = intent.getData();
        else if (Intent.ACTION_SEND.equals(intent.getAction())) uri = intent.getParcelableExtra(Intent.EXTRA_STREAM);
        if (uri == null) return false;
        if (busy) { toast("Please wait for the current job to finish."); return true; }
        if (tour != null && tour.active()) tour.finish();
        show("trim");
        Picked picked = new Picked(uri, nameOf(uri));
        content.post(() -> ((TrimScreen) screens.get("trim")).openPicked(picked));
        return true;
    }

    private JSONObject loadHelp() {
        try (InputStream in = getAssets().open("help.json")) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            Engine.copy(in, out);
            return new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    private void addScreen(String key, String symbol, String label, Screen screen) {
        screens.put(key, screen);
        Button tab = new Button(this);
        tab.setAllCaps(false);
        android.text.SpannableString text = new android.text.SpannableString(symbol + "\n" + label);
        text.setSpan(new android.text.style.RelativeSizeSpan(1.7f), 0, symbol.length(), 0);
        tab.setText(text);
        tab.setTextSize(12);
        tab.setLineSpacing(0, .9f);
        tab.setBackground(null);
        tab.setStateListAnimator(null);
        tab.setPadding(0, ui.dp(4), 0, ui.dp(4));
        tab.setOnClickListener(v -> { if (!(tour != null && tour.active())) show(key); });
        tab.setTooltipText(help.optJSONObject("screens") != null && help.optJSONObject("screens").has(key)
                ? help.optJSONObject("screens").optJSONObject(key).optString("summary") : label);
        nav.addView(tab, new LinearLayout.LayoutParams(0, -2, 1));
        tabs.put(key, tab);
    }

    void show(String key) {
        current = key;
        Screen s = screens.get(key);
        content.removeAllViews();
        content.addView(s.view(), new FrameLayout.LayoutParams(-1, -1));
        for (Map.Entry<String, Button> e : tabs.entrySet()) {
            boolean on = e.getKey().equals(key);
            e.getValue().setTextColor(on ? Ui.ACCENT : Ui.MUTED);
            e.getValue().setTypeface(null, on ? android.graphics.Typeface.BOLD : android.graphics.Typeface.NORMAL);
        }
        JSONObject info = help.optJSONObject("screens") == null ? null : help.optJSONObject("screens").optJSONObject(key);
        headerTitle.setText(info != null ? info.optString("title", key) : key);
        headerSummary.setText(info != null ? info.optString("summary", "") : "");
        s.shown();
    }

    View tab(String key) { return tabs.get(key); }

    Screen screen(String key) { return screens.get(key); }

    // ------------------------------------------------------------------ files
    void pick(boolean multiple, Consumer<List<Picked>> done) {
        onPicked = done;
        Intent open = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE);
        open.setType("*/*").putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"audio/*", "video/*", "application/ogg"})
                .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, multiple);
        try { startActivityForResult(open, PICK); } catch (Exception e) { error(e); }
    }

    void pickFolder(Consumer<Uri> done) {
        onFolder = done;
        try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), TREE); }
        catch (Exception e) { error(e); }
    }

    private String nameOf(Uri uri) {
        String title = "audio";
        try (Cursor c = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) title = c.getString(0);
        } catch (Exception ignored) {}
        return title;
    }

    /** Copy a picked document into app storage once, for repeated jobs on the same file. */
    void importFile(Picked picked, Consumer<File> done) {
        lock(true, "Opening " + picked.name + "…");
        QUEUE.execute(() -> {
            File dir = new File(getCacheDir(), "sources");
            ResultStore.remove(dir);
            dir.mkdirs();
            String safe = picked.name.replaceAll("[\\\\/:*?\"<>|]", "_");
            File local = new File(dir, safe.isEmpty() ? "audio" : safe);
            try (InputStream in = getContentResolver().openInputStream(picked.uri);
                 OutputStream out = new FileOutputStream(local)) {
                Engine.copy(in, out);
                post(() -> { lock(false, null); done.accept(local); });
            } catch (Exception e) {
                post(() -> error(e));
            }
        });
    }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code == PICK) {
            Consumer<List<Picked>> callback = onPicked;
            onPicked = null;
            if (result != RESULT_OK || data == null || callback == null) return;
            List<Picked> list = new ArrayList<>();
            if (data.getClipData() != null) {
                for (int i = 0; i < data.getClipData().getItemCount(); i++) {
                    Uri u = data.getClipData().getItemAt(i).getUri();
                    list.add(new Picked(u, nameOf(u)));
                }
            } else if (data.getData() != null) {
                list.add(new Picked(data.getData(), nameOf(data.getData())));
            }
            if (!list.isEmpty()) callback.accept(list);
        } else if (code == TREE) {
            Consumer<Uri> callback = onFolder;
            onFolder = null;
            if (result == RESULT_OK && data != null && data.getData() != null && callback != null)
                callback.accept(data.getData());
        } else if (code == SAVE) {
            File file = pendingSave;
            pendingSave = null;
            if (result != RESULT_OK || data == null || data.getData() == null || file == null) return;
            Uri target = data.getData();
            lock(true, "Saving…");
            QUEUE.execute(() -> {
                try (InputStream in = ResultStore.open(file);
                     OutputStream out = getContentResolver().openOutputStream(target, "w")) {
                    Engine.copy(in, out);
                    post(() -> { lock(false, null); toast("Saved " + file.getName()); });
                } catch (Exception e) {
                    post(() -> error(e));
                }
            });
        }
    }

    static String mime(String name) {
        String ext = name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.US);
        if (ext.equals("m4a")) return "audio/mp4";
        if (ext.equals("aac")) return "audio/aac";
        String m = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
        return m == null ? "application/octet-stream" : m;
    }

    void save(File file) {
        if (file == null || !ResultStore.readable(file)) { error(new IOException(ResultStore.MISSING)); return; }
        stopPlayback();
        pendingSave = file;
        try {
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(mime(file.getName())).putExtra(Intent.EXTRA_TITLE, file.getName()), SAVE);
        } catch (Exception e) { pendingSave = null; error(e); }
    }

    /** Write files into a folder the user picked (Export parts). */
    void saveAll(List<File> files, Uri tree) {
        lock(true, "Saving " + files.size() + " files…");
        QUEUE.execute(() -> {
            try {
                Uri parent = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
                for (File f : files) {
                    Uri doc = DocumentsContract.createDocument(getContentResolver(), parent, mime(f.getName()), f.getName());
                    if (doc == null) throw new IOException("Cannot create " + f.getName());
                    try (InputStream in = new FileInputStream(f);
                         OutputStream out = getContentResolver().openOutputStream(doc, "w")) {
                        Engine.copy(in, out);
                    }
                }
                post(() -> { lock(false, null); toast("Saved " + files.size() + " files"); });
            } catch (Exception e) {
                post(() -> error(e));
            } finally {
                if (!files.isEmpty()) ResultStore.remove(files.get(0).getParentFile());
            }
        });
    }

    // ------------------------------------------------------------------ jobs
    /** Run a worker job. inputs are Files (already local) or Pickeds (copied first). */
    void run(String message, JSONObject job, List<?> inputs, Done done) {
        if (busy) return;
        stopPlayback();
        lock(true, message);
        QUEUE.execute(() -> {
            File work = new File(getCacheDir(), "job-" + UUID.randomUUID());
            try {
                if (!work.mkdirs()) throw new IOException("Cannot create a work folder. Check free storage.");
                job.put("work", work.getAbsolutePath());
                JSONArray paths = new JSONArray();
                for (int i = 0; i < inputs.size(); i++) {
                    Object in = inputs.get(i);
                    if (in instanceof File) { paths.put(((File) in).getAbsolutePath()); continue; }
                    Picked p = (Picked) in;
                    final int n = i + 1;
                    post(() -> statusText.setText("Reading file " + n + " of " + inputs.size() + "…"));
                    File local = new File(work, "input-" + i + ".media");
                    try (InputStream src = getContentResolver().openInputStream(p.uri);
                         OutputStream dst = new FileOutputStream(local)) { Engine.copy(src, dst); }
                    paths.put(local.getAbsolutePath());
                }
                job.put("inputs", paths);
                JSONObject json = engine.process(job, new Engine.Listener() {
                    public void status(String text) { post(() -> statusText.setText(text)); }
                    public void progress(double f) {
                        post(() -> { statusProgress.setIndeterminate(false); statusProgress.setProgress((int) (f * 1000)); });
                    }
                });
                Result r = new Result();
                r.json = json;
                String kind = json.optString("kind");
                if (kind.equals("media")) {
                    r.durationMs = json.optLong("duration", -1);
                    r.media = results.publish(work, new File(json.getString("output")));
                } else if (kind.equals("peaks")) {
                    r.durationMs = json.optLong("duration", 0);
                    r.peaks = java.nio.file.Files.readAllBytes(new File(json.getString("output")).toPath());
                } else if (kind.equals("parts")) {
                    File keep = new File(getCacheDir(), "parts-" + UUID.randomUUID());
                    keep.mkdirs();
                    JSONArray list = json.getJSONArray("outputs");
                    for (int i = 0; i < list.length(); i++) {
                        File src = new File(list.getString(i)), dst = new File(keep, src.getName());
                        if (!src.renameTo(dst)) throw new IOException("Cannot keep " + src.getName());
                        r.parts.add(dst);
                    }
                }
                post(() -> {
                    lock(false, null);
                    if (r.media != null) { output = r.media; showResult(r.media, r.durationMs, false); }
                    done.done(r);
                });
            } catch (Engine.Cancelled c) {
                post(() -> { lock(false, null); toast("Cancelled"); });
            } catch (Exception e) {
                post(() -> error(e));
            } finally {
                ResultStore.remove(work);
            }
        });
    }

    void lock(boolean on, String message) {
        busy = on;
        if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        statusBar.setVisibility(on ? View.VISIBLE : View.GONE);
        if (on) {
            statusText.setText(message);
            statusProgress.setIndeterminate(true);
        }
        for (Screen s : screens.values()) s.busy(on);
        for (Button t : tabs.values()) t.setEnabled(!on);
    }

    void post(Runnable task) { runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) task.run(); }); }

    void toast(String text) { Toast.makeText(this, text, Toast.LENGTH_SHORT).show(); }

    void error(Exception e) {
        lock(false, null);
        String msg = e.getMessage();
        new AlertDialog.Builder(this).setTitle("Something went wrong")
                .setMessage(msg == null ? e.toString() : msg)
                .setPositiveButton("OK", null).show();
    }

    // ------------------------------------------------------------------ result + playback
    void showResult(File file, long durationMs, boolean autoPlay) {
        output = file;
        String info = "Result" + (durationMs > 0 ? "  ·  " + Ui.length(durationMs) : "")
                + String.format(Locale.US, "  ·  %.1f MB", file.length() / 1048576.0) + "\n" + file.getName();
        resultText.setText(info);
        resultBar.setVisibility(View.VISIBLE);
        if (autoPlay) togglePlayResult();
    }

    private void togglePlayResult() {
        if (player != null) { stopPlayback(); return; }
        if (output == null || !ResultStore.readable(output)) { error(new IOException(ResultStore.MISSING)); return; }
        for (Screen s : screens.values()) s.stopPlayback();
        try {
            player = new MediaPlayer();
            try (FileInputStream media = ResultStore.open(output)) { player.setDataSource(media.getFD()); }
            player.setOnPreparedListener(mp -> { if (mp == player) mp.start(); });
            player.setOnCompletionListener(mp -> stopPlayback());
            player.setOnErrorListener((mp, a, b) -> { stopPlayback(); toast("This format can't be previewed here. Save it and open it in another app."); return true; });
            playResult.setText("■");
            player.prepareAsync();
        } catch (Exception e) { stopPlayback(); error(e); }
    }

    void stopPlayback() {
        if (player != null) { player.release(); player = null; }
        if (playResult != null) playResult.setText("▶");
    }

    private void discardResult() {
        if (output == null) return;
        final File target = output;
        new AlertDialog.Builder(this).setTitle("Clear this result?")
                .setMessage("This removes the app's private copy. Files you saved stay where they are.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Clear", (d, w) -> {
                    stopPlayback();
                    QUEUE.execute(() -> {
                        try { results.discard(target); } catch (IOException ignored) {}
                        post(() -> { output = null; resultBar.setVisibility(View.GONE); });
                    });
                }).show();
    }

    // ------------------------------------------------------------------ help + tour
    void showHelp(String key) {
        show("help");
        ((HelpScreen) screens.get("help")).open(key);
    }

    void startTour() {
        if (tour != null && tour.active()) return;
        show("trim");
        tour = new Tour(this, overlay);
        tour.start();
    }

    void tourFinished() {
        prefs.edit().putBoolean("tour_done", true).apply();
    }

    @Override public void onBackPressed() {
        if (tour != null && tour.active()) { tour.finish(); return; }
        if (!"trim".equals(current)) { show("trim"); return; }
        super.onBackPressed();
    }

    @Override protected void onStop() {
        stopPlayback();
        for (Screen s : screens.values()) s.stopPlayback();
        super.onStop();
    }
}
