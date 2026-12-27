package app.trimtofit;

import android.app.Dialog;
import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

/** Effects in a grouped accordion: each row shows its value and opens its control when tapped. */
final class EffectsSheet {
    static final String[] NORMALIZE = {"Off", "Streaming −14", "Podcast −16", "Broadcast −23"};
    static final double[] NORMALIZE_LUFS = {0, -14, -16, -23};
    static final String[] NOISE = {"Off", "Light", "Medium", "Strong"};
    static final String[] EQ = {"Off", "Bass boost", "Treble boost", "Voice clarity", "Low cut"};
    static final String[] EQ_KEYS = {"off", "bass", "treble", "voice", "lowcut"};
    static final String[] CHANNELS = {"Keep", "Mono", "Swap L/R"};
    static final String[] CHANNEL_KEYS = {"keep", "mono", "swap"};
    static final String[] RATES = {"Keep", "44100 Hz", "48000 Hz", "22050 Hz"};
    static final int[] RATE_VALUES = {0, 44100, 48000, 22050};

    double gain = 0, pitch = 0, tempo = 1, fadeIn = 0, fadeOut = 0;
    int normalize = 0, noise = 0, eq = 0, channels = 0, rate = 0;
    boolean echo, reverse, smooth;
    private final List<View> openPanels = new ArrayList<>();

    boolean active() { return !summary().isEmpty(); }

