package app.trimtofit;

import android.app.AlertDialog;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

/** The Effects panel: same options as the desktop app. Values are kept between openings. */
final class EffectsSheet {
    static final String[] NORMALIZE = {"Off", "Streaming (-14 LUFS)", "Podcast (-16 LUFS)", "Broadcast (-23 LUFS)"};
    static final double[] NORMALIZE_LUFS = {0, -14, -16, -23};
    static final String[] NOISE = {"Off", "Light", "Medium", "Strong"};
    static final String[] EQ = {"Off", "Bass boost", "Treble boost", "Voice clarity", "Low cut (rumble)"};
    static final String[] EQ_KEYS = {"off", "bass", "treble", "voice", "lowcut"};
    static final String[] CHANNELS = {"Keep", "Mono", "Swap left/right"};
    static final String[] CHANNEL_KEYS = {"keep", "mono", "swap"};
    static final String[] RATES = {"Keep", "44100 Hz", "48000 Hz", "22050 Hz"};
    static final int[] RATE_VALUES = {0, 44100, 48000, 22050};

    // current values
    double gain = 0, pitch = 0, tempo = 1, fadeIn = 0, fadeOut = 0;
    int normalize = 0, noise = 0, eq = 0, channels = 0, rate = 0;
    boolean echo, reverse, smooth;

    boolean active() { return !summary().isEmpty(); }

    List<String> summary() {
        List<String> on = new ArrayList<>();
        if (gain != 0) on.add(String.format(Locale.US, "Volume %+.1f dB", gain));
        if (normalize > 0) on.add("Normalise " + (int) NORMALIZE_LUFS[normalize] + " LUFS");
        if (noise > 0) on.add("Noise reduction " + NOISE[noise].toLowerCase(Locale.US));
        if (pitch != 0) on.add(String.format(Locale.US, "Pitch %+.1f", pitch));
        if (tempo != 1) on.add(String.format(Locale.US, "Speed %.2fx", tempo));
        if (eq > 0) on.add(EQ[eq]);
        if (echo) on.add("Echo");
        if (reverse) on.add("Reverse");
        if (fadeIn > 0) on.add(String.format(Locale.US, "Fade in %.1f s", fadeIn));
        if (fadeOut > 0) on.add(String.format(Locale.US, "Fade out %.1f s", fadeOut));
        if (smooth) on.add("Smooth cuts");
        if (channels > 0) on.add(CHANNELS[channels]);
        if (rate > 0) on.add(RATES[rate]);
        return on;
    }

    /** Fields named like trimtofit.core.effects.Effects. */
    JSONObject toJson() throws Exception {
        JSONObject fx = new JSONObject();
        fx.put("gain_db", gain);
        if (normalize > 0) fx.put("normalize", NORMALIZE_LUFS[normalize]);
        fx.put("noise", noise);
        fx.put("pitch", pitch);
        fx.put("tempo", tempo);
        fx.put("eq", EQ_KEYS[eq]);
        fx.put("echo", echo);
        fx.put("reverse", reverse);
        fx.put("fade_in", Math.round(fadeIn * 1000));
        fx.put("fade_out", Math.round(fadeOut * 1000));
        fx.put("smooth_cuts", smooth);
        fx.put("channels", CHANNEL_KEYS[channels]);
        if (rate > 0) fx.put("sample_rate", RATE_VALUES[rate]);
        return fx;
    }

