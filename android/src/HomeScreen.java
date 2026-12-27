package app.trimtofit;

import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.util.Locale;
import org.json.JSONObject;

/** Start screen: open a file, the last result, and a grid of tools (any number fits). */
final class HomeScreen extends Screen {
    static final String[][] TOOLS = {
            // key, icon, title, one-liner
            {"editor", "trim", "Edit", "Cut parts and add effects"},
            {"convert", "convert", "Convert", "Change format or extract sound"},
            {"speed", "speed", "Speed", "Faster or slower, same pitch"},
            {"merge", "merge", "Merge", "Join files, with crossfades"},
            {"youtube", "youtube", "YouTube", "Save a video's audio"},
    };
    private LinearLayout openCard, lastCard, grid;
    private TextView lastTitle, lastInfo;

    HomeScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout root = ui.column();
        root.addView(ui.topBar("TrimToFit", null, null,
                ui.icon("help", "Help and tour", () -> a.showHelp("index"))));
        ScrollView scroll = new ScrollView(a);
        LinearLayout body = ui.column();
        body.setPadding(ui.dp(Ui.MARGIN), ui.dp(4), ui.dp(Ui.MARGIN), ui.dp(Ui.GAP));
        scroll.addView(body);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        // Main action
        openCard = ui.row();
        openCard.setPadding(ui.dp(20), ui.dp(22), ui.dp(16), ui.dp(22));
        openCard.setBackground(ui.pressable(Ui.ACCENT, 20));
        ImageView icon = new ImageView(a);
        icon.setImageDrawable(new Icons("wave", 0xffffffff, ui.dp(32)));
        openCard.addView(icon, new LinearLayout.LayoutParams(ui.dp(36), ui.dp(36)));
        LinearLayout texts = ui.column();
        texts.setPadding(ui.dp(16), 0, 0, 0);
        texts.addView(ui.text("Open audio or video", 19, 0xffffffff, true));
        texts.addView(ui.text("or share a file to TrimToFit", 14, 0xffdbe8f5, false));
        openCard.addView(texts, new LinearLayout.LayoutParams(0, -2, 1));
        openCard.setOnClickListener(v -> a.pick(false, list -> a.openInEditor(list.get(0))));
        openCard.setContentDescription("Open audio or video to edit");
        ui.add(body, openCard, 8);

        // Last result
        lastCard = ui.card();
        lastCard.addView(ui.caption("Last result"));
        lastTitle = ui.oneLine(ui.text("", 16, Ui.TEXT, true));
        ui.add(lastCard, lastTitle, 4);
        lastInfo = ui.caption("");
        lastCard.addView(lastInfo);
        LinearLayout actions = ui.row();
        ImageButton play = ui.icon("play", "Play", () -> { a.togglePlayResult(); shown(); });
        play.setBackground(ui.pressable(Ui.RAISED, 14));
        play.setTag("play");
        actions.addView(play);
        ui.cell(actions, ui.iconText("share", "Share", false, () -> a.share(a.output, null)), 1);
        ui.cell(actions, ui.iconText("save", "Save", true, () -> a.save(a.output, null)), 1);
        ui.cell(actions, ui.icon("trash", "Clear this result", this::confirmClear), 0);
        ui.add(lastCard, actions, 10);
        ui.add(body, lastCard, Ui.GAP - 8);

        // Tools
        ui.add(body, ui.section("Tools"), Ui.GAP);
        grid = ui.column();
        ui.add(body, grid, 10);
        for (int i = 0; i < TOOLS.length; i += 2) {
            LinearLayout row = ui.row();
            row.setGravity(Gravity.TOP);
            for (int j = i; j < i + 2; j++) {
                View tile = j < TOOLS.length ? tile(TOOLS[j]) : new View(a);
                LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, -1, 1);
                if (j > i) p.leftMargin = ui.dp(12);
                row.addView(tile, p);
            }
            ui.add(grid, row, i == 0 ? 0 : 12);
        }
        return root;
    }

    private View tile(String[] tool) {
        LinearLayout t = ui.column();
        t.setBackground(ui.pressable(Ui.SURFACE, 18));
        t.setPadding(ui.dp(16), ui.dp(16), ui.dp(12), ui.dp(16));
        t.setMinimumHeight(ui.dp(112));
        ImageView icon = new ImageView(a);
        icon.setImageDrawable(new Icons(tool[1], Ui.WAVE, ui.dp(26)));
        t.addView(icon, new LinearLayout.LayoutParams(ui.dp(28), ui.dp(28)));
        ui.add(t, ui.text(tool[2], 16, Ui.TEXT, true), 10);
        TextView sub = ui.caption(tool[3]);
        sub.setMaxLines(2);
        sub.setEllipsize(android.text.TextUtils.TruncateAt.END);
        t.addView(sub);
        t.setOnClickListener(v -> a.open(tool[0]));
        t.setContentDescription(tool[2] + ". " + tool[3]);
        t.setTag("tool:" + tool[0]);
        return t;
    }

    private void confirmClear() {
        new android.app.AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("Clear the last result?")
                .setMessage("This removes TrimToFit's private copy. Files you saved stay where they are.")
                .setNegativeButton("Cancel", null)
                .setPositiveButton("Clear", (d, w) -> a.clearResult()).show();
    }

    @Override void shown() {
        if (lastCard == null) return;
        boolean has = a.output != null && ResultStore.readable(a.output);
        lastCard.setVisibility(has ? View.VISIBLE : View.GONE);
        if (has) {
            lastTitle.setText(a.output.getName());
            lastInfo.setText((a.outputDuration > 0 ? Ui.length(a.outputDuration) + "  ·  " : "")
                    + String.format(Locale.US, "%.1f MB", a.output.length() / 1048576.0));
        }
    }

    @Override void busy(boolean on) {
        if (openCard != null) openCard.setEnabled(!on);
    }

    @Override View target(String name) {
        if (name.equals("open")) return openCard;
        if (name.equals("tools")) return grid;
        return null;
    }
}
