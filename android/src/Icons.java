package app.trimtofit;

import android.graphics.*;
import android.graphics.drawable.Drawable;

/** Line icons drawn in code (24-unit grid), matching the desktop app's sidebar style. */
final class Icons extends Drawable {
    private final String name;
    private final Paint stroke = new Paint(Paint.ANTI_ALIAS_FLAG), fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final int size;

    Icons(String name, int color, int sizePx) {
        this.name = name;
        size = sizePx;
        stroke.setStyle(Paint.Style.STROKE);
        stroke.setStrokeCap(Paint.Cap.ROUND);
        stroke.setStrokeJoin(Paint.Join.ROUND);
        stroke.setColor(color);
        fill.setColor(color);
        setBounds(0, 0, sizePx, sizePx);
    }

    @Override public int getIntrinsicWidth() { return size; }
    @Override public int getIntrinsicHeight() { return size; }
    @Override public void setAlpha(int a) { stroke.setAlpha(a); fill.setAlpha(a); }
    @Override public void setColorFilter(ColorFilter f) { stroke.setColorFilter(f); fill.setColorFilter(f); }
    @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }

    @Override public void draw(Canvas c) {
        Rect b = getBounds();
        float s = Math.min(b.width(), b.height()) / 24f;
        c.save();
        c.translate(b.left + (b.width() - 24 * s) / 2, b.top + (b.height() - 24 * s) / 2);
        c.scale(s, s);
        stroke.setStrokeWidth(2f);
        Path p = new Path();
        switch (name) {
            case "back": line(c, 15, 5, 8, 12); line(c, 8, 12, 15, 19); break;
            case "chevron": line(c, 9, 5, 16, 12); line(c, 16, 12, 9, 19); break;
            case "more": dot(c, 12, 5); dot(c, 12, 12); dot(c, 12, 19); break;
            case "close": line(c, 6, 6, 18, 18); line(c, 18, 6, 6, 18); break;
            case "plus": line(c, 12, 5, 12, 19); line(c, 5, 12, 19, 12); break;
            case "minus": line(c, 5, 12, 19, 12); break;
            case "play":
                p.moveTo(8, 5); p.lineTo(19, 12); p.lineTo(8, 19); p.close();
                c.drawPath(p, fill); break;
            case "pause": c.drawRoundRect(6, 5, 10, 19, 1, 1, fill); c.drawRoundRect(14, 5, 18, 19, 1, 1, fill); break;
            case "stop": c.drawRoundRect(6, 6, 18, 18, 2, 2, fill); break;
            case "undo":
                p.moveTo(9, 7); p.lineTo(5, 11); p.lineTo(9, 15);
                c.drawPath(p, stroke); p.reset();
                p.moveTo(5, 11); p.lineTo(14, 11); p.cubicTo(18, 11, 20, 13.5f, 20, 16); p.cubicTo(20, 18, 18.5f, 19, 17, 19);
                c.drawPath(p, stroke); break;
            case "redo":
                c.save(); c.scale(-1, 1, 12, 12);
                p.moveTo(9, 7); p.lineTo(5, 11); p.lineTo(9, 15); c.drawPath(p, stroke); p.reset();
                p.moveTo(5, 11); p.lineTo(14, 11); p.cubicTo(18, 11, 20, 13.5f, 20, 16); p.cubicTo(20, 18, 18.5f, 19, 17, 19);
                c.drawPath(p, stroke); c.restore(); break;
            case "share":
                c.drawCircle(18, 5.5f, 2.5f, stroke); c.drawCircle(6, 12, 2.5f, stroke); c.drawCircle(18, 18.5f, 2.5f, stroke);
                line(c, 8.2f, 10.8f, 15.8f, 6.7f); line(c, 8.2f, 13.2f, 15.8f, 17.3f); break;
            case "save":
                line(c, 12, 4, 12, 15); line(c, 7.5f, 10.5f, 12, 15); line(c, 12, 15, 16.5f, 10.5f);
                p.moveTo(5, 15); p.lineTo(5, 19); p.lineTo(19, 19); p.lineTo(19, 15); c.drawPath(p, stroke); break;
            case "edit":
                p.moveTo(15, 5); p.lineTo(19, 9); p.lineTo(9, 19); p.lineTo(5, 19); p.lineTo(5, 15); p.close();
                c.drawPath(p, stroke); break;
            case "trash":
                line(c, 5, 7, 19, 7); line(c, 10, 4, 14, 4);
                p.moveTo(7, 7); p.lineTo(8, 19); p.lineTo(16, 19); p.lineTo(17, 7); c.drawPath(p, stroke); break;
            case "help":
                c.drawCircle(12, 12, 9, stroke);
                p.moveTo(9.5f, 9.5f); p.cubicTo(9.5f, 7, 14.5f, 7, 14.5f, 9.7f); p.cubicTo(14.5f, 11.5f, 12, 11.7f, 12, 13.6f);
                c.drawPath(p, stroke); dot(c, 12, 16.8f); break;
            case "info": c.drawCircle(12, 12, 9, stroke); line(c, 12, 11, 12, 16.5f); dot(c, 12, 7.6f); break;
            case "trim":
                c.drawCircle(6.5f, 7, 3, stroke); c.drawCircle(6.5f, 17, 3, stroke);
                line(c, 9, 8.6f, 20, 17); line(c, 9, 15.4f, 20, 7); break;
            case "convert":
                line(c, 4, 8, 18, 8); line(c, 14, 4, 18, 8); line(c, 18, 8, 14, 12);
                line(c, 20, 16, 6, 16); line(c, 10, 12, 6, 16); line(c, 6, 16, 10, 20); break;
            case "speed":
                c.drawArc(3, 4, 21, 22, 150, 240, false, stroke);
                line(c, 12, 13, 16.5f, 9); dot(c, 12, 13); break;
            case "merge":
                p.moveTo(3, 6); p.lineTo(7, 6); p.lineTo(12, 12); p.lineTo(7, 18); p.lineTo(3, 18); c.drawPath(p, stroke);
                line(c, 12, 12, 21, 12); line(c, 17, 8, 21, 12); line(c, 21, 12, 17, 16); break;
            case "youtube":
                line(c, 12, 3, 12, 15); line(c, 7.5f, 10.5f, 12, 15); line(c, 12, 15, 16.5f, 10.5f);
                line(c, 4, 20, 20, 20); break;
            case "wave":
                float[] h = {4, 8, 13, 7, 16, 9, 5};
                for (int i = 0; i < h.length; i++) line(c, 3 + i * 3, 12 - h[i] / 2, 3 + i * 3, 12 + h[i] / 2);
                break;
            case "folder":
                p.moveTo(3, 7); p.lineTo(3, 18); p.lineTo(21, 18); p.lineTo(21, 9); p.lineTo(11, 9); p.lineTo(9, 7); p.close();
                c.drawPath(p, stroke); break;
            case "paste":
                c.drawRoundRect(6, 5, 18, 20, 2, 2, stroke); c.drawRoundRect(9, 3, 15, 7, 1.5f, 1.5f, stroke); break;
            case "check": line(c, 5, 12.5f, 10, 17); line(c, 10, 17, 19, 7); break;
            default: c.drawCircle(12, 12, 8, stroke);
        }
        c.restore();
    }

    private void line(Canvas c, float x1, float y1, float x2, float y2) { c.drawLine(x1, y1, x2, y2, stroke); }

    private void dot(Canvas c, float x, float y) { c.drawCircle(x, y, 1.4f, fill); }
}
