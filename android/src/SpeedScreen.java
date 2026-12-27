package app.trimtofit;

import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

/** Faster or slower without changing the pitch. */
final class SpeedScreen extends Screen {
    private static final double[] PRESETS = {.75, 1.25, 1.5, 2};
    private MainActivity.Picked file;
    private LinearLayout fileRow;
    private final SaveSheet.Choice choice = new SaveSheet.Choice();
    private double speed = 1.25;
    private TextView readout;
    private SeekBar slider;
    private Page page;

    SpeedScreen(MainActivity a) { super(a); }

    @Override View build() {
        page = new Page("Speed", "Faster or slower, same pitch");
        fileRow = fileCard("Choose a file", this::choose);
        page.body.addView(fileRow);
        readout = ui.text("", 44, Ui.TEXT, true);
        readout.setGravity(Gravity.CENTER);
        ui.add(page.body, readout, Ui.GAP + 8);
        TextView sub = ui.caption("0.5× is half speed · 2× is double speed");
        sub.setGravity(Gravity.CENTER);
        page.body.addView(sub);
        slider = ui.seek(30, (int) Math.round((speed - .5) / .05));
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int v, boolean user) { speed = Math.round((.5 + v * .05) * 100) / 100.0; show(); }
            public void onStartTrackingTouch(SeekBar s) {}
            public void onStopTrackingTouch(SeekBar s) {}
        });
        ui.add(page.body, slider, 16);
        String[] labels = new String[PRESETS.length];
        for (int i = 0; i < PRESETS.length; i++) labels[i] = String.format(Locale.US, "%s×", trim(PRESETS[i]));
        Ui.Flow presets = ui.chips(labels, 1, i -> slider.setProgress((int) Math.round((PRESETS[i] - .5) / .05)));
        ui.add(page.body, presets, 16);
        show();
        previewSaveBar(page, () -> { if (ready()) preview("Changing speed…", choice, inputs(), this::job); },
                () -> { if (ready()) save("Changing speed…", choice, true, true, file.name, inputs(), this::job); });
        return page.root;
    }

    private static String trim(double v) {
        String s = String.format(Locale.US, "%.2f", v);
        return s.replaceAll("0+$", "").replaceAll("\\.$", "");
    }

    private void show() { readout.setText(trim(speed) + "×"); }

    private void choose() {
        a.pick(false, list -> {
            file = list.get(0);
            choice.name = stem(file.name) + "_speed";
            Ui.setRow(fileRow, file.name, "Tap to choose another file", "");
        });
    }

    private boolean ready() {
        if (file == null) { a.toast("Choose a file first."); return false; }
        if (speed == 1) { a.toast("Choose a speed other than 1×."); return false; }
        return true;
    }

    private List<Object> inputs() {
        List<Object> list = new ArrayList<>();
        list.add(file);
        return list;
    }

    private JSONObject job(SaveSheet.Choice c) throws Exception {
        JSONObject job = new JSONObject().put("mode", "speed").put("title", file.name).put("speed", speed)
                .put("suffix", "_speed").put("format", c.ext(true, file.name));
        if (c.bitrate() > 0) job.put("bitrate", c.bitrate());
        return job;
    }

    @Override void busy(boolean on) { if (page != null) page.bottom.setAlpha(on ? .5f : 1); }
}
