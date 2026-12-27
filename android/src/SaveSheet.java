package app.trimtofit;

import android.app.Dialog;
import android.text.InputType;
import android.view.View;
import android.widget.*;
import java.util.Locale;

/** Name, format and quality, then Save to phone or Share. Remembers the last choices. */
final class SaveSheet {
    interface Done { void done(Choice choice, boolean share); }

    /** The output choice, also used for Preview so a later Save can reuse the render. */
    static final class Choice {
        int format;     // index into the shown list (0 = Same as source when allowed)
        int quality;    // index into Screen.QUALITY
        String name = "";

        String ext(boolean allowSame, String sourceName) {
            String[] list = allowSame ? Screen.concat("Same as source", Screen.FORMATS) : Screen.FORMATS;
            String pick = list[Math.min(format, list.length - 1)];
            if (pick.startsWith("Same")) {
                String ext = sourceName == null ? "" : sourceName.substring(sourceName.lastIndexOf('.') + 1)
                        .toLowerCase(Locale.US);
                for (String f : Screen.FORMATS) if (f.toLowerCase(Locale.US).equals(ext)) return ext;
                return "mp3";
            }
            return pick.toLowerCase(Locale.US);
        }

        int bitrate() { return Screen.BITRATES[quality]; }
    }

    static final String[] HINTS = {"Keeps the original type", "Plays everywhere", "Good for iPhone and Apple Music",
            "Full quality, large file", "Lossless, smaller than WAV", "Open format, small files", "Small, for streaming"};

    static void open(MainActivity a, Choice choice, boolean showFormat, boolean allowSame, String sourceName, Done done) {
        Ui ui = a.ui;
        LinearLayout body = ui.column();
        body.addView(ui.caption("File name"));
        EditText name = ui.input("Name", InputType.TYPE_CLASS_TEXT);
        name.setText(choice.name);
        name.setSelectAllOnFocus(true);
        ui.add(body, name, 6);

        TextView hint = ui.caption("");
        if (showFormat) {
            ui.add(body, ui.caption("Format"), 18);
            String[] labels = allowSame ? Screen.concat("Same", Screen.FORMATS) : Screen.FORMATS;
            int offset = allowSame ? 0 : 1;
            hint.setText(HINTS[Math.min(HINTS.length - 1, choice.format + offset)]);
            ui.add(body, ui.chips(labels, choice.format, i -> {
                choice.format = i;
                hint.setText(HINTS[Math.min(HINTS.length - 1, i + offset)]);
            }), 8);
            ui.add(body, hint, 8);
        }

        LinearLayout qualityRow = ui.listRow(null, "Quality", null, Screen.QUALITY[choice.quality], () -> {});
        qualityRow.setBackground(ui.pressable(0, 12));
        qualityRow.setPadding(0, ui.dp(4), 0, ui.dp(4));
        Ui.Flow qualityChips = ui.chips(Screen.QUALITY, choice.quality, i -> {
            choice.quality = i;
            Ui.setRow(qualityRow, null, null, Screen.QUALITY[i]);
        });
        qualityChips.setVisibility(View.GONE);
        qualityRow.setOnClickListener(v -> qualityChips.setVisibility(
                qualityChips.getVisibility() == View.VISIBLE ? View.GONE : View.VISIBLE));
        ui.add(body, qualityRow, 18);
        ui.add(body, qualityChips, 10);
        ui.add(body, ui.caption("'Match source' keeps the original bitrate (MP3, M4A, AAC)."), 8);

        LinearLayout buttons = ui.row();
        Dialog[] sheet = new Dialog[1];
        Runnable finish = () -> {
            String n = name.getText().toString().trim().replaceAll("[\\\\/:*?\"<>|]", "_");
            choice.name = n.isEmpty() ? "audio" : n;
        };
        ui.cell(buttons, ui.iconText("share", "Share", false, () -> {
            finish.run(); sheet[0].dismiss(); done.done(choice, true);
        }), 1);
        ui.cell(buttons, ui.iconText("save", "Save to phone", true, () -> {
            finish.run(); sheet[0].dismiss(); done.done(choice, false);
        }), 1.4f);
        ui.add(body, buttons, Ui.GAP);
        sheet[0] = ui.sheet("Save", body, null, null);
        sheet[0].show();
    }
}
