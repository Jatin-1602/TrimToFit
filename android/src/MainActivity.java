package app.trimtofit.check;

import android.app.Activity;
import android.content.Intent;
import android.database.Cursor;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONObject;

/** A separate client for testing the shared engine. Documents stay on the device. */
public class MainActivity extends Activity {
    private static final int PICK = 10, SAVE = 11;
    private static final int MINT = 0xff73e2c0, INK = 0xff10141c, PAPER = 0xfff1f5fb,
            MUTED = 0xffb4bfd3, PANEL = 0xff1d2532, BUTTON = 0xff303c50;
    private static final String[] TOOLS = {"Trim audio", "Change speed", "Convert / extract audio",
            "Merge files", "YouTube", "Offline device check"};
    private static final String[] MODES = {"trim","speed","convert","merge","youtube","check"};
    private static final String[] AUDIO = {"MP3", "M4A", "WAV", "FLAC", "OGG", "AAC"};
    private static final String[] DOWNLOAD = {"MP3", "M4A", "WAV", "FLAC", "OGG", "AAC", "Video + audio"};
    private static final ExecutorService QUEUE = Executors.newSingleThreadExecutor();
    private final ArrayList<Uri> inputs = new ArrayList<>();
    private final ArrayList<String> names = new ArrayList<>();
    private LinearLayout root, body, fileRows, resultBar;
    private Spinner tools, format;
    private EditText url, times;
    private CheckBox keep;
    private SeekBar speed;
    private Button run, play;
    private TextView report;
    private ProgressBar progress;
    private ScrollView scroll;
    private boolean busy;
    private File output;
    private ResultStore results;
    private String pendingSave;
    private MediaPlayer player;
    private Engine engine;
    private int selection = -1;
    private String savedUrl = "", savedRanges = "";
    private int savedSpeed = 10;
    private boolean savedKeep;

