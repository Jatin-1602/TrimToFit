package app.trimtofit;

import android.content.Context;
import android.graphics.*;
import android.view.MotionEvent;
import android.view.ScaleGestureDetector;
import android.view.View;
import android.view.ViewConfiguration;
import java.util.ArrayList;
import java.util.List;

/**
 * Touch waveform. Drag on empty space to make a selection, drag the round handles to
 * adjust, drag inside to move, tap to move the playhead, long-press a selection to delete,
 * pinch with two fingers to zoom and scroll.
 */
final class WaveformView extends View {
    interface Listener {
        void changed(boolean finished);   // selections changed; finished = gesture over (for Undo)
        void seek(long ms);
        void selected(long[] range);
    }

    final List<long[]> ranges = new ArrayList<>();
    long[] selected;
    private byte[] peaks;          // one value per 10 ms
    private long duration;
    private double viewStart, viewEnd;
    private long playhead;
    private boolean keepMode;
    private boolean enabledEditing = true;
    private String message = "Choose a file to see its waveform";
    private Listener listener;
    private final Ui ui;
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG),
            label = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final ScaleGestureDetector scaler;
    private final int slop;
    private final float handle, ruler;
    // gesture state
    private int drag;            // 0 none, 1 new, 2 start edge, 3 end edge, 4 move
    private long[] target;
    private float downX, downY;
    private long anchor, grabOffset;
    private boolean moved, scaling;
    private final Runnable longPress = this::onLongPress;

    WaveformView(Context context, Ui ui) {
        super(context);
        this.ui = ui;
        slop = ViewConfiguration.get(context).getScaledTouchSlop();
        handle = ui.dp(11);
        ruler = ui.dp(20);
        label.setColor(Ui.MUTED);
        label.setTextSize(ui.dp(10));
        scaler = new ScaleGestureDetector(context, new ScaleGestureDetector.SimpleOnScaleGestureListener() {
            float lastFocus;
            @Override public boolean onScaleBegin(ScaleGestureDetector d) {
                scaling = true;
                lastFocus = d.getFocusX();
                cancelGesture();
                return peaks != null;
            }
            @Override public boolean onScale(ScaleGestureDetector d) {
                double span = viewEnd - viewStart;
                double focusMs = xToMs(d.getFocusX());
                double newSpan = clamp(span / d.getScaleFactor(), 200, duration);
                double ratio = (focusMs - viewStart) / span;
                double start = focusMs - newSpan * ratio;
                start -= (d.getFocusX() - lastFocus) / getWidth() * newSpan;   // two-finger pan
                lastFocus = d.getFocusX();
                setView(start, newSpan);
                return true;
            }
        });
    }

    void setListener(Listener l) { listener = l; }

    void load(byte[] values, long durationMs) {
        peaks = values;
        duration = Math.max(1, durationMs);
        viewStart = 0;
        viewEnd = duration;
        playhead = 0;
        invalidate();
    }

    void clear(String text) {
        peaks = null;
        message = text;
        invalidate();
    }

    boolean loaded() { return peaks != null; }

    long duration() { return duration; }

    long playhead() { return playhead; }

    void setKeepMode(boolean keep) { keepMode = keep; invalidate(); }

    void setEditing(boolean on) { enabledEditing = on; }

    void setPlayhead(long ms, boolean follow) {
        playhead = Math.max(0, Math.min(duration, ms));
        if (follow && (playhead < viewStart || playhead > viewEnd)) {
            double span = viewEnd - viewStart;
            setView(playhead - span * .1, span);
        }
        invalidate();
    }

    void zoom(double factor) {
        if (peaks == null) return;
        double span = viewEnd - viewStart, center = (viewStart + viewEnd) / 2;
        double newSpan = clamp(span * factor, 200, duration);
        setView(center - newSpan / 2, newSpan);
    }

    void fit() { if (peaks != null) setView(0, duration); }

    private void setView(double start, double span) {
        start = clamp(start, 0, Math.max(0, duration - span));
        viewStart = start;
        viewEnd = start + span;
        invalidate();
    }

    private static double clamp(double v, double lo, double hi) { return Math.max(lo, Math.min(hi, v)); }

    private double xToMs(float x) { return viewStart + x / Math.max(1, getWidth()) * (viewEnd - viewStart); }

    private float msToX(double ms) { return (float) ((ms - viewStart) / (viewEnd - viewStart) * getWidth()); }

    // ----------------------------------------------------------------- drawing
    @Override protected void onDraw(Canvas canvas) {
        int w = getWidth(), h = getHeight();
        canvas.drawColor(0xff1d1e20);
        fill.setColor(0xff26282b);
        canvas.drawRect(0, 0, w, ruler, fill);
        if (peaks == null) {
            label.setTextAlign(Paint.Align.CENTER);
            label.setTextSize(ui.dp(14));
            canvas.drawText(message, w / 2f, (h + ruler) / 2f, label);
            label.setTextSize(ui.dp(10));
            label.setTextAlign(Paint.Align.LEFT);
            return;
        }
        float top = ruler, mid = (ruler + h) / 2f, half = (h - ruler) / 2f - ui.dp(6);
        int rangeFill = keepMode ? 0xff1f4232 : 0xff4a2427;
        int edge = keepMode ? 0xff43c07f : 0xffe0645c;
        int inside = keepMode ? 0xff8fe6b5 : 0xffb8615b;
        for (long[] r : ranges) {
            fill.setColor(rangeFill);
            canvas.drawRect(msToX(r[0]), top, msToX(r[1]), h, fill);
        }
        // waveform: one vertical line per pixel column
        double msPerPx = (viewEnd - viewStart) / w;
        line.setStrokeWidth(Math.max(1, ui.dp(1)));
        for (int x = 0; x < w; x++) {
            double a = viewStart + x * msPerPx, b = a + msPerPx;
            int i0 = (int) Math.max(0, a / 10), i1 = (int) Math.min(peaks.length, Math.ceil(b / 10));
            int peak = 0;
            for (int i = i0; i < Math.max(i1, i0 + 1) && i < peaks.length; i++) peak = Math.max(peak, peaks[i] & 0xff);
            float hgt = Math.max(1, peak / 255f * half);
            boolean in = false;
            for (long[] r : ranges) if (a + msPerPx / 2 >= r[0] && a + msPerPx / 2 <= r[1]) { in = true; break; }
            line.setColor(in ? inside : Ui.WAVE);
            canvas.drawLine(x, mid - hgt, x, mid + hgt, line);
        }
        for (long[] r : ranges) {
            boolean sel = r == selected;
            line.setColor(edge);
            line.setStrokeWidth(ui.dp(sel ? 2.5f : 1.5f));
            float x0 = msToX(r[0]), x1 = msToX(r[1]);
            canvas.drawLine(x0, top, x0, h, line);
            canvas.drawLine(x1, top, x1, h, line);
            if (sel) {
                fill.setColor(edge);
                canvas.drawCircle(x0, h - handle - ui.dp(2), handle, fill);
                canvas.drawCircle(x1, h - handle - ui.dp(2), handle, fill);
            }
        }
        drawRuler(canvas, w);
        float px = msToX(playhead);
        line.setColor(0xffffffff);
        line.setStrokeWidth(ui.dp(1.5f));
        canvas.drawLine(px, top, px, h, line);
        Path tri = new Path();
        tri.moveTo(px - ui.dp(6), top - ui.dp(8));
        tri.lineTo(px + ui.dp(6), top - ui.dp(8));
        tri.lineTo(px, top);
        tri.close();
        fill.setColor(0xffffffff);
        canvas.drawPath(tri, fill);
    }

    private void drawRuler(Canvas canvas, int w) {
        long[] steps = {100, 250, 500, 1000, 2000, 5000, 10000, 15000, 30000, 60000, 120000, 300000, 600000};
        double pxPerMs = w / (viewEnd - viewStart);
        long step = steps[steps.length - 1];
        for (long s : steps) if (s * pxPerMs >= ui.dp(64)) { step = s; break; }
        line.setColor(Ui.MUTED);
        line.setStrokeWidth(1);
        for (long t = (long) (viewStart / step) * step; t <= viewEnd; t += step) {
            float x = msToX(t);
            if (x < 0 || x > w - ui.dp(30)) continue;
            canvas.drawLine(x, ruler - ui.dp(5), x, ruler, line);
            String text = Ui.time(t);
            if (step >= 1000) text = text.substring(0, text.length() - 4);
            canvas.drawText(text, x + ui.dp(3), ruler - ui.dp(6), label);
        }
    }

    // ----------------------------------------------------------------- touch
    private void cancelGesture() {
        removeCallbacks(longPress);
        drag = 0;
        target = null;
    }

    private long[] rangeAt(float x) {
        double ms = xToMs(x);
        for (int i = ranges.size() - 1; i >= 0; i--) {
            long[] r = ranges.get(i);
            if (ms >= r[0] && ms <= r[1]) return r;
        }
        return null;
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (peaks == null) return true;
        scaler.onTouchEvent(e);
        if (e.getPointerCount() > 1 || scaling) {
            if (e.getActionMasked() == MotionEvent.ACTION_UP || e.getActionMasked() == MotionEvent.ACTION_CANCEL)
                scaling = false;
            return true;
        }
        float x = Math.max(0, Math.min(getWidth(), e.getX()));
        long ms = Math.round(xToMs(x));
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                getParent().requestDisallowInterceptTouchEvent(true);
                downX = e.getX();
                downY = e.getY();
                moved = false;
                drag = 0;
                target = null;
                if (!enabledEditing) return true;
                // edges of the selected range first, then any range edge
                long[] hit = null;
                int side = 0;
                float best = Float.MAX_VALUE;
                for (long[] r : ranges) {
                    // Edges are easy to grab, but on narrow selections leave the middle free
                    // for moving and long-press (an edge zone covers at most a third).
                    float zone = Math.min(ui.dp(22), Math.abs(msToX(r[1]) - msToX(r[0])) / 3f);
                    for (int s = 0; s < 2; s++) {
                        float d = Math.abs(msToX(r[s]) - x);
                        if (d <= zone && (d < best || (d <= best && r == selected))) { best = d; hit = r; side = s; }
                    }
                }
                if (hit != null) {
                    drag = side == 0 ? 2 : 3;
                    target = hit;
                } else if ((target = rangeAt(x)) != null) {
                    drag = 4;
                    grabOffset = ms - target[0];
                    postDelayed(longPress, ViewConfiguration.getLongPressTimeout());
                } else {
                    drag = 1;
                    anchor = ms;
                }
                if (target != null) select(target);
                return true;
            case MotionEvent.ACTION_MOVE:
                if (!moved && Math.abs(e.getX() - downX) < slop) return true;
                if (!moved) removeCallbacks(longPress);
                moved = true;
                if (!enabledEditing) return true;
                if (drag == 1) {
                    if (target == null) {
                        target = new long[]{anchor, anchor};
                        ranges.add(target);
                        select(target);
                    }
                    target[0] = Math.min(anchor, ms);
                    target[1] = Math.max(anchor, ms);
                } else if (drag == 2) {
                    target[0] = Math.max(0, Math.min(ms, target[1] - 50));
                } else if (drag == 3) {
                    target[1] = Math.min(duration, Math.max(ms, target[0] + 50));
                } else if (drag == 4) {
                    long length = target[1] - target[0];
                    long start = Math.max(0, Math.min(ms - grabOffset, duration - length));
                    target[0] = start;
                    target[1] = start + length;
                }
                if (listener != null) listener.changed(false);
                invalidate();
                return true;
            case MotionEvent.ACTION_UP:
                removeCallbacks(longPress);
                if (!moved) {
                    playhead = ms;
                    if (listener != null) listener.seek(ms);
                    if (drag == 1 && selected != null) select(null);
                } else if (drag != 0 && target != null) {
                    if (target[1] - target[0] < 50) { ranges.remove(target); select(null); }
                    sort();
                    if (listener != null) listener.changed(true);
                }
                cancelGesture();
                invalidate();
                return true;
            case MotionEvent.ACTION_CANCEL:
                cancelGesture();
                return true;
        }
        return true;
    }

    private void onLongPress() {
        if (!moved && target != null && drag == 4 && enabledEditing) {
            performHapticFeedback(android.view.HapticFeedbackConstants.LONG_PRESS);
            ranges.remove(target);
            select(null);
            cancelGesture();
            if (listener != null) listener.changed(true);
            invalidate();
        }
    }

    void select(long[] r) {
        selected = r;
        if (listener != null) listener.selected(r);
        invalidate();
    }

    void sort() { ranges.sort((a, b) -> a[0] != b[0] ? Long.compare(a[0], b[0]) : Long.compare(a[1], b[1])); }
}
