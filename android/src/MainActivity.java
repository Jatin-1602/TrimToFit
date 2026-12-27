package app.trimtofit;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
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

/** Hosts Home and the tools, runs jobs through the engine and keeps the latest result. */
public class MainActivity extends Activity {
    static final class Picked {
        final Uri uri;
        final String name;
        Picked(Uri uri, String name) { this.uri = uri; this.name = name; }
    }

    /** What a finished job produced. */
    static final class Result {
        JSONObject json;
        File media;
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
    private LinearLayout panel, busyView, resultView;
    private TextView busyText, resultText;
    private ProgressBar busyProgress;
    private ImageButton playResult;
    private final Map<String, Screen> screens = new HashMap<>();
    private final Deque<String> stack = new ArrayDeque<>();
    boolean busy;
    File output;
    long outputDuration = -1;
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
        getWindow().setNavigationBarColor(Ui.BG);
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
        content = new FrameLayout(this);
        frame.addView(content, new LinearLayout.LayoutParams(-1, 0, 1));
        buildPanel(frame);

        output = results.current();
        open("home");
        boolean incoming = handleIncoming(getIntent());
        if (!incoming && !prefs.getBoolean("tour_done", false)) content.postDelayed(this::startTour, 600);
    }

    /** Bottom panel: progress while working, then the result with Play, Save and Share. */
    private void buildPanel(LinearLayout frame) {
        panel = ui.column();
        panel.setBackground(ui.box(Ui.SURFACE, 0));
        panel.setVisibility(View.GONE);
        View line = new View(this);
        line.setBackgroundColor(Ui.LINE);
        panel.addView(line, new LinearLayout.LayoutParams(-1, 1));

        busyView = ui.row();
        busyView.setPadding(ui.dp(Ui.MARGIN), ui.dp(10), ui.dp(12), ui.dp(10));
        LinearLayout col = ui.column();
        busyText = ui.oneLine(ui.body(""));
        col.addView(busyText);
        busyProgress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        busyProgress.setMax(1000);
        busyProgress.setProgressTintList(android.content.res.ColorStateList.valueOf(Ui.ACCENT));
        col.addView(busyProgress);
        busyView.addView(col, new LinearLayout.LayoutParams(0, -2, 1));
        Button cancel = ui.secondary("Cancel", () -> { engine.cancel(); busyText.setText("Cancelling…"); });
        ui.cell(busyView, cancel, 0);
        panel.addView(busyView);

        resultView = ui.column();
        resultView.setPadding(ui.dp(Ui.MARGIN), ui.dp(10), ui.dp(8), ui.dp(12));
        LinearLayout top = ui.row();
        resultText = ui.oneLine(ui.text("", 15, Ui.TEXT, true));
        top.addView(resultText, new LinearLayout.LayoutParams(0, -2, 1));
        top.addView(ui.icon("close", "Hide", () -> panel.setVisibility(View.GONE)));
        resultView.addView(top);
        LinearLayout actions = ui.row();
        playResult = ui.icon("play", "Play the result", this::togglePlayResult);
        playResult.setBackground(ui.pressable(Ui.RAISED, 14));
        actions.addView(playResult);
        ui.cell(actions, ui.iconText("share", "Share", false, () -> share(output, null)), 1);
        ui.cell(actions, ui.iconText("save", "Save", true, () -> save(output, null)), 1);
        actions.setPadding(0, ui.dp(4), ui.dp(12), 0);
        resultView.addView(actions);
        panel.addView(resultView);
        frame.addView(panel);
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

    // ------------------------------------------------------------------ navigation
    Screen screen(String key) {
        Screen s = screens.get(key);
        if (s == null) {
            switch (key) {
                case "home": s = new HomeScreen(this); break;
                case "editor": s = new EditorScreen(this); break;
                case "convert": s = new ConvertScreen(this); break;
                case "speed": s = new SpeedScreen(this); break;
                case "merge": s = new MergeScreen(this); break;
                case "youtube": s = new YouTubeScreen(this); break;
                default: s = new HelpScreen(this);
            }
            screens.put(key, s);
        }
        return s;
    }

    String current() { return stack.peek(); }

    void open(String key) {
        if (key.equals(stack.peek())) return;
        if (key.equals("home")) stack.clear();
        stack.remove(key);
        stack.push(key);
        display(key);
    }

    private void display(String key) {
        stopPlayback();
        if (!busy) panel.setVisibility(View.GONE);   // a result belongs to the tool that made it
        for (Screen s : screens.values()) s.stopPlayback();
        Screen s = screen(key);
        content.removeAllViews();
        View v = s.view();
        if (v.getParent() != null) ((ViewGroup) v.getParent()).removeView(v);
        content.addView(v, new FrameLayout.LayoutParams(-1, -1));
        s.shown();
        s.busy(busy);
    }

    void back() {
        if (tour != null && tour.active()) { tour.finish(); return; }
        Screen s = screen(stack.peek());
        if (s.back()) return;
        if (stack.size() > 1) {
            stack.pop();
            display(stack.peek());
        } else {
            finish();
        }
    }

    @Override public void onBackPressed() { back(); }

    // ------------------------------------------------------------------ incoming files
    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncoming(intent);
    }

