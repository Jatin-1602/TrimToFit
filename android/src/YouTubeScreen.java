package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.Locale;
import org.json.JSONObject;

/** Save one YouTube video as audio, or as video with sound. */
final class YouTubeScreen extends Screen {
    private EditText url;
    private Spinner format, quality;
    private Button run;

    YouTubeScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout body = ui.column();
        LinearLayout card = ui.card();
        card.addView(ui.hint("YouTube link"));
        url = ui.input("Paste a video or Shorts link", false);
        ui.add(card, url, 4);
        LinearLayout labels = ui.row();
        ui.cell(labels, ui.hint("Save as"), 1);
        ui.cell(labels, ui.hint("Quality"), 1);
        ui.add(card, labels, 12);
        LinearLayout row = ui.row();
        format = ui.spinner(concat("MP3", new String[]{"M4A", "WAV", "FLAC", "OGG", "AAC", "Video + audio"}), 0);
        quality = ui.spinner(QUALITY, 0);
        ui.cell(row, format, 1);
        ui.cell(row, quality, 1);
        ui.add(card, row, 4);
        ui.add(body, card, 0);
        ui.add(body, ui.hint("Use only videos you have permission to download. Playlists and live "
                + "streams are not supported."), 10);
        run = ui.primary("Download", this::download);
        ui.add(body, run, 14);
        return page(body);
    }

    @Override void busy(boolean on) {
        if (run == null) return;
        for (View v : new View[]{url, format, quality, run}) v.setEnabled(!on);
    }

    private void download() {
        String link = url.getText().toString().trim();
        if (link.isEmpty()) { a.toast("Paste a YouTube link first."); return; }
        try {
            String choice = format.getSelectedItem().toString();
            JSONObject job = new JSONObject().put("mode", "youtube").put("url", link)
                    .put("format", choice.startsWith("Video") ? "video" : choice.toLowerCase(Locale.US));
            int bitrate = BITRATES[quality.getSelectedItemPosition()];
            if (bitrate > 0) job.put("bitrate", bitrate);
            a.run("Checking video…", job, new ArrayList<>(), r -> a.toast("Downloaded. Tap Save as… to keep it."));
        } catch (Exception e) { a.error(e); }
    }
}