    /** Open the panel; onDone runs after the user taps Done. */
    void open(MainActivity a, Runnable onDone) {
        Ui ui = a.ui;
        LinearLayout body = ui.column();
        body.setPadding(ui.dp(18), ui.dp(8), ui.dp(18), ui.dp(8));
        SeekBar gainBar = slider(ui, body, "Volume", 80, (int) Math.round((gain + 20) * 2),
                v -> String.format(Locale.US, "%+.1f dB", v / 2.0 - 20), "Louder or quieter");
        SeekBar pitchBar = slider(ui, body, "Pitch", 48, (int) Math.round((pitch + 12) * 2),
                v -> String.format(Locale.US, "%+.1f semitones", v / 2.0 - 12), "Higher or lower notes, same speed");
        SeekBar tempoBar = slider(ui, body, "Speed", 30, (int) Math.round((tempo - .5) / .05),
                v -> String.format(Locale.US, "%.2fx", .5 + v * .05), "Faster or slower, same pitch");
        LinearLayout fades = ui.row();
        EditText in = ui.input("0", true), out = ui.input("0", true);
        in.setText(fadeIn == 0 ? "" : String.valueOf(fadeIn));
        out.setText(fadeOut == 0 ? "" : String.valueOf(fadeOut));
        in.setHint("Fade in (s)");
        out.setHint("Fade out (s)");
        ui.cell(fades, in, 1);
        ui.cell(fades, out, 1);
        ui.add(body, ui.hint("Fades, in seconds"), 12);
        ui.add(body, fades, 4);
        CheckBox smoothBox = ui.check("Smooth cuts (no clicks at joins)", smooth);
        ui.add(body, smoothBox, 4);
        Spinner normalizeBox = labelled(ui, body, "Normalise loudness", NORMALIZE, normalize);
        Spinner noiseBox = labelled(ui, body, "Noise reduction", NOISE, noise);
        Spinner eqBox = labelled(ui, body, "EQ", EQ, eq);
        Spinner channelBox = labelled(ui, body, "Channels", CHANNELS, channels);
        Spinner rateBox = labelled(ui, body, "Sample rate", RATES, rate);
        LinearLayout checks = ui.row();
        CheckBox echoBox = ui.check("Echo", echo), reverseBox = ui.check("Reverse", reverse);
        ui.cell(checks, echoBox, 1);
        ui.cell(checks, reverseBox, 1);
        ui.add(body, checks, 8);
        ScrollView scroll = new ScrollView(a);
        scroll.addView(body);

        AlertDialog dialog = new AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Effects").setView(scroll)
                .setNegativeButton("Reset", null)
                .setPositiveButton("Done", null).create();
        dialog.setOnShowListener(d -> {
            dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener(v -> {
                gainBar.setProgress(40); pitchBar.setProgress(24); tempoBar.setProgress(10);
                in.setText(""); out.setText(""); smoothBox.setChecked(false);
                normalizeBox.setSelection(0); noiseBox.setSelection(0); eqBox.setSelection(0);
                channelBox.setSelection(0); rateBox.setSelection(0);
                echoBox.setChecked(false); reverseBox.setChecked(false);
            });
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
                double fi = seconds(in), fo = seconds(out);
                if (fi < 0 || fo < 0) { a.toast("Fades must be numbers of seconds, like 1.5"); return; }
                gain = gainBar.getProgress() / 2.0 - 20;
                pitch = pitchBar.getProgress() / 2.0 - 12;
                tempo = Math.round((.5 + tempoBar.getProgress() * .05) * 100) / 100.0;
                fadeIn = fi; fadeOut = fo;
                smooth = smoothBox.isChecked();
                normalize = normalizeBox.getSelectedItemPosition();
                noise = noiseBox.getSelectedItemPosition();
                eq = eqBox.getSelectedItemPosition();
                channels = channelBox.getSelectedItemPosition();
                rate = rateBox.getSelectedItemPosition();
                echo = echoBox.isChecked();
                reverse = reverseBox.isChecked();
                dialog.dismiss();
                onDone.run();
            });
        });
        dialog.show();
    }

    private static double seconds(EditText e) {
        String t = e.getText().toString().trim().replace(',', '.');
        if (t.isEmpty()) return 0;
        try {
            double v = Double.parseDouble(t);
            return v >= 0 && v <= 600 ? v : -1;
        } catch (NumberFormatException x) { return -1; }
    }

    interface Label { String text(int value); }

    private static SeekBar slider(Ui ui, LinearLayout body, String name, int max, int value, Label label, String tip) {
        TextView title = ui.text(name + ":  " + label.text(value), 15, Ui.TEXT, false);
        ui.add(body, title, 10);
        SeekBar bar = ui.seek(max, value);
        bar.setTooltipText(tip);
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int v, boolean user) { title.setText(name + ":  " + label.text(v)); }
            public void onStartTrackingTouch(SeekBar s) {}
            public void onStopTrackingTouch(SeekBar s) {}
        });
        ui.add(body, bar, 0);
        return bar;
    }

    private static Spinner labelled(Ui ui, LinearLayout body, String name, String[] values, int selected) {
        ui.add(body, ui.hint(name), 10);
        Spinner s = ui.spinner(values, selected);
        ui.add(body, s, 4);
        return s;
    }
}