    private int dp(int n) {return Math.round(getResources().getDisplayMetrics().density*n);}
    private GradientDrawable panel(int color) {
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(color);
        bg.setCornerRadius(dp(14));
        return bg;
    }
    private LinearLayout group(boolean horizontal) {
        LinearLayout row = new LinearLayout(this);
        row.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        return row;
    }
    private void add(LinearLayout parent, View view, int top) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1,-2);
        p.topMargin = dp(top);
        parent.addView(view,p);
    }
    private void cell(LinearLayout parent, View v, float weight) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(weight==0 ? dp(46) : 0, -2, weight);
        if (parent.getChildCount()>0) p.leftMargin = dp(6);
        p.gravity = Gravity.CENTER_VERTICAL;
        parent.addView(v,p);
    }
    private TextView text(String value,int size,int color,boolean bold) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextColor(color);
        t.setTextSize(size);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        return t;
    }
    private Button button(String label, boolean primary, Runnable click) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setBackground(panel(primary ? MINT : BUTTON));
        b.setTextColor(primary ? INK : PAPER);
        b.setPadding(dp(6),dp(9),dp(6),dp(9));
        b.setMinHeight(dp(48));
        b.setMinimumWidth(0);
        b.setOnClickListener(v -> {if (!busy) click.run();});
        return b;
    }
    private Spinner choices(String[] values) {
        Spinner s = new Spinner(this);
        ArrayAdapter<String> a = new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,values);
        a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        s.setAdapter(a);
        s.setMinimumHeight(dp(50));
        return s;
    }
    private EditText input(String hint, boolean multiline) {
        EditText t = new EditText(this);
        t.setTextColor(PAPER);
        t.setHintTextColor(MUTED);
        t.setHint(hint);
        t.setTextSize(16);
        t.setMinLines(multiline ? 2 : 1);
        t.setInputType(InputType.TYPE_CLASS_TEXT | (multiline ?
                InputType.TYPE_TEXT_FLAG_MULTI_LINE : InputType.TYPE_TEXT_VARIATION_URI));
        t.setSingleLine(!multiline);
        return t;
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        engine = new Engine(this);
        results = new ResultStore(getNoBackupFilesDir());
        pendingSave = state == null ? null : state.getString("pendingSave");
        File cache = getCacheDir();
        QUEUE.execute(() -> {
            results.tidy();
            File[] stale = cache.listFiles(file -> file.getName().startsWith("job-")
                    && file.lastModified() < System.currentTimeMillis() - 86400000L);
            if (stale!=null) for (File file:stale) ResultStore.remove(file);
        });
        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        root = group(false);
        root.setPadding(dp(20), dp(18), dp(20), dp(32));
        scroll.addView(root);
        if (android.os.Build.VERSION.SDK_INT >= 35) {
            scroll.setOnApplyWindowInsetsListener((v, insets) -> {
                v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                        insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
                return insets;
            });
        }
        setContentView(scroll);
        LinearLayout title = group(true);
        cell(title,text("TrimToFit",29,PAPER,true),1);
        Button check = button("Device check",false,()->tools.setSelection(5));
        cell(title,check,.84f);
        add(root,title,0);
        add(root,text("TOOL",12,MINT,true),22);
        tools = choices(TOOLS);
        add(root, tools,0);
        body = group(false);
        body.setBackground(panel(PANEL));
        body.setPadding(dp(15), dp(15), dp(15), dp(15));
        add(root,body,10);
        run = button("Process",true,this::start);
        add(root, run,16);
        progress = new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setIndeterminate(true);
        progress.setVisibility(View.GONE);
        add(root,progress,10);
        report = text("Preview the result, then save a copy.",15,MUTED,false);
        report.setTextIsSelectable(true);
        add(root,report,14);
        resultBar = group(true);
        play = button("Preview",false,this::listen);
        cell(resultBar,play,1);
        cell(resultBar,button("Save copy",true,this::save),1);
        Button clear = button("×",false,this::discard);
        clear.setContentDescription("Clear private result");
        cell(resultBar,clear,0);
        resultBar.setVisibility(View.GONE);
        add(root,resultBar,14);
        tools.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> parent, View v, int pos, long id) {
                if (selection!=pos) drawTool(pos);
            }
            public void onNothingSelected(AdapterView<?> parent) {}
        });
        drawTool(0);
        output = results.current();
        if (output != null) {
            report.setText("Last result available\n" + output.getName());
            resultBar.setVisibility(View.VISIBLE);
        }
    }

    private void drawTool(int pos) {
        if (selection==0) {savedRanges=times.getText().toString(); savedKeep=keep.isChecked();}
        if (selection==1) savedSpeed=speed.getProgress();
        if (selection==4) savedUrl=url.getText().toString();
        selection=pos;
        body.removeAllViews();
        if (pos<4) {
            add(body,text(pos==3 ? "Files in playback order" : "Audio or video",17,PAPER,true),0);
            fileRows=group(false);
            add(body,fileRows,4);
            renderFiles();
            LinearLayout pickRow=group(true);
            cell(pickRow,button(pos==3 ? "Add files" : "Choose file",false,this::pick),1);
            if (pos==3) cell(pickRow,button("Clear list",false,()->{
                inputs.clear(); names.clear(); renderFiles();
            }),.7f);
            add(body,pickRow,8);
        }
        if (pos==0) {
            add(body,text("Time ranges",17,PAPER,true),20);
            add(body,text("One per line. Use seconds or h:mm:ss.sss.",14,MUTED,false),5);
            times=input("0:03 - 0:10\n0:30 - 0:45.500",true);
            times.setText(savedRanges);
            add(body,times,4);
            keep=new CheckBox(this);
            keep.setText("Keep only these ranges");
            keep.setChecked(savedKeep);
            add(body,keep,4);
            add(body,text("When this box is clear, the listed ranges are removed.",13,MUTED,false),0);
        } else if (pos==1) {
            TextView speedText=text("",17,PAPER,true);
            add(body,speedText,18);
            speed=new SeekBar(this);
            speed.setMax(30);
            speed.setMinimumHeight(dp(48));
            speed.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
                public void onProgressChanged(SeekBar bar,int n,boolean user) {
                    speedText.setText(String.format(Locale.US,"Speed   %.2f×",.5+n*.05));
                }
                public void onStartTrackingTouch(SeekBar s) {}
                public void onStopTrackingTouch(SeekBar s) {}
            });
            speed.setProgress(savedSpeed);
            speedText.setText(String.format(Locale.US,"Speed   %.2f×",.5+savedSpeed*.05));
            add(body,speed,6);
        } else if (pos==4) {
            add(body,text("YouTube link",17,PAPER,true),0);
            url=input("https://youtu.be/…",false);
            url.setText(savedUrl);
            add(body,url,8);
            add(body,text("Choose one recorded video you have permission to download.",14,MUTED,false),6);
        } else if (pos==5) {
            add(body,text("Test this phone",19,PAPER,true),0);
            add(body,text("Creates a two-second tone, tests six audio formats, trimming, speed and merging, then loads the YouTube tools. This check runs offline.",15,MUTED,false),10);
        }
        if (pos!=5) {
            add(body,text("Output",15,MINT,true),15);
            format=choices(pos==4 ? DOWNLOAD : AUDIO);
            add(body,format,0);
        }
        run.setText(new String[]{"Apply ranges","Change speed","Convert to audio","Merge in order",
                "Download","Run offline check"}[pos]);
    }

    private void renderFiles() {
        fileRows.removeAllViews();
        int count=selection==3 ? names.size() : Math.min(1,names.size());
        for (int i=0; i<count; i++) {
            final int index=i;
            LinearLayout row=group(true);
            cell(row,text((selection==3 ? (i+1)+". " : "")+names.get(i),14,MUTED,false),1);
            if (selection==3) {
                if (i>0) {
                    Button up = button("↑",false,()->{
                        Collections.swap(names,index,index-1);
                        Collections.swap(inputs,index,index-1);
                        renderFiles();
                    });
                    up.setContentDescription("Move up");
                    cell(row,up,0);
                }
                Button delete=button("×",false,()->{names.remove(index);inputs.remove(index);renderFiles();});
                delete.setContentDescription("Remove file");
                cell(row,delete,0);
            }
            add(fileRows,row,6);
        }
    }
    private void pick() {
        Intent open = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE);
        open.setType("*/*").putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"audio/*","video/*","application/ogg"})
            .putExtra(Intent.EXTRA_ALLOW_MULTIPLE,selection==3);
        try { startActivityForResult(open,PICK); }
        catch (Exception e) { error(e); }
    }
    private void addUri(Uri uri) {
        if (uri==null || !"content".equals(uri.getScheme())) return;
        String title = "Clip "+(names.size()+1);
        try (Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)) {
            if (c!=null && c.moveToFirst() && !c.isNull(0)) title=c.getString(0);
        } catch (Exception ignored) {}
        inputs.add(uri);
        names.add(title);
    }
    @Override protected void onActivityResult(int code,int result,Intent data) {
        super.onActivityResult(code,result,data);
        String requested = pendingSave;
        if (code == SAVE) pendingSave = null;
        if (result!=RESULT_OK || data==null) return;
        if (code==PICK) {
            if (selection!=3) {inputs.clear();names.clear();}
            if (data.getClipData()!=null) {
                for (int i=0; i<data.getClipData().getItemCount(); i++)
                    addUri(data.getClipData().getItemAt(i).getUri());
            } else addUri(data.getData());
            renderFiles();
        } else if (code==SAVE && data.getData()!=null) {
            if (!hasResult()) return;
            if (requested == null || !requested.equals(output.getParentFile().getName())) {
                error(new IOException("The selected result changed. Choose Save copy again."));
                return;
            }
            final Uri target=data.getData();
            final File file=output;
            lock(true);
            report.setText("Saving…");
            QUEUE.execute(()->{
                try (InputStream in=ResultStore.open(file);
                     OutputStream out=getContentResolver().openOutputStream(target,"w")) {
                    Engine.copy(in,out);
                } catch (Exception e) {
                    post(()->error(e));
                    return;
                }
                post(()->{
                    lock(false);
                    report.setTextColor(MINT);
                    report.setText("Saved a copy of "+file.getName());
                });
            });
        }
    }
    private void setEnabled(View v,boolean on) {
        v.setEnabled(on);
        if (v instanceof ViewGroup && !(v instanceof Spinner)) {
            ViewGroup g=(ViewGroup)v;
            for (int i=0;i<g.getChildCount();i++) setEnabled(g.getChildAt(i),on);
        }
    }
    private void lock(boolean on) {
        busy=on;
        if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        tools.setEnabled(!on);
        setEnabled(body,!on);
        run.setEnabled(!on);
        run.setAlpha(on ? .5f : 1f);
        progress.setVisibility(on ? View.VISIBLE : View.GONE);
        resultBar.setVisibility(output!=null && !on ? View.VISIBLE : View.GONE);
    }
    private void post(Runnable task) {
        runOnUiThread(()->{if (!isFinishing() && !isDestroyed()) task.run();});
    }
    private boolean hasResult() {
        if (ResultStore.readable(output)) return true;
        stop();
        output = null;
        error(new IOException(ResultStore.MISSING));
        return false;
    }

    private void discard() {
        if (!hasResult()) return;
        final File target = output;
        new android.app.AlertDialog.Builder(this)
            .setTitle("Clear this result?")
            .setMessage("This removes the app's private copy. Files saved elsewhere stay in place.")
            .setNegativeButton("Cancel",null)
            .setPositiveButton("Clear", (dialog,which)->{
                stop();
                lock(true);
                QUEUE.execute(()->{
                    try {
                        results.discard(target);
                        post(()->{
                            output = null;
                            lock(false);
                            report.setTextColor(MUTED);
                            report.setText("Private copy cleared.");
                        });
                    } catch (IOException e) {post(()->error(e));}
                });
            }).show();
    }

    private void error(Exception e) {
        if (output != null && !ResultStore.readable(output)) {
            stop();
            output = null;
        }
        lock(false);
        report.setTextColor(0xffffb4a6);
        String msg=e.getMessage();
        report.setText((msg==null ? e.toString() : msg)+(output==null ? "" : "\nAvailable result • "+output.getName()));
        bottom();
    }
    private void bottom() {scroll.post(()->scroll.fullScroll(View.FOCUS_DOWN));}
    private void start() {
        final int pos=selection;
        final List<Uri> files=new ArrayList<>(inputs);
        final JSONObject job=new JSONObject();
        try {
            if (pos<4 && files.isEmpty()) throw new IOException("Choose a file first.");
            if (pos==3 && files.size()<2) throw new IOException("Add at least two files.");
            job.put("mode",MODES[pos]);
            if (pos<4) job.put("title",pos==3 ? "merged" : names.get(0));
            if (pos==0) job.put("ranges",times.getText().toString()).put("keep",keep.isChecked());
            if (pos==1) job.put("speed",.5+speed.getProgress()*.05);
            if (pos==4) job.put("url",url.getText().toString().trim());
            if (pos!=5) job.put("format",format.getSelectedItemPosition()==6 ? "video" :
                    format.getSelectedItem().toString().toLowerCase(Locale.US));
        } catch(Exception e) {error(e);return;}
        stop();
        lock(true);
        report.setTextColor(MUTED);
        report.setText("Preparing…");
        bottom();
        QUEUE.execute(()->{
            File work=new File(getCacheDir(),"job-"+UUID.randomUUID());
            try {
                if (!work.mkdirs()) throw new IOException("Cannot create work folder.");
                job.put("work",work.getAbsolutePath());
                JSONArray paths=new JSONArray();
                int count=pos>=4 ? 0 : pos==3 ? files.size() : 1;
                for (int i=0;i<count;i++) {
                    String message="Reading file "+(i+1)+" of "+count+"…";
                    post(()->report.setText(message));
                    File local=new File(work,"input-"+i+".media");
                    try (InputStream in=getContentResolver().openInputStream(files.get(i));
                         OutputStream out=new FileOutputStream(local)) {Engine.copy(in,out);}
                    paths.put(local.getAbsolutePath());
                }
                job.put("inputs",paths);
                JSONObject done=engine.process(job,msg->post(()->report.setText(msg)));
                long duration = done.getLong("duration");
                File next = results.publish(work,new File(done.getString("output")));
                String info=String.format(Locale.US,"%s%s  ·  %.2f s  ·  %.1f KB",
                    pos==5 ? "Offline check passed. Live YouTube was not tested.\n" : "Ready to save\n",
                    next.getName(), duration/1000.,next.length()/1024.);
                post(()->{
                    output = next;
                    if (!hasResult()) return;
                    lock(false);
                    report.setTextColor(MINT);
                    report.setText(info);
                    bottom();
                });
            } catch(Exception e) {
                post(()->error(e));
            } finally {
                // All published results live outside the scratch tree.
                ResultStore.remove(work);
            }
        });
    }
    private void stop() {
        if (player!=null) {player.release();player=null;}
        if (play!=null) play.setText("Preview");
    }
    private void listen() {
        if (player!=null) {stop();return;}
        if (!hasResult()) return;
        try {
            player=new MediaPlayer();
            try (FileInputStream media = ResultStore.open(output)) {
                player.setDataSource(media.getFD());
            }
            player.setOnPreparedListener(mp->{if(mp==player) mp.start();});
            player.setOnCompletionListener(mp->stop());
            player.setOnErrorListener((mp,a,b)->{stop();report.setText("Preview unavailable. Save the file to play it in another app.");return true;});
            play.setText("Stop");
            player.prepareAsync();
        } catch (Exception e) {stop();error(e);}
    }
    private void save() {
        if (!hasResult()) return;
        stop();
        String ext=output.getName().substring(output.getName().lastIndexOf('.')+1);
        String mime=android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
        if (ext.equals("m4a")) mime="audio/mp4";
        try {
            pendingSave = output.getParentFile().getName();
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType(mime==null ? "application/octet-stream" : mime)
                .putExtra(Intent.EXTRA_TITLE,output.getName()),SAVE);
        } catch(Exception e) {pendingSave=null;error(e);}
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("pendingSave",pendingSave);
    }
    @Override protected void onStop() {stop();super.onStop();}
}
