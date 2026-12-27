package app.trimtofit;

import android.content.ClipboardManager;
import android.content.Context;
import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.Locale;
import org.json.JSONObject;

/** Save one YouTube video as audio, or as video with sound. */
final class YouTubeScreen extends Screen {
    private static final String[] KINDS = {"MP3", "M4A", "FLAC", "WAV", "Video"};
    private EditText url;
    private int kind = 0;
    private Page page;

    YouTubeScreen(MainActivity a) { super(a); }

    @Override View build() {
        page = new Page("YouTube", "Save a video's audio, or the video");
        page.body.addView(ui.caption("Video link"));
        LinearLayout row = ui.row();
        url = ui.input("Paste a video or Shorts link", false);
        ui.cell(row, url, 1);
        ui.cell(row, ui.iconText("paste", "Paste", false, this::paste), 0);
        ui.add(page.body, row, 6);
        ui.add(page.body, ui.section("Save as"), Ui.GAP);
        ui.add(page.body, ui.chips(KINDS, 0, i -> kind = i), 12);
        ui.add(page.body, ui.caption("Use only videos you have permission to download."), Ui.GAP);
        ui.cell(page.bottom, ui.primary("Download", this::download), 1);
        return page.root;
    }

    /** Fill in a link shared from the YouTube app. */
    void setLink(String link) {
        view();
        url.setText(link);
    }

    private void paste() {
        ClipboardManager cm = (ClipboardManager) a.getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null && cm.hasPrimaryClip() && cm.getPrimaryClip().getItemCount() > 0) {
            CharSequence text = cm.getPrimaryClip().getItemAt(0).coerceToText(a);
            if (text != null) url.setText(text.toString().trim());
        } else {
            a.toast("Nothing to paste. Copy a link in YouTube: Share › Copy link.");
        }
    }

    private void download() {
        String link = url.getText().toString().trim();
        if (!link.matches("(?i).*(youtube\\.com|youtu\\.be)/.+")) {
            a.toast("Paste a YouTube video link (youtube.com or youtu.be).");
            return;
        }
        try {
            JSONObject job = new JSONObject().put("mode", "youtube").put("url", link)
                    .put("format", kind == 4 ? "video" : KINDS[kind].toLowerCase(Locale.US));
            a.run("Checking video…", job, new ArrayList<>(), r -> a.showResult(false));
        } catch (Exception e) { a.error(e); }
    }

    @Override void busy(boolean on) { if (page != null) page.bottom.setAlpha(on ? .5f : 1); }
}
