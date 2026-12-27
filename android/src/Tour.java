package app.trimtofit;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;

/** First-launch tour: dims the screen, outlines one control and explains it. */
final class Tour {
    private final MainActivity a;
    private final FrameLayout overlay;
    private final JSONArray steps;
    private int index = -1;

    Tour(MainActivity activity, FrameLayout layer) {
        a = activity;
        overlay = layer;
        JSONArray s = a.help.optJSONArray("tour");
        steps = s == null ? new JSONArray() : s;
    }

    boolean active() { return index >= 0; }

    void start() {
        if (steps.length() == 0) { finish(); return; }
        show(0);
    }

    private View resolve(String target) {
        if (target == null || target.isEmpty()) return null;
        String[] parts = target.split(":");
        return a.screen(parts[0]).target(parts[1]);
    }

    private void show(int i) {
        index = i;
        JSONObject step = steps.optJSONObject(i);
        String screen = step.optString("screen", "");
        if (!screen.isEmpty()) a.open(screen);
        overlay.removeAllViews();
        overlay.setVisibility(View.VISIBLE);
        overlay.setClickable(true);
        overlay.postDelayed(() -> layout(step), 80);
    }

    private void layout(JSONObject step) {
        Ui ui = a.ui;
        View target = resolve(step.optString("target"));
        RectF hole = null;
        if (target != null && target.isShown()) {
            int[] t = new int[2], o = new int[2];
            target.getLocationOnScreen(t);
            overlay.getLocationOnScreen(o);
            float pad = ui.dp(6);
            hole = new RectF(t[0] - o[0] - pad, t[1] - o[1] - pad, t[0] - o[0] + target.getWidth() + pad,
                    t[1] - o[1] + target.getHeight() + pad);
            if (hole.height() > overlay.getHeight() * .7f) hole = null;
        }
        final RectF frame = hole;
        View shade = new View(a) {
            final Paint dim = new Paint(), line = new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(Canvas c) {
                dim.setColor(0xb8000000);
                if (frame == null) { c.drawRect(0, 0, getWidth(), getHeight(), dim); return; }
                c.drawRect(0, 0, getWidth(), frame.top, dim);
                c.drawRect(0, frame.bottom, getWidth(), getHeight(), dim);
                c.drawRect(0, frame.top, frame.left, frame.bottom, dim);
                c.drawRect(frame.right, frame.top, getWidth(), frame.bottom, dim);
                line.setColor(Ui.YELLOW);
                line.setStyle(Paint.Style.STROKE);
                line.setStrokeWidth(ui.dp(3));
                c.drawRoundRect(frame, ui.dp(14), ui.dp(14), line);
            }
        };
        overlay.addView(shade, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout card = ui.column();
        card.setBackground(ui.box(Ui.SURFACE, 18));
        card.setPadding(ui.dp(20), ui.dp(16), ui.dp(16), ui.dp(12));
        card.addView(ui.caption("Step " + (index + 1) + " of " + steps.length()));
        ui.add(card, ui.text(step.optString("title"), 19, Ui.TEXT, true), 2);
        TextView text = ui.body(step.optString("text"));
        text.setLineSpacing(0, 1.15f);
        ui.add(card, text, 6);
        LinearLayout buttons = ui.row();
        TextView skip = ui.text("Skip", 15, Ui.MUTED, false);
        skip.setPadding(ui.dp(4), ui.dp(14), ui.dp(16), ui.dp(14));
        skip.setOnClickListener(v -> finish());
        buttons.addView(skip);
        buttons.addView(new View(a), new LinearLayout.LayoutParams(0, 1, 1));
        if (index > 0) ui.cell(buttons, ui.secondary("Back", () -> show(index - 1)), 0);
        boolean last = index == steps.length() - 1;
        ui.cell(buttons, ui.primary(last ? "Done" : "Next", () -> { if (last) finish(); else show(index + 1); }), 0);
        ui.add(card, buttons, 12);

        FrameLayout.LayoutParams p = new FrameLayout.LayoutParams(-1, -2);
        p.leftMargin = p.rightMargin = ui.dp(16);
        int h = overlay.getHeight();
        if (frame == null) {
            p.gravity = Gravity.CENTER_VERTICAL;
        } else if (frame.centerY() > h / 2f) {
            p.gravity = Gravity.TOP;
            p.topMargin = (int) Math.max(ui.dp(24), frame.top - ui.dp(250));
        } else {
            p.gravity = Gravity.TOP;
            p.topMargin = (int) Math.min(frame.bottom + ui.dp(16), h - ui.dp(260));
        }
        overlay.addView(card, p);
    }

    void finish() {
        index = -1;
        overlay.removeAllViews();
        overlay.setVisibility(View.GONE);
        a.tourFinished();
        a.open("home");
    }
}