    /** A file shared to, or opened with, TrimToFit goes straight into the editor. */
    private boolean handleIncoming(Intent intent) {
        if (intent == null) return false;
        if (Intent.ACTION_SEND.equals(intent.getAction()) && "text/plain".equals(intent.getType())) {
            String text = intent.getStringExtra(Intent.EXTRA_TEXT);
            java.util.regex.Matcher m = text == null ? null
                    : java.util.regex.Pattern.compile("https?://\\S*(youtube\\.com|youtu\\.be)/\\S+").matcher(text);
            if (m == null || !m.find()) { toast("Share a YouTube video link to download it."); return true; }
            if (tour != null && tour.active()) tour.finish();
            open("youtube");
            ((YouTubeScreen) screen("youtube")).setLink(m.group());
            return true;
        }
        Uri uri = null;
        if (Intent.ACTION_VIEW.equals(intent.getAction())) uri = intent.getData();
        else if (Intent.ACTION_SEND.equals(intent.getAction())) uri = intent.getParcelableExtra(Intent.EXTRA_STREAM);
        if (uri == null) return false;
        if (busy) { toast("Please wait for the current job to finish."); return true; }
        if (tour != null && tour.active()) tour.finish();
        Picked picked = new Picked(uri, nameOf(uri));
        openInEditor(picked);
        return true;
    }

    void openInEditor(Picked picked) {
        open("editor");
        content.post(() -> ((EditorScreen) screen("editor")).openPicked(picked));
    }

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

    String nameOf(Uri uri) {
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
                    post(() -> { lock(false, null); toast("Saved " + nameOf(target)); });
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

    private static String named(File file, String displayName) {
        return displayName == null || displayName.isEmpty() ? file.getName() : displayName;
    }

    /** Android's "Save as" dialog for a finished file. */
    void save(File file, String displayName) {
        if (file == null || !ResultStore.readable(file)) { error(new IOException(ResultStore.MISSING)); return; }
        stopPlayback();
        pendingSave = file;
        String name = named(file, displayName);
        try {
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(mime(name)).putExtra(Intent.EXTRA_TITLE, name), SAVE);
        } catch (Exception e) { pendingSave = null; error(e); }
    }

