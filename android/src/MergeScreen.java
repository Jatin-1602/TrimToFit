package app.trimtofit;

import android.view.Gravity;
import android.view.View;
import android.widget.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import org.json.JSONObject;

/** Join files in order: back to back, with a gap, or with a crossfade. */
final class MergeScreen extends Screen {
    private final List<MainActivity.Picked> files = new ArrayList<>();
    private final SaveSheet.Choice choice = new SaveSheet.Choice();
    private LinearLayout list, stepper;
    private int join = 0;
    private double seconds = 1;
    private Page page;

    MergeScreen(MainActivity a) { super(a); }

    @Override View build() {
        page = new Page("Merge", "Join files in the order you choose");
        choice.format = 0;      // MP3
        choice.name = "merged";
        list = ui.column();
        page.body.addView(list);
        ui.add(page.body, ui.iconText("plus", "Add files", false,
                () -> a.pick(true, picked -> { files.addAll(picked); refresh(); })), 12);
        ui.add(page.body, ui.section("Join"), Ui.GAP);
        ui.add(page.body, ui.segmented(new String[]{"Back to back", "Gap", "Crossfade"}, 0, i -> {
            join = i;
            stepper.setVisibility(i == 0 ? View.GONE : View.VISIBLE);
        }), 12);
        stepper = ui.stepper(seconds, .5, .5, 30, v -> String.format(Locale.US, "%.1f s", v), v -> seconds = v);
        stepper.setGravity(Gravity.CENTER);
        stepper.setVisibility(View.GONE);
        ui.add(page.body, stepper, 10);
        previewSaveBar(page, () -> { if (ready()) preview("Merging…", choice, new ArrayList<Object>(files), this::job); },
                () -> { if (ready()) save("Merging…", choice, true, false, null, new ArrayList<Object>(files), this::job); });
        refresh();
        return page.root;
    }

    private void refresh() {
        list.removeAllViews();
        if (files.isEmpty()) {
            list.addView(ui.caption("Add two or more files. Tap a file to move or remove it."));
            return;
        }
        for (int i = 0; i < files.size(); i++) {
            final int index = i;
            LinearLayout row = ui.listRow(null, (i + 1) + ".  " + files.get(i).name, null, "", () -> {});
            row.setOnClickListener(v -> menu(v, index));
            ui.add(list, row, i == 0 ? 0 : 8);
        }
    }

    private void menu(View anchor, int index) {
        PopupMenu m = new PopupMenu(a, anchor);
        if (index > 0) m.getMenu().add(0, 0, 0, "Move up");
        if (index < files.size() - 1) m.getMenu().add(0, 1, 1, "Move down");
        m.getMenu().add(0, 2, 2, "Remove");
        m.setOnMenuItemClickListener(item -> {
            if (item.getItemId() == 0) Collections.swap(files, index, index - 1);
            else if (item.getItemId() == 1) Collections.swap(files, index, index + 1);
            else files.remove(index);
            refresh();
            return true;
        });
        m.show();
    }

    private boolean ready() {
        if (files.size() < 2) { a.toast("Add at least two files."); return false; }
        return true;
    }

    private JSONObject job(SaveSheet.Choice c) throws Exception {
        JSONObject job = new JSONObject().put("mode", "merge").put("title", "merged").put("format", c.ext(false, null));
        if (join > 0) job.put(join == 1 ? "gap_ms" : "crossfade_ms", Math.round(seconds * 1000));
        if (c.bitrate() > 0) job.put("bitrate", c.bitrate());
        return job;
    }

    @Override void busy(boolean on) { if (page != null) page.bottom.setAlpha(on ? .5f : 1); }
}
