package app.trimtofit;

import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.json.JSONObject;

/** Join several files in order: back to back, with a gap, or with a crossfade. */
final class MergeScreen extends Screen {
    private final List<MainActivity.Picked> files = new ArrayList<>();
    private LinearLayout list;
    private Spinner join;
    private EditText seconds;
    private Output output;
    private Button add, clear, run;

    MergeScreen(MainActivity a) { super(a); }

    @Override View build() {
        LinearLayout body = ui.column();
        LinearLayout card = ui.card();
        LinearLayout top = ui.row();
        add = ui.primary("Add files", () -> a.pick(true, picked -> { files.addAll(picked); refresh(); }));
        add.setTooltipText("Add files to the end of the list (pick several at once)");
        clear = ui.plain("Clear", () -> { files.clear(); refresh(); });
        ui.cell(top, add, 1.4f);
        ui.cell(top, clear, 1);
        card.addView(top);
        list = ui.column();
        ui.add(card, list, 10);
        ui.add(body, card, 0);

        LinearLayout opts = ui.card();
        opts.addView(ui.hint("Join"));
        LinearLayout joinRow = ui.row();
        join = ui.spinner(new String[]{"Back to back", "Silent gap", "Crossfade"}, 0);
        join.setTooltipText("Back to back, with silence between, or overlapping with a crossfade");
        seconds = ui.input("Seconds", true);
        seconds.setText("1");
        ui.cell(joinRow, join, 1.5f);
        ui.cell(joinRow, seconds, 1);
        ui.add(opts, joinRow, 4);
        output = new Output(opts, false, 12);
        ui.add(body, opts, 10);
        run = ui.primary("Merge", this::merge);
        ui.add(body, run, 14);
        refresh();
        return page(body);
    }

    private void refresh() {
        list.removeAllViews();
        if (files.isEmpty()) {
            list.addView(ui.hint("Add two or more files. Use the arrows to set the order."));
            return;
        }
        for (int i = 0; i < files.size(); i++) {
            final int index = i;
            LinearLayout row = ui.row();
            ui.cell(row, ui.text((i + 1) + ".  " + files.get(i).name, 14, Ui.TEXT, false), 1);
            Button up = ui.icon("↑", "Move earlier", () -> { Collections.swap(files, index, index - 1); refresh(); });
            Button down = ui.icon("↓", "Move later", () -> { Collections.swap(files, index, index + 1); refresh(); });
            up.setEnabled(i > 0);
            up.setAlpha(i > 0 ? 1 : .35f);
            down.setEnabled(i < files.size() - 1);
            down.setAlpha(i < files.size() - 1 ? 1 : .35f);
            ui.cell(row, up, 0);
            ui.cell(row, down, 0);
            ui.cell(row, ui.icon("✕", "Remove from the list", () -> { files.remove(index); refresh(); }), 0);
            ui.add(list, row, 4);
        }
    }

    @Override void busy(boolean on) {
        if (run == null) return;
        for (View v : new View[]{add, clear, run, join, seconds}) v.setEnabled(!on);
        output.enable(!on);
    }

    private void merge() {
        if (files.size() < 2) { a.toast("Add at least two files."); return; }
        try {
            JSONObject job = new JSONObject().put("mode", "merge").put("title", "merged");
            int mode = join.getSelectedItemPosition();
            if (mode > 0) {
                double s;
                try { s = Double.parseDouble(seconds.getText().toString().trim().replace(',', '.')); }
                catch (NumberFormatException e) { s = -1; }
                if (s <= 0 || s > 30) { a.toast("Enter the gap or crossfade in seconds (0.1 to 30)."); return; }
                job.put(mode == 1 ? "gap_ms" : "crossfade_ms", Math.round(s * 1000));
            }
            output.apply(job, null);
            a.run("Merging " + files.size() + " files…", job, new ArrayList<Object>(files),
                    r -> a.toast("Done. Play it or tap Save as…"));
        } catch (Exception e) { a.error(e); }
    }
}