    List<String> summary() {
        List<String> on = new ArrayList<>();
        if (gain != 0) on.add(String.format(Locale.US, "Volume %+.1f dB", gain));
        if (normalize > 0) on.add("Normalise " + (int) NORMALIZE_LUFS[normalize] + " LUFS");
        if (noise > 0) on.add("Noise reduction " + NOISE[noise].toLowerCase(Locale.US));
        if (pitch != 0) on.add(String.format(Locale.US, "Pitch %+.1f", pitch));
        if (tempo != 1) on.add(String.format(Locale.US, "Speed %.2f×", tempo));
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

    void reset() {
        gain = pitch = fadeIn = fadeOut = 0;
        tempo = 1;
        normalize = noise = eq = channels = rate = 0;
        echo = reverse = smooth = false;
    }

    // ------------------------------------------------------------------ sheet
    void open(MainActivity a, Runnable onDone) {
        Ui ui = a.ui;
        openPanels.clear();
        LinearLayout body = ui.column();
        Dialog[] sheet = new Dialog[1];

        group(ui, body, "Loudness", true);
        accordion(ui, body, "Volume", () -> gain == 0 ? "Off" : String.format(Locale.US, "%+.1f dB", gain),
                row -> slider(ui, 80, (int) Math.round((gain + 20) * 2), v -> {
                    gain = v / 2.0 - 20; return String.format(Locale.US, "%+.1f dB", gain); }, row));
        accordion(ui, body, "Normalise", () -> NORMALIZE[normalize],
                row -> ui.chips(NORMALIZE, normalize, i -> { normalize = i; Ui.setRow(row, null, null, NORMALIZE[i]); }));

        group(ui, body, "Clean up", false);
        accordion(ui, body, "Noise reduction", () -> NOISE[noise],
                row -> ui.chips(NOISE, noise, i -> { noise = i; Ui.setRow(row, null, null, NOISE[i]); }));
        Switch smoothBox = ui.toggle("Smooth cuts (no clicks at joins)", smooth);
        smoothBox.setOnCheckedChangeListener((b, on) -> smooth = on);
        ui.add(body, smoothBox, 6);

        group(ui, body, "Tone", false);
        accordion(ui, body, "EQ", () -> EQ[eq],
                row -> ui.chips(EQ, eq, i -> { eq = i; Ui.setRow(row, null, null, EQ[i]); }));
        accordion(ui, body, "Pitch", () -> pitch == 0 ? "Off" : String.format(Locale.US, "%+.1f st", pitch),
                row -> slider(ui, 48, (int) Math.round((pitch + 12) * 2), v -> {
                    pitch = v / 2.0 - 12; return pitch == 0 ? "Off" : String.format(Locale.US, "%+.1f st", pitch); }, row));

        group(ui, body, "Time", false);
        accordion(ui, body, "Speed", () -> tempo == 1 ? "Normal" : String.format(Locale.US, "%.2f×", tempo),
                row -> slider(ui, 30, (int) Math.round((tempo - .5) / .05), v -> {
                    tempo = Math.round((.5 + v * .05) * 100) / 100.0;
                    return tempo == 1 ? "Normal" : String.format(Locale.US, "%.2f×", tempo); }, row));
        accordion(ui, body, "Fade in", () -> fadeIn == 0 ? "Off" : String.format(Locale.US, "%.1f s", fadeIn),
                row -> ui.stepper(fadeIn, .5, 0, 30, v -> v == 0 ? "Off" : String.format(Locale.US, "%.1f s", v),
                        v -> { fadeIn = v; Ui.setRow(row, null, null, v == 0 ? "Off" : String.format(Locale.US, "%.1f s", v)); }));
        accordion(ui, body, "Fade out", () -> fadeOut == 0 ? "Off" : String.format(Locale.US, "%.1f s", fadeOut),
                row -> ui.stepper(fadeOut, .5, 0, 30, v -> v == 0 ? "Off" : String.format(Locale.US, "%.1f s", v),
                        v -> { fadeOut = v; Ui.setRow(row, null, null, v == 0 ? "Off" : String.format(Locale.US, "%.1f s", v)); }));

        LinearLayout advanced = ui.column();
        TextView advHead = ui.text("Advanced  ›", 15, Ui.ACCENT, true);
        advHead.setPadding(0, ui.dp(14), 0, ui.dp(8));
        advHead.setOnClickListener(v -> {
            boolean show = advanced.getVisibility() != View.VISIBLE;
            advanced.setVisibility(show ? View.VISIBLE : View.GONE);
            advHead.setText(show ? "Advanced  ⌄" : "Advanced  ›");
        });
        ui.add(body, advHead, Ui.GAP - 10);
        boolean anyAdvanced = echo || reverse || channels > 0 || rate > 0;
        advanced.setVisibility(anyAdvanced ? View.VISIBLE : View.GONE);
        if (anyAdvanced) advHead.setText("Advanced  ⌄");
        Switch echoBox = ui.toggle("Echo", echo);
        echoBox.setOnCheckedChangeListener((b, on) -> echo = on);
        advanced.addView(echoBox);
        Switch reverseBox = ui.toggle("Reverse (play backwards)", reverse);
        reverseBox.setOnCheckedChangeListener((b, on) -> reverse = on);
        advanced.addView(reverseBox);
        accordion(ui, advanced, "Channels", () -> CHANNELS[channels],
                row -> ui.chips(CHANNELS, channels, i -> { channels = i; Ui.setRow(row, null, null, CHANNELS[i]); }));
        accordion(ui, advanced, "Sample rate", () -> RATES[rate],
                row -> ui.chips(RATES, rate, i -> { rate = i; Ui.setRow(row, null, null, RATES[i]); }));
        body.addView(advanced);

        ui.add(body, ui.primary("Done", () -> sheet[0].dismiss()), Ui.GAP);
        sheet[0] = ui.sheet("Effects", body, "Reset", () -> {
            reset();
            sheet[0].setOnDismissListener(null);
            sheet[0].dismiss();
            open(a, onDone);
        });
        sheet[0].setOnDismissListener(d -> onDone.run());
        sheet[0].show();
    }

    interface Value { String text(); }
    interface Control { View make(LinearLayout row); }
    interface Slide { String moved(int v); }

    private void group(Ui ui, LinearLayout body, String title, boolean first) {
        ui.add(body, ui.text(title, 13, Ui.MUTED, true), first ? 4 : Ui.GAP - 6);
    }

    /** A row with the current value; tapping opens its control (and closes the others). */
    private void accordion(Ui ui, LinearLayout parent, String title, Value value, Control control) {
        LinearLayout row = ui.listRow(null, title, null, value.text(), () -> {});
        row.setBackground(ui.pressable(0, 12));
        row.setPadding(0, ui.dp(4), 0, ui.dp(4));
        row.setMinimumHeight(ui.dp(52));
        View panel = control.make(row);
        panel.setVisibility(View.GONE);
        panel.setPadding(ui.dp(8), ui.dp(4), ui.dp(8), ui.dp(8));
        openPanels.add(panel);
        row.setOnClickListener(v -> {
            boolean show = panel.getVisibility() != View.VISIBLE;
            for (View p : openPanels) p.setVisibility(View.GONE);
            panel.setVisibility(show ? View.VISIBLE : View.GONE);
        });
        ui.add(parent, row, 0);
        ui.add(parent, panel, 0);
    }

    private View slider(Ui ui, int max, int value, Slide slide, LinearLayout row) {
        SeekBar bar = ui.seek(max, value);
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onProgressChanged(SeekBar s, int v, boolean user) { Ui.setRow(row, null, null, slide.moved(v)); }
            public void onStartTrackingTouch(SeekBar s) {}
            public void onStopTrackingTouch(SeekBar s) {}
        });
        return bar;
    }
}
