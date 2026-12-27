package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.Locale;
import org.json.JSONObject;

/** One tab of the app. Builds its view once. */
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

    void shown() {}

    void busy(boolean on) {}

    void stopPlayback() {}

    /** Views the tour can point at. */
    View target(String name) { return null; }

    /** A scrolling page with standard padding. */
    ScrollView page(LinearLayout body) {
        ScrollView scroll = new ScrollView(a);
        scroll.setFillViewport(true);
        body.setPadding(ui.dp(14), ui.dp(6), ui.dp(14), ui.dp(24));
        scroll.addView(body);
        return scroll;
    }

    /** Format and quality pickers in one row. */
    final class Output {
        final Spinner format, quality;
        final boolean same;

        Output(LinearLayout parent, boolean sameAsSource, int top) {
            same = sameAsSource;
            String[] values = sameAsSource ? concat("Same as source", FORMATS) : FORMATS;
            LinearLayout labels = ui.row();
            ui.cell(labels, ui.hint("Format"), 1);
            ui.cell(labels, ui.hint("Quality"), 1);
            ui.add(parent, labels, top);
            LinearLayout row = ui.row();
            format = ui.spinner(values, 0);
            quality = ui.spinner(QUALITY, 0);
            format.setTooltipText("File type to save. 'Same as source' keeps the original type");
            quality.setTooltipText("Bitrate for MP3/M4A/AAC. 'Match source' keeps the original quality");
            ui.cell(row, format, 1);
            ui.cell(row, quality, 1);
            ui.add(parent, row, 4);
        }

        String ext(String sourceName) {
            String choice = format.getSelectedItem().toString();
            if (choice.startsWith("Same")) {
                String ext = sourceName == null ? "" : sourceName.substring(sourceName.lastIndexOf('.') + 1)
                        .toLowerCase(Locale.US);
                for (String f : FORMATS) if (f.toLowerCase(Locale.US).equals(ext)) return ext;
                return "mp3";
            }
            return choice.toLowerCase(Locale.US);
        }

        void apply(JSONObject job, String sourceName) throws Exception {
            job.put("format", ext(sourceName));
            int bitrate = BITRATES[quality.getSelectedItemPosition()];
            if (bitrate > 0) job.put("bitrate", bitrate);
        }

        void enable(boolean on) {
            format.setEnabled(on);
            quality.setEnabled(on);
        }
    }

    static String[] concat(String first, String[] rest) {
        String[] out = new String[rest.length + 1];
        out[0] = first;
        System.arraycopy(rest, 0, out, 1, rest.length);
        return out;
    }
}
