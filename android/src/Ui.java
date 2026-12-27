package app.trimtofit;

import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import java.util.Locale;

/** Colours and small builders so every screen looks the same as the desktop app. */
final class Ui {
    static final int BG = 0xff1e1f22, PANEL = 0xff2b2d31, PANEL2 = 0xff34373c, TEXT = 0xfff0f0f0,
            MUTED = 0xff9aa0a6, ACCENT = 0xff3b8ed0, GREEN = 0xff2f7d32, RED = 0xffe0645c,
            WAVE = 0xff5aa9e6, YELLOW = 0xfff5b942;
    final Context c;

    Ui(Context context) { c = context; }

    int dp(float n) { return Math.round(c.getResources().getDisplayMetrics().density * n); }

    GradientDrawable box(int color, float radius) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(radius));
        return bg;
    }

    LinearLayout column() {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        return l;
    }

    LinearLayout row() {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.HORIZONTAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }

    LinearLayout card() {
        LinearLayout l = column();
        l.setBackground(box(PANEL, 14));
        l.setPadding(dp(14), dp(12), dp(14), dp(14));
        return l;
    }

    TextView text(String value, float size, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(value);
        t.setTextColor(color);
        t.setTextSize(size);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }

    TextView title(String value) { return text(value, 17, TEXT, true); }

    TextView hint(String value) { return text(value, 13, MUTED, false); }

    Button button(String label, int color, Runnable click) {
        Button b = new Button(c);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setTextColor(color == PANEL2 ? TEXT : 0xffffffff);
        b.setBackground(box(color, 10));
        b.setPadding(dp(10), dp(6), dp(10), dp(6));
        b.setMinHeight(dp(46));
        b.setMinimumHeight(dp(46));
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setStateListAnimator(null);
        b.setOnClickListener(v -> click.run());
        return b;
    }

    Button primary(String label, Runnable click) { return button(label, ACCENT, click); }

    Button plain(String label, Runnable click) { return button(label, PANEL2, click); }

    /** A small square button with a symbol, and a tooltip shown on long-press. */
    Button icon(String symbol, String tip, Runnable click) {
        Button b = plain(symbol, click);
        b.setTextSize(18);
        b.setPadding(0, 0, 0, 0);
        b.setContentDescription(tip);
        b.setTooltipText(tip);
        return b;
    }

    Spinner spinner(String[] values, int selected) {
        Spinner s = new Spinner(c);
        ArrayAdapter<String> a = new ArrayAdapter<String>(c, android.R.layout.simple_spinner_item, values) {
            @Override public View getView(int pos, View convert, ViewGroup parent) {
                TextView t = (TextView) super.getView(pos, convert, parent);
                t.setTextColor(TEXT);
                t.setTextSize(15);
                return t;
            }
        };
        a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        s.setAdapter(a);
        s.setSelection(selected);
        s.setBackground(box(PANEL2, 10));
        s.setPadding(dp(8), 0, dp(8), 0);
        s.setMinimumHeight(dp(46));
        return s;
    }

    EditText input(String hint, boolean number) {
        EditText t = new EditText(c);
        t.setTextColor(TEXT);
        t.setHintTextColor(MUTED);
        t.setHint(hint);
        t.setTextSize(16);
        t.setSingleLine(true);
        t.setInputType(number ? InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL
                : InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        t.setBackground(box(PANEL2, 10));
        t.setPadding(dp(12), dp(10), dp(12), dp(10));
        return t;
    }

    CheckBox check(String label, boolean on) {
        CheckBox b = new CheckBox(c);
        b.setText(label);
        b.setTextColor(TEXT);
        b.setTextSize(15);
        b.setChecked(on);
        b.setButtonTintList(ColorStateList.valueOf(ACCENT));
        return b;
    }

    SeekBar seek(int max, int value) {
        SeekBar s = new SeekBar(c);
        s.setMax(max);
        s.setProgress(value);
        s.setProgressTintList(ColorStateList.valueOf(ACCENT));
        s.setThumbTintList(ColorStateList.valueOf(ACCENT));
        s.setMinimumHeight(dp(40));
        return s;
    }

    /** Add a full-width child with a top margin. */
    View add(LinearLayout parent, View child, int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = dp(top);
        parent.addView(child, p);
        return child;
    }

    /** Add a child to a row: weight 0 means a fixed square of 46dp. */
    View cell(LinearLayout row, View child, float weight) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(weight == 0 ? dp(46) : 0, -2, weight);
        if (row.getChildCount() > 0) p.leftMargin = dp(6);
        row.addView(child, p);
        return child;
    }

    static String time(long ms) {
        ms = Math.max(0, ms);
        long h = ms / 3600000, m = ms / 60000 % 60, s = ms / 1000 % 60, f = ms % 1000;
        return h > 0 ? String.format(Locale.US, "%d:%02d:%02d.%03d", h, m, s, f)
                : String.format(Locale.US, "%d:%02d.%03d", m, s, f);
    }

    /** 1:02.3 (tenths) for compact displays. */
    static String shortTime(long ms) {
        ms = Math.max(0, ms);
        long h = ms / 3600000, m = ms / 60000 % 60, s = ms / 1000 % 60, t = ms / 100 % 10;
        return h > 0 ? String.format(Locale.US, "%d:%02d:%02d.%d", h, m, s, t)
                : String.format(Locale.US, "%d:%02d.%d", m, s, t);
    }

    static String length(long ms) {
        double s = ms / 1000.0;
        if (s < 60) return String.format(Locale.US, "%.1f s", s);
        return String.format(Locale.US, "%d:%04.1f", (long) (s / 60), s % 60);
    }

    /** Parse 10.5, 1:02.250 or 1:02:03.25 into milliseconds; -1 when invalid. */
    static long parseTime(String text) {
        text = text.trim();
        if (!text.matches("(\\d+:){0,2}\\d+(\\.\\d{1,3})?")) return -1;
        String[] parts = text.split(":");
        double total = 0;
        for (int i = 0; i < parts.length; i++) {
            double v = Double.parseDouble(parts[i]);
            if (i > 0 && v >= 60) return -1;
            total = total * 60 + v;
        }
        return Math.round(total * 1000);
    }
}
