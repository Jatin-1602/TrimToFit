package app.trimtofit;

import android.app.Dialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.text.InputType;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Design tokens and the small set of components every screen is built from. */
final class Ui {
    // colours (same palette as the desktop app)
    static final int BG = 0xff1e1f22, SURFACE = 0xff2b2d31, RAISED = 0xff34373c, TEXT = 0xfff0f0f0,
            MUTED = 0xff9aa0a6, ACCENT = 0xff3b8ed0, ACCENT_SOFT = 0xff1f3a52, RED = 0xffe0645c,
            GREEN = 0xff43c07f, WAVE = 0xff5aa9e6, YELLOW = 0xfff5b942, LINE = 0xff3a3d42;
    // spacing (8 dp grid)
    static final int MARGIN = 20, GAP = 24, S = 8;
    final Context c;

    Ui(Context context) { c = context; }

    int dp(float n) { return Math.round(c.getResources().getDisplayMetrics().density * n); }

    // ------------------------------------------------------------------ basics
    GradientDrawable box(int color, float radius) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(radius));
        return bg;
    }

    Drawable pressable(int color, float radius) {
        GradientDrawable mask = box(0xffffffff, radius);
        return new RippleDrawable(ColorStateList.valueOf(0x30ffffff), color == 0 ? null : box(color, radius), mask);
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
        l.setBackground(box(SURFACE, 16));
        l.setPadding(dp(16), dp(14), dp(16), dp(14));
        return l;
    }

    TextView text(String value, float sp, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(value);
        t.setTextColor(color);
        t.setTextSize(sp);
        if (bold) t.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        return t;
    }

    TextView title(String v) { return text(v, 22, TEXT, true); }

    TextView section(String v) { return text(v, 15, TEXT, true); }

    TextView body(String v) { return text(v, 15, TEXT, false); }

    TextView caption(String v) { return text(v, 13, MUTED, false); }

    TextView oneLine(TextView t) {
        t.setSingleLine(true);
        t.setEllipsize(TextUtils.TruncateAt.END);
        return t;
    }

    View space(int dpHeight) {
        View v = new View(c);
        v.setLayoutParams(new LinearLayout.LayoutParams(1, dp(dpHeight)));
        return v;
    }

    /** Add a full-width child with a top margin (dp). */
    View add(LinearLayout parent, View child, int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
        p.topMargin = dp(top);
        parent.addView(child, p);
        return child;
    }

    /** Add a child to a row with a weight (0 = wrap content). */
    View cell(LinearLayout row, View child, float weight) {
        LinearLayout.LayoutParams p = weight == 0 ? new LinearLayout.LayoutParams(-2, -2)
                : new LinearLayout.LayoutParams(0, -2, weight);
        if (row.getChildCount() > 0) p.leftMargin = dp(S);
        p.gravity = Gravity.CENTER_VERTICAL;
        row.addView(child, p);
        return child;
    }

    // ------------------------------------------------------------------ buttons
    private Button baseButton(String label, int bg, int fg) {
        Button b = new Button(c);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        b.setTextColor(fg);
        b.setBackground(pressable(bg, 14));
        b.setMinHeight(dp(52));
        b.setMinimumHeight(dp(52));
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setPadding(dp(16), 0, dp(16), 0);
        b.setStateListAnimator(null);
        b.setMaxLines(1);
        // Shrink the label to fit (large system text, narrow phones) instead of cutting it off.
        b.setAutoSizeTextTypeUniformWithConfiguration(11, 16, 1, android.util.TypedValue.COMPLEX_UNIT_SP);
        return b;
    }

    Button primary(String label, Runnable click) {
        Button b = baseButton(label, ACCENT, 0xffffffff);
        b.setOnClickListener(v -> click.run());
        return b;
    }

    Button secondary(String label, Runnable click) {
        Button b = baseButton(label, RAISED, TEXT);
        b.setOnClickListener(v -> click.run());
        return b;
    }

    /** Button with an icon and a label (used in result panels and chips rows). */
    Button iconText(String icon, String label, boolean filled, Runnable click) {
        Button b = baseButton(label, filled ? ACCENT : RAISED, filled ? 0xffffffff : TEXT);
        b.setAutoSizeTextTypeUniformWithConfiguration(10, 14, 1, android.util.TypedValue.COMPLEX_UNIT_SP);
        b.setMinHeight(dp(44));
        b.setMinimumHeight(dp(44));
        b.setPadding(dp(12), 0, dp(14), 0);
        b.setCompoundDrawablesRelative(new Icons(icon, filled ? 0xffffffff : TEXT, dp(18)), null, null, null);
        b.setCompoundDrawablePadding(dp(6));
        b.setOnClickListener(v -> click.run());
        return b;
    }

    /** 48 dp round icon button with a tooltip. */
    ImageButton icon(String name, String tip, Runnable click) {
        ImageButton b = new ImageButton(c);
        b.setImageDrawable(new Icons(name, TEXT, dp(24)));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x30ffffff), null, null));
        b.setContentDescription(tip);
        b.setTooltipText(tip);
        b.setMinimumWidth(dp(48));
        b.setMinimumHeight(dp(48));
        b.setOnClickListener(v -> click.run());
        b.setLayoutParams(new LinearLayout.LayoutParams(dp(48), dp(48)));
        return b;
    }

    /** Big round play button. */
    ImageButton roundPlay(Runnable click) {
        ImageButton b = new ImageButton(c);
        b.setImageDrawable(new Icons("play", 0xffffffff, dp(28)));
        GradientDrawable circle = new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);
        circle.setColor(ACCENT);
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x40ffffff), circle, null));
        b.setContentDescription("Play or pause");
        b.setTooltipText("Play or pause");
        b.setOnClickListener(v -> click.run());
        return b;
    }

    // ------------------------------------------------------------------ bars and rows
    /** Top app bar: optional back arrow, title and subtitle, then action icons. */
    LinearLayout topBar(String title, String subtitle, Runnable back, View... actions) {
        LinearLayout bar = row();
        bar.setPadding(dp(back == null ? MARGIN : 4), dp(8), dp(8), dp(8));
        bar.setMinimumHeight(dp(64));
        if (back != null) bar.addView(icon("back", "Back", back));
        LinearLayout titles = column();
        titles.setPadding(dp(back == null ? 0 : 4), 0, 0, 0);
        TextView t = oneLine(text(title, back == null ? 24 : 19, TEXT, true));
        t.setTag("title");
        titles.addView(t);
        TextView sub = oneLine(caption(subtitle == null ? "" : subtitle));
        sub.setTag("subtitle");
        sub.setVisibility(subtitle == null || subtitle.isEmpty() ? View.GONE : View.VISIBLE);
        titles.addView(sub);
        bar.addView(titles, new LinearLayout.LayoutParams(0, -2, 1));
        for (View a : actions) bar.addView(a);
        return bar;
    }

    static void setSubtitle(LinearLayout bar, String text) {
        TextView sub = bar.findViewWithTag("subtitle");
        if (sub == null) return;
        sub.setText(text);
        sub.setVisibility(text == null || text.isEmpty() ? View.GONE : View.VISIBLE);
    }

    static void setTitle(LinearLayout bar, String text) {
        TextView t = bar.findViewWithTag("title");
        if (t != null) t.setText(text);
    }

    /** Tappable row: optional icon, title + subtitle, value on the right, chevron. */
    LinearLayout listRow(String iconName, String title, String subtitle, String value, Runnable click) {
        LinearLayout r = row();
        r.setPadding(dp(16), dp(10), dp(8), dp(10));
        r.setMinimumHeight(dp(60));
        r.setBackground(pressable(SURFACE, 14));
        if (iconName != null) {
            ImageView i = new ImageView(c);
            i.setImageDrawable(new Icons(iconName, TEXT, dp(22)));
            r.addView(i, new LinearLayout.LayoutParams(dp(24), dp(24)));
        }
        LinearLayout texts = column();
        texts.setPadding(dp(iconName == null ? 0 : 14), 0, dp(8), 0);
        TextView t = oneLine(body(title));
        t.setTag("title");
        texts.addView(t);
        TextView sub = oneLine(caption(subtitle == null ? "" : subtitle));
        sub.setTag("subtitle");
        sub.setVisibility(subtitle == null ? View.GONE : View.VISIBLE);
        texts.addView(sub);
        r.addView(texts, new LinearLayout.LayoutParams(0, -2, 1));
        TextView v = oneLine(text(value == null ? "" : value, 14, MUTED, false));
        v.setTag("value");
        v.setMaxWidth(dp(150));
        r.addView(v);
        ImageView chev = new ImageView(c);
        chev.setImageDrawable(new Icons("chevron", MUTED, dp(18)));
        r.addView(chev, new LinearLayout.LayoutParams(dp(28), dp(28)));
        r.setOnClickListener(v2 -> click.run());
        return r;
    }

    static void setRow(LinearLayout row, String title, String subtitle, String value) {
        TextView t = row.findViewWithTag("title"), s = row.findViewWithTag("subtitle"), v = row.findViewWithTag("value");
        if (title != null && t != null) t.setText(title);
        if (s != null) {
            s.setText(subtitle == null ? "" : subtitle);
            s.setVisibility(subtitle == null || subtitle.isEmpty() ? View.GONE : View.VISIBLE);
        }
        if (value != null && v != null) v.setText(value);
    }

    // ------------------------------------------------------------------ choices
    interface Pick { void picked(int index); }

    /** Single-choice chips that wrap onto more lines when needed. */
    Flow chips(String[] labels, int selected, Pick pick) {
        Flow flow = new Flow(c, dp(8));
        List<TextView> all = new ArrayList<>();
        for (int i = 0; i < labels.length; i++) {
            TextView chip = text(labels[i], 15, TEXT, false);
            chip.setGravity(Gravity.CENTER);
            chip.setMinHeight(dp(44));
            chip.setPadding(dp(16), 0, dp(16), 0);
            final int index = i;
            chip.setOnClickListener(v -> {
                for (int j = 0; j < all.size(); j++) styleChip(all.get(j), j == index);
                flow.selected = index;
                pick.picked(index);
            });
            all.add(chip);
            styleChip(chip, i == selected);
            flow.addView(chip);
        }
        flow.selected = selected;
        return flow;
    }

    void styleChip(TextView chip, boolean on) {
        GradientDrawable bg = box(on ? ACCENT_SOFT : RAISED, 22);
        if (on) bg.setStroke(dp(1.5f), ACCENT);
        chip.setBackground(bg);
        chip.setTextColor(on ? 0xffffffff : TEXT);
    }

    /** Equal-width segments in one rounded bar. */
    LinearLayout segmented(String[] labels, int selected, Pick pick) {
        LinearLayout bar = row();
        bar.setBackground(box(RAISED, 14));
        bar.setPadding(dp(4), dp(4), dp(4), dp(4));
        List<TextView> all = new ArrayList<>();
        for (int i = 0; i < labels.length; i++) {
            TextView seg = oneLine(text(labels[i], 15, TEXT, false));
            seg.setGravity(Gravity.CENTER);
            seg.setMinHeight(dp(44));
            final int index = i;
            seg.setOnClickListener(v -> {
                for (int j = 0; j < all.size(); j++) styleSegment(all.get(j), j == index);
                pick.picked(index);
            });
            all.add(seg);
            styleSegment(seg, i == selected);
            bar.addView(seg, new LinearLayout.LayoutParams(0, -2, 1));
        }
        return bar;
    }

    private void styleSegment(TextView seg, boolean on) {
        seg.setBackground(on ? box(ACCENT, 11) : null);
        seg.setTextColor(on ? 0xffffffff : TEXT);
        seg.setTypeface(Typeface.create(on ? "sans-serif-medium" : "sans-serif", Typeface.NORMAL));
    }

    /** "−  1.0 s  +" stepper. */
    interface Format { String text(double v); }

    LinearLayout stepper(double value, double step, double min, double max, Format format,
                         java.util.function.DoubleConsumer changed) {
        LinearLayout r = row();
        double[] v = {value};
        TextView label = text(format.text(value), 17, TEXT, true);
        label.setGravity(Gravity.CENTER);
        label.setMinWidth(dp(90));
        Runnable apply = () -> { label.setText(format.text(v[0])); changed.accept(v[0]); };
        r.addView(icon("minus", "Less", () -> { v[0] = Math.max(min, Math.round((v[0] - step) * 100) / 100.0); apply.run(); }));
        r.addView(label);
        r.addView(icon("plus", "More", () -> { v[0] = Math.min(max, Math.round((v[0] + step) * 100) / 100.0); apply.run(); }));
        return r;
    }

    SeekBar seek(int max, int value) {
        SeekBar s = new SeekBar(c);
        s.setMax(max);
        s.setProgress(value);
        s.setProgressTintList(ColorStateList.valueOf(ACCENT));
        s.setThumbTintList(ColorStateList.valueOf(ACCENT));
        s.setMinimumHeight(dp(44));
        return s;
    }

    Switch toggle(String label, boolean on) {
        Switch s = new Switch(c);
        s.setText(label);
        s.setTextColor(TEXT);
        s.setTextSize(15);
        s.setChecked(on);
        s.setMinHeight(dp(48));
        s.setThumbTintList(new ColorStateList(new int[][]{{android.R.attr.state_checked}, {}},
                new int[]{ACCENT, 0xffc8c8c8}));
        s.setTrackTintList(new ColorStateList(new int[][]{{android.R.attr.state_checked}, {}},
                new int[]{ACCENT_SOFT, 0xff55585e}));
        return s;
    }

    EditText input(String hint, int type) {
        EditText t = new EditText(c);
        t.setTextColor(TEXT);
        t.setHintTextColor(MUTED);
        t.setHint(hint);
        t.setTextSize(16);
        t.setSingleLine(true);
        t.setInputType(type);
        t.setBackground(box(RAISED, 12));
        t.setPadding(dp(14), dp(12), dp(14), dp(12));
        t.setMinHeight(dp(52));
        return t;
    }

    EditText input(String hint, boolean number) {
        return input(hint, number ? InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL
                : InputType.TYPE_CLASS_TEXT);
    }

    // ------------------------------------------------------------------ sheets
    /** Bottom sheet: title bar (with optional right action) above scrolling content. */
    Dialog sheet(String title, View content, String actionLabel, Runnable action) {
        Dialog d = new Dialog(c, android.R.style.Theme_DeviceDefault_Dialog_NoActionBar);
        LinearLayout root = column();
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(SURFACE);
        float r = dp(22);
        bg.setCornerRadii(new float[]{r, r, r, r, 0, 0, 0, 0});
        root.setBackground(bg);
        View handle = new View(c);
        handle.setBackground(box(0xff5a5e66, 3));
        LinearLayout.LayoutParams hp = new LinearLayout.LayoutParams(dp(40), dp(5));
        hp.gravity = Gravity.CENTER_HORIZONTAL;
        hp.topMargin = dp(10);
        root.addView(handle, hp);
        LinearLayout head = row();
        head.setPadding(dp(MARGIN), dp(8), dp(8), dp(4));
        head.addView(oneLine(text(title, 19, TEXT, true)), new LinearLayout.LayoutParams(0, -2, 1));
        if (actionLabel != null) {
            TextView a = text(actionLabel, 15, ACCENT, true);
            a.setPadding(dp(12), dp(12), dp(12), dp(12));
            a.setOnClickListener(v -> action.run());
            head.addView(a);
        }
        head.addView(icon("close", "Close", d::dismiss));
        root.addView(head);
        ScrollView scroll = new ScrollView(c);
        content.setPadding(dp(MARGIN), dp(4), dp(MARGIN), dp(MARGIN));
        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, -2));
        d.setContentView(root);
        Window w = d.getWindow();
        if (w != null) {
            w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            w.setGravity(Gravity.BOTTOM);
            w.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            w.setWindowAnimations(android.R.style.Animation_InputMethod);
            w.setDimAmount(.55f);
        }
        int max = (int) (c.getResources().getDisplayMetrics().heightPixels * .88);
        d.setOnShowListener(x -> {
            if (w != null && root.getHeight() > max) w.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, max);
        });
        return d;
    }

    // ------------------------------------------------------------------ text helpers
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

    // ------------------------------------------------------------------ layouts
    /** Lays children left to right and wraps onto new lines (for chips). */
    static final class Flow extends ViewGroup {
        final int gap;
        int selected;

        Flow(Context c, int gap) { super(c); this.gap = gap; }

        @Override protected void onMeasure(int w, int h) {
            int max = MeasureSpec.getSize(w), x = 0, y = 0, line = 0;
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                measureChild(v, MeasureSpec.makeMeasureSpec(max, MeasureSpec.AT_MOST), h);
                if (x > 0 && x + v.getMeasuredWidth() > max) { x = 0; y += line + gap; line = 0; }
                x += v.getMeasuredWidth() + gap;
                line = Math.max(line, v.getMeasuredHeight());
            }
            setMeasuredDimension(max, y + line);
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int max = r - l, x = 0, y = 0, line = 0;
            for (int i = 0; i < getChildCount(); i++) {
                View v = getChildAt(i);
                if (x > 0 && x + v.getMeasuredWidth() > max) { x = 0; y += line + gap; line = 0; }
                v.layout(x, y, x + v.getMeasuredWidth(), y + v.getMeasuredHeight());
                x += v.getMeasuredWidth() + gap;
                line = Math.max(line, v.getMeasuredHeight());
            }
        }
    }
}