    /** Android's share menu (WhatsApp, Drive, …) for a finished file. */
    void share(File file, String displayName) {
        if (file == null || !ResultStore.readable(file)) { error(new IOException(ResultStore.MISSING)); return; }
        String name = named(file, displayName);
        Uri uri = ResultProvider.register(file, name);
        Intent send = new Intent(Intent.ACTION_SEND).setType(mime(name)).putExtra(Intent.EXTRA_STREAM, uri)
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        send.setClipData(ClipData.newRawUri(name, uri));
        try { startActivity(Intent.createChooser(send, "Share " + name)); } catch (Exception e) { error(e); }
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
                    post(() -> busyText.setText("Reading file " + n + " of " + inputs.size() + "…"));
                    File local = new File(work, "input-" + i + ".media");
                    try (InputStream src = getContentResolver().openInputStream(p.uri);
                         OutputStream dst = new FileOutputStream(local)) { Engine.copy(src, dst); }
                    paths.put(local.getAbsolutePath());
                }
                job.put("inputs", paths);
                JSONObject json = engine.process(job, new Engine.Listener() {
                    public void status(String text) { post(() -> busyText.setText(text)); }
                    public void progress(double f) {
                        post(() -> { busyProgress.setIndeterminate(false); busyProgress.setProgress((int) (f * 1000)); });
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
                    if (r.media != null) { output = r.media; outputDuration = r.durationMs; }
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
        if (on) {
            busyText.setText(message);
            busyProgress.setIndeterminate(true);
            panel.setVisibility(View.VISIBLE);
            busyView.setVisibility(View.VISIBLE);
            resultView.setVisibility(View.GONE);
        } else {
            busyView.setVisibility(View.GONE);
            if (resultView.getVisibility() != View.VISIBLE) panel.setVisibility(View.GONE);
        }
        for (Screen s : screens.values()) s.busy(on);
    }

    void post(Runnable task) { runOnUiThread(() -> { if (!isFinishing() && !isDestroyed()) task.run(); }); }

    void toast(String text) { Toast.makeText(this, text, Toast.LENGTH_SHORT).show(); }

    void error(Exception e) {
        lock(false, null);
        String msg = e.getMessage();
        new AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Something went wrong").setMessage(msg == null ? e.toString() : msg)
                .setPositiveButton("OK", null).show();
    }

    // ------------------------------------------------------------------ result panel + playback
    /** Show the result panel for the latest result. */
    void showResult(boolean autoPlay) {
        if (output == null) return;
        String info = "Ready" + (outputDuration > 0 ? "  ·  " + Ui.length(outputDuration) : "")
                + String.format(Locale.US, "  ·  %.1f MB", output.length() / 1048576.0);
        resultText.setText(info);
        panel.setVisibility(View.VISIBLE);
        busyView.setVisibility(View.GONE);
        resultView.setVisibility(View.VISIBLE);
        if (autoPlay && player == null) togglePlayResult();
    }

    boolean resultPlaying() { return player != null; }

    void togglePlayResult() {
        if (player != null) { stopPlayback(); return; }
        if (output == null || !ResultStore.readable(output)) { error(new IOException(ResultStore.MISSING)); return; }
        for (Screen s : screens.values()) s.stopPlayback();
        try {
            player = new MediaPlayer();
            try (FileInputStream media = ResultStore.open(output)) { player.setDataSource(media.getFD()); }
            player.setOnPreparedListener(mp -> { if (mp == player) mp.start(); });
            player.setOnCompletionListener(mp -> stopPlayback());
            player.setOnErrorListener((mp, x, y) -> { stopPlayback(); toast("This format can't be played here. Save it and open it in another app."); return true; });
            playResult.setImageDrawable(new Icons("stop", Ui.TEXT, ui.dp(24)));
            player.prepareAsync();
        } catch (Exception e) { stopPlayback(); error(e); }
    }

    void stopPlayback() {
        if (player != null) { player.release(); player = null; }
        if (playResult != null) playResult.setImageDrawable(new Icons("play", Ui.TEXT, ui.dp(24)));
    }

    void clearResult() {
        if (output == null) return;
        final File target = output;
        stopPlayback();
        QUEUE.execute(() -> {
            try { results.discard(target); } catch (IOException ignored) {}
            post(() -> {
                output = null;
                panel.setVisibility(View.GONE);
                screen("home").shown();
            });
        });
    }

    // ------------------------------------------------------------------ help + tour
    void showHelp(String topic) {
        open("help");
        ((HelpScreen) screen("help")).open(topic);
    }

    void startTour() {
        if (tour != null && tour.active()) return;
        open("home");
        tour = new Tour(this, overlay);
        tour.start();
    }

    void tourFinished() { prefs.edit().putBoolean("tour_done", true).apply(); }

    @Override protected void onStop() {
        stopPlayback();
        for (Screen s : screens.values()) s.stopPlayback();
        super.onStop();
    }
}
