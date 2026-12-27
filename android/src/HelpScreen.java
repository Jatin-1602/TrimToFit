package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.Iterator;
import org.json.JSONArray;
import org.json.JSONObject;

/** Guides for every tool, effects explained, troubleshooting, About, tour and device check. */
final class HelpScreen extends Screen {
    private Page page;
    private String topic = "index";

    HelpScreen(MainActivity a) { super(a); }

    @Override View build() {
        page = new Page("Help", null);
        page.bottom.setVisibility(View.GONE);
        String first = topic;
        open("index");
        if (!"index".equals(first)) open(first);
        return page.root;
    }

    @Override boolean back() {
        if (!"index".equals(topic)) { open("index"); return true; }
        return false;
    }

    /** Show a topic: "index", a tool key, "effects", "trouble" or "about". */
    void open(String key) {
        if (page == null) { topic = key; view(); return; }   // build() shows the topic
        topic = key;
        LinearLayout b = page.body;
        b.removeAllViews();
        JSONObject screens = a.help.optJSONObject("screens");
        if (key.equals("index")) {
            Ui.setTitle(page.bar, "Help");
            LinearLayout row = ui.row();
            ui.cell(row, ui.primary("Quick tour", a::startTour), 1);
            ui.cell(row, ui.secondary("Device check", this::deviceCheck), 1);
            b.addView(row);
            ui.add(b, ui.section("Guides"), Ui.GAP);
            int i = 0;
            if (screens != null) {
                for (Iterator<String> it = screens.keys(); it.hasNext(); ) {
                    String k = it.next();
                    JSONObject s = screens.optJSONObject(k);
                    ui.add(b, ui.listRow(null, s.optString("title"), s.optString("summary"), "", () -> open(k)), i++ == 0 ? 10 : 8);
                }
            }
            ui.add(b, ui.section("More"), Ui.GAP);
            ui.add(b, ui.listRow(null, "Effects explained", "What each effect does", "", () -> open("effects")), 10);
            ui.add(b, ui.listRow(null, "Troubleshooting", "Fixes for common problems", "", () -> open("trouble")), 8);
            ui.add(b, ui.listRow(null, "About", "Version " + a.help.optString("version") + " · credits", "", () -> open("about")), 8);
        } else if (screens != null && screens.has(key)) {
            JSONObject s = screens.optJSONObject(key);
            Ui.setTitle(page.bar, s.optString("title"));
            para(s.optString("summary"), Ui.MUTED);
            heading("How to use it");
            JSONArray steps = s.optJSONArray("steps");
            for (int i = 0; steps != null && i < steps.length(); i++) para((i + 1) + ".   " + steps.optString(i), Ui.TEXT);
            JSONArray tips = s.optJSONArray("tips");
            if (tips != null && tips.length() > 0) heading("Tips");
            for (int i = 0; tips != null && i < tips.length(); i++) para("•   " + tips.optString(i), Ui.TEXT);
        } else if (key.equals("effects")) {
            Ui.setTitle(page.bar, "Effects explained");
            para("Effects are in the editor. They apply after the cuts, in one step, when you preview or "
                    + "save. Without selections they apply to the whole file.", Ui.MUTED);
            pairs(a.help.optJSONArray("effects"));
        } else if (key.equals("trouble")) {
            Ui.setTitle(page.bar, "Troubleshooting");
            pairs(a.help.optJSONArray("troubleshooting"));
        } else if (key.equals("about")) {
            Ui.setTitle(page.bar, "About");
            heading("TrimToFit " + a.help.optString("version"));
            para("An audio editor. MIT License, (c) 2026 Jatin Gupta. Everything runs on your phone; "
                    + "nothing is uploaded.", Ui.TEXT);
            heading("Built with open-source software");
            pairs(a.help.optJSONArray("credits"));
            para("FFmpeg and other parts are licensed under the GNU GPL. Their source code is available "
                    + "from their projects.", Ui.MUTED);
        } else {
            open("index");
            return;
        }
        ((ScrollView) b.getParent()).post(() -> ((ScrollView) b.getParent()).scrollTo(0, 0));
    }

    private void pairs(JSONArray list) {
        for (int i = 0; list != null && i < list.length(); i++) {
            JSONArray p = list.optJSONArray(i);
            heading(p.optString(0));
            para(p.optString(1), Ui.TEXT);
        }
    }

    private void heading(String t) { ui.add(page.body, ui.section(t), 20); }

    private void para(String t, int color) {
        TextView v = ui.text(t, 15, color, false);
        v.setLineSpacing(0, 1.2f);
        ui.add(page.body, v, 6);
    }

    private void deviceCheck() {
        try {
            a.run("Testing this phone (offline)…", new JSONObject().put("mode", "check"), new ArrayList<>(),
                    r -> new android.app.AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                            .setTitle("Device check passed")
                            .setMessage("FFmpeg, all six formats, editing, effects and the YouTube tools work on "
                                    + "this phone. Live YouTube was not tested.")
                            .setPositiveButton("OK", null).show());
        } catch (Exception e) { a.error(e); }
    }
}
