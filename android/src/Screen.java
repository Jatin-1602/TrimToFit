package app.trimtofit;

import android.view.View;
import android.widget.*;

/** One full-screen page (Home or a tool). Builds its view once. */
abstract class Screen {
    static final String[] FORMATS = {"MP3", "M4A", "WAV", "FLAC", "OGG", "AAC"};
    static final String[] QUALITY = {"Match source", "128 kbps", "192 kbps", "256 kbps", "320 kbps"};
    static final int[] BITRATES = {0, 128000, 192000, 256000, 320000};
    final MainActivity a;
    final Ui ui;
    private View root;

    Screen(MainActivity activity) {
        a = activity;
        ui = activity.ui;
    }

    View view() {
        if (root == null) root = build();
        return root;
    }

    abstract View build();

    /** Called each time the screen is shown. */
    void shown() {}

    void busy(boolean on) {}

    void stopPlayback() {}

    /** Return true when Back was handled here (e.g. leaving a sub-page). */
    boolean back() { return false; }

    /** Views the tour can point at. */
    View target(String name) { return null; }

    /** Standard tool layout: top bar, scrolling body, and a fixed bottom action area. */
    final class Page {
        final LinearLayout root = ui.column(), body = ui.column(), bottom = ui.row();
        final LinearLayout bar;

        Page(String title, String subtitle, View... actions) {
            bar = ui.topBar(title, subtitle, a::back, actions);
            root.addView(bar);
            ScrollView scroll = new ScrollView(a);
            scroll.setFillViewport(true);
            body.setPadding(ui.dp(Ui.MARGIN), ui.dp(4), ui.dp(Ui.MARGIN), ui.dp(Ui.GAP));
            scroll.addView(body);
            root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
            bottom.setPadding(ui.dp(Ui.MARGIN), ui.dp(10), ui.dp(Ui.MARGIN), ui.dp(14));
            root.addView(bottom);
        }
    }

    /** A card showing the chosen file, tappable to choose another. */
    LinearLayout fileCard(String empty, Runnable choose) {
        LinearLayout card = ui.listRow("wave", empty, "Tap to choose an audio or video file", "", choose);
        card.setMinimumHeight(ui.dp(72));
        return card;
    }

    // ------------------------------------------------------------------ preview / save flow
    interface JobMaker { org.json.JSONObject job(SaveSheet.Choice choice) throws Exception; }

    private String lastSignature;
    private java.io.File lastFile;

    /** Run a job, or reuse the last result when nothing changed. */
    void render(String message, org.json.JSONObject job, java.util.List<?> inputs,
                java.util.function.Consumer<java.io.File> then) {
        String signature = job.toString() + inputs;
        if (signature.equals(lastSignature) && lastFile != null && ResultStore.readable(lastFile)) {
            a.output = lastFile;
            then.accept(lastFile);
            return;
        }
        a.run(message, job, inputs, r -> {
            lastSignature = signature;
            lastFile = r.media;
            then.accept(r.media);
        });
    }

    void preview(String message, SaveSheet.Choice choice, java.util.List<?> inputs, JobMaker maker) {
        try { render(message, maker.job(choice), inputs, f -> a.showResult(true)); }
        catch (Exception e) { a.error(e); }
    }

    void save(String message, SaveSheet.Choice choice, boolean showFormat, boolean allowSame, String sourceName,
              java.util.List<?> inputs, JobMaker maker) {
        SaveSheet.open(a, choice, showFormat, allowSame, sourceName, (c, share) -> {
            try {
                render(message, maker.job(c), inputs, f -> {
                    String name = c.name + "." + c.ext(allowSame, sourceName);
                    a.showResult(false);
                    if (share) a.share(f, name); else a.save(f, name);
                });
            } catch (Exception e) { a.error(e); }
        });
    }

    /** Preview + Save buttons in the page's bottom bar. */
    void previewSaveBar(Page page, Runnable preview, Runnable save) {
        ui.cell(page.bottom, ui.secondary("Preview", preview), 1);
        ui.cell(page.bottom, ui.primary("Save", save), 1.4f);
    }

    static String stem(String name) {
        return name.contains(".") ? name.substring(0, name.lastIndexOf('.')) : name;
    }

    static String[] concat(String first, String[] rest) {
        String[] out = new String[rest.length + 1];
        out[0] = first;
        System.arraycopy(rest, 0, out, 1, rest.length);
        return out;
    }
}
