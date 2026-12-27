package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONObject;

/** Change the format, or pull the sound out of a video. */
final class ConvertScreen extends Screen {
    private static final String[] HINTS = {"Plays everywhere", "Good for iPhone and Apple Music",
            "Full quality, large file", "Lossless, smaller than WAV", "Open format, small files", "Small, for streaming"};
    private MainActivity.Picked file;
    private LinearLayout fileRow;
    private final SaveSheet.Choice choice = new SaveSheet.Choice();
    private TextView hint;
    private Page page;

    ConvertScreen(MainActivity a) { super(a); }

    @Override View build() {
        page = new Page("Convert", "Change format or get a video's sound");
        fileRow = fileCard("Choose a file", this::choose);
        page.body.addView(fileRow);
        ui.add(page.body, ui.section("Convert to"), Ui.GAP);
        choice.format = 0;
        hint = ui.caption(HINTS[0]);
        ui.add(page.body, ui.chips(FORMATS, 0, i -> { choice.format = i; hint.setText(HINTS[i]); }), 12);
        ui.add(page.body, hint, 10);
        ui.add(page.body, ui.caption("Quality and the file name are chosen when you save."), Ui.GAP);
        previewSaveBar(page, () -> { if (ready()) preview("Converting…", choice, inputs(), this::job); },
                () -> { if (ready()) save("Converting…", choice, false, false, file.name, inputs(), this::job); });
        return page.root;
    }

    private void choose() {
        a.pick(false, list -> {
            file = list.get(0);
            choice.name = stem(file.name);
            Ui.setRow(fileRow, file.name, "Tap to choose another file", "");
        });
    }

    private boolean ready() {
        if (file == null) { a.toast("Choose a file first."); return false; }
        return true;
    }

    private List<Object> inputs() {
        List<Object> list = new ArrayList<>();
        list.add(file);
        return list;
    }

    private JSONObject job(SaveSheet.Choice c) throws Exception {
        JSONObject job = new JSONObject().put("mode", "convert").put("title", file.name)
                .put("format", c.ext(false, file.name));
        if (c.bitrate() > 0) job.put("bitrate", c.bitrate());
        return job;
    }

    @Override void busy(boolean on) { if (page != null) page.bottom.setAlpha(on ? .5f : 1); }
}
