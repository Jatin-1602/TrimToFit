package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.Iterator;
import org.json.JSONArray;
import org.json.JSONObject;

/** Guides for every screen, effects explained, troubleshooting, About, tour and device check. */
final class HelpScreen extends Screen {
    private LinearLayout topics, page;
    private ScrollView scroll;

    HelpScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout body = ui.column();
        LinearLayout actions = ui.row();
        ui.cell(actions, ui.primary("Quick tour", a::startTour), 1);
        Button check = ui.plain("Device check", this::deviceCheck);
        check.setTooltipText("Tests the audio tools on this phone (offline)");
        ui.cell(actions, check, 1);
        body.addView(actions);
        topics = ui.column();
        ui.add(body, topics, 10);
        page = ui.column();
        ui.add(body, page, 10);
        index();
        scroll = page(body);
        return scroll;
    }

    private void index() {
        topics.removeAllViews();
        page.removeAllViews();
        JSONObject screens = a.help.optJSONObject("screens");
        if (screens != null) {
            for (Iterator<String> it = screens.keys(); it.hasNext(); ) {
                String key = it.next();
                if (key.equals("help")) continue;
                JSONObject s = screens.optJSONObject(key);
                topic(s.optString("title"), s.optString("summary"), () -> open(key));
            }
        }
        topic("Effects explained", "What each effect does, in plain words", () -> open("effects"));
        topic("Troubleshooting", "Fixes for common problems", () -> open("trouble"));
        topic("About", a.help.optString("version", "") + " · licences and credits", () -> open("about"));
    }

    private void topic(String title, String summary, Runnable click) {
        LinearLayout card = ui.card();
        card.addView(ui.text(title, 16, Ui.TEXT, true));
        card.addView(ui.hint(summary));
        card.setOnClickListener(v -> click.run());
        ui.add(topics, card, 8);
    }

    /** Show one topic: a screen key, "effects", "trouble" or "about". */
    void open(String key) {
        view();
        topics.removeAllViews();
        page.removeAllViews();
        Button back = ui.plain("‹  All help topics", this::index);
        page.addView(back);
        JSONObject screens = a.help.optJSONObject("screens");
        if (screens != null && screens.has(key) && !key.equals("help")) {
            JSONObject s = screens.optJSONObject(key);
            heading(s.optString("title"));
            para(s.optString("summary"), Ui.MUTED);
            sub("How to use it");
            JSONArray steps = s.optJSONArray("steps");
            for (int i = 0; steps != null && i < steps.length(); i++) para((i + 1) + ".  " + steps.optString(i), Ui.TEXT);
            JSONArray tips = s.optJSONArray("tips");
            if (tips != null && tips.length() > 0) sub("Tips");
            for (int i = 0; tips != null && i < tips.length(); i++) para("•  " + tips.optString(i), Ui.TEXT);
        } else if (key.equals("effects")) {
            heading("Effects explained");
            para("Effects are in the Trim screen. They are applied after the cuts, in one step, when "
                    + "you preview or save. Without selections they apply to the whole file.", Ui.MUTED);
            pairs(a.help.optJSONArray("effects"));
        } else if (key.equals("trouble")) {
            heading("Troubleshooting");
            pairs(a.help.optJSONArray("troubleshooting"));
        } else if (key.equals("about")) {
            heading("TrimToFit " + a.help.optString("version", ""));
            para("An audio editor. MIT License, (c) 2026 Jatin Gupta. Everything runs on your phone; "
                    + "nothing is uploaded.", Ui.TEXT);
            sub("Built with open-source software");
            pairs(a.help.optJSONArray("credits"));
            para("FFmpeg and other components are licensed under the GNU GPL. Their source code is "
                    + "available from their projects (see THIRD_PARTY.md in the app's source).", Ui.MUTED);
        } else {
            index();
            return;
        }
        if (scroll != null) scroll.post(() -> scroll.scrollTo(0, 0));
    }

    private void pairs(JSONArray list) {
        for (int i = 0; list != null && i < list.length(); i++) {
            JSONArray p = list.optJSONArray(i);
            sub(p.optString(0));
            para(p.optString(1), Ui.TEXT);
        }
    }

    private void heading(String t) { ui.add(page, ui.text(t, 22, Ui.TEXT, true), 12); }

    private void sub(String t) { ui.add(page, ui.text(t, 16, Ui.TEXT, true), 14); }

    private void para(String t, int color) {
        TextView v = ui.text(t, 15, color, false);
        v.setLineSpacing(0, 1.15f);
        ui.add(page, v, 4);
    }

    private void deviceCheck() {
        try {
            a.run("Testing this phone (offline)…", new JSONObject().put("mode", "check"), new ArrayList<>(),
                    r -> new android.app.AlertDialog.Builder(a).setTitle("Device check passed")
                            .setMessage("FFmpeg, all six formats, editing, effects and the YouTube tools work "
                                    + "on this phone. Live YouTube was not tested.")
                            .setPositiveButton("OK", null).show());
        } catch (Exception e) { a.error(e); }
    }
}
