package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

/** Convert a file, or pull the sound out of a video. Also changes speed. */
final class ConvertScreen extends Screen {
    private MainActivity.Picked file;
    private TextView name, speedLabel;
    private SeekBar speed;
    private Output output;
    private Button choose, run;

    ConvertScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout body = ui.column();
        LinearLayout card = ui.card();
        choose = ui.primary("Choose audio or video", () -> a.pick(false, list -> {
            file = list.get(0);
            name.setText(file.name);
        }));
        card.addView(choose);
        name = ui.hint("No file chosen");
        ui.add(card, name, 6);
        output = new Output(card, false, 14);
        speedLabel = ui.text("Speed: 1.00x (unchanged)", 15, Ui.TEXT, false);
        ui.add(card, speedLabel, 14);
        speed = ui.seek(30, 10);
        speed.setTooltipText("Faster or slower without changing the pitch");
        speed.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int v, boolean u) {
                double f = .5 + v * .05;
                speedLabel.setText(String.format(Locale.US, "Speed: %.2fx%s", f, v == 10 ? " (unchanged)" : ""));
            }
            public void onStartTrackingTouch(SeekBar s) {}
            public void onStopTrackingTouch(SeekBar s) {}
        });
        ui.add(card, speed, 0);
        ui.add(body, card, 0);
        ui.add(body, ui.hint("MP3 plays everywhere. M4A suits iPhones. FLAC and WAV keep full quality "
                + "but are large. Quality 'Match source' avoids bigger files without a benefit."), 10);
        run = ui.primary("Convert", this::convert);
        ui.add(body, run, 14);
        return page(body);
    }

    @Override void busy(boolean on) {
        if (run == null) return;
        choose.setEnabled(!on);
        run.setEnabled(!on);
        speed.setEnabled(!on);
        output.enable(!on);
    }

    private void convert() {
        if (file == null) { a.toast("Choose a file first."); return; }
        try {
            double factor = Math.round((.5 + speed.getProgress() * .05) * 100) / 100.0;
            JSONObject job = new JSONObject().put("title", file.name);
            if (factor != 1.0) job.put("mode", "speed").put("speed", factor).put("suffix", "_speed");
            else job.put("mode", "convert");
            output.apply(job, file.name);
            List<Object> inputs = new ArrayList<>();
            inputs.add(file);
            a.run("Converting…", job, inputs, r -> a.toast("Done. Play it or tap Save as…"));
        } catch (Exception e) { a.error(e); }
    }
}
