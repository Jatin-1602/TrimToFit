package app.trimtofit;

import android.content.Context;
import android.system.Os;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import org.json.JSONObject;

/** Runs the shared Python engine (worker.py) in its own process with app-private files. */
final class Engine {
    interface Listener {
        void status(String text);
        void progress(double fraction);
    }

    static final class Cancelled extends IOException {
        Cancelled() { super("Cancelled."); }
    }

    private final Context app;
    private final File bin;
    private final File runtime;
    private volatile Process current;
    private volatile boolean cancelled;

    Engine(Context context) {
        app = context.getApplicationContext();
        bin = new File(app.getApplicationInfo().nativeLibraryDir);
        runtime = new File(app.getNoBackupFilesDir(), "runtime");
    }

    static void copy(InputStream in, OutputStream out) throws IOException {
        if (in == null || out == null) throw new IOException("Cannot open the selected document.");
        byte[] buffer = new byte[131072];
        int n;
        while ((n = in.read(buffer)) != -1) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
            out.write(buffer, 0, n);
        }
        out.flush();
    }

    private static File under(File base, String name) throws IOException {
        File path = new File(base, name);
        if (!path.getCanonicalPath().startsWith(base.getCanonicalPath() + File.separator))
            throw new IOException("Invalid packaged file.");
        return path;
    }

    /** Unpack the tools once per app version. */
    private void install(Listener progress) throws Exception {
        String revision = String.valueOf(app.getPackageManager().getPackageInfo(app.getPackageName(), 0).lastUpdateTime);
        if (new File(runtime, revision).isFile()) return;
        progress.status("Preparing the audio tools (first use only)…");
        File stage = new File(app.getNoBackupFilesDir(), "preparing");
        ResultStore.remove(stage);
        if (!stage.mkdirs()) throw new IOException("Cannot create the engine folder.");
        try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(
                app.getAssets().open("engine.zip"), 131072))) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (entry.isDirectory()) continue;
                File target = under(stage, entry.getName());
                target.getParentFile().mkdirs();
                try (FileOutputStream out = new FileOutputStream(target)) {
                    copy(zip, out);
                }
            }
        }
        try (BufferedReader list = new BufferedReader(new FileReader(new File(stage, "links.tsv")))) {
            String line;
            while ((line = list.readLine()) != null) {
                if (line.isEmpty()) continue;
                String[] pair = line.split("\t");
                File alias = under(stage, pair[0]);
                if (pair[1].startsWith("/") || pair[1].contains("..")) throw new IOException("Invalid alias.");
                Os.symlink(pair[1], alias.getAbsolutePath());
            }
        }
        if (!new File(stage, revision).createNewFile()) throw new IOException("Cannot complete installation.");
        ResultStore.remove(runtime);
        if (!stage.renameTo(runtime)) throw new IOException("Cannot install processing tools.");
    }

    /** Stop the running job, if any. The waiting process() call throws Cancelled. */
    void cancel() {
        cancelled = true;
        Process p = current;
        if (p != null) p.destroy();
    }

    /** Run one job. Returns the worker's final {"done": true, ...} object. */
    JSONObject process(JSONObject request, Listener listener) throws Exception {
        cancelled = false;
        install(listener);
        if (cancelled) throw new Cancelled();
        File work = new File(request.getString("work"));
        File python = new File(runtime, "python/usr");
        File script = new File(runtime, "code/worker.py");
        ProcessBuilder builder = new ProcessBuilder(new File(bin, "libpython.so").getAbsolutePath(),
                "-B", "-u", script.getAbsolutePath());
        builder.directory(work);
        builder.redirectErrorStream(true);
        Map<String, String> env = builder.environment();
        env.put("LD_LIBRARY_PATH", python + "/lib:" + runtime + "/ffmpeg/usr/lib");
        env.put("PYTHONHOME", python.getAbsolutePath());
        env.put("PYTHONPATH", new File(runtime, "code").getAbsolutePath());
        env.put("PYTHONUTF8", "1");
        env.put("PYTHONNOUSERSITE", "1");
        env.put("SSL_CERT_FILE", python + "/etc/tls/cert.pem");
        env.put("HOME", app.getFilesDir().getAbsolutePath());
        env.put("TMPDIR", work.getAbsolutePath());
        env.put("TRIMTOFIT_FFMPEG", bin + "/libffmpeg.so");
        env.put("TRIMTOFIT_FFPROBE", bin + "/libffprobe.so");
        env.put("TRIMTOFIT_QJS", bin + "/libqjs.so");
        Process child = builder.start();
        current = child;
        String detail = "";
        JSONObject result = null;
        try {
            try (OutputStream in = child.getOutputStream()) {
                in.write(request.toString().getBytes(StandardCharsets.UTF_8));
            }
            try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                    child.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = reader.readLine()) != null) {
                    if (line.trim().isEmpty()) continue;
                    JSONObject event;
                    try { event = new JSONObject(line); }
                    catch (org.json.JSONException ignored) {
                        detail = line.substring(0, Math.min(420, line.length()));
                        continue;
                    }
                    if (event.has("status")) listener.status(event.getString("status"));
                    if (event.has("progress")) listener.progress(event.getDouble("progress"));
                    if (event.has("error")) throw new IOException(event.getString("error"));
                    if (event.optBoolean("done")) result = event;
                }
            }
            int exit = child.waitFor();
            if (cancelled) throw new Cancelled();
            if (exit != 0 || result == null) throw new IOException("Engine stopped (" + exit + "). " + detail);
            return result;
        } catch (IOException e) {
            if (cancelled) throw new Cancelled();
            throw e;
        } finally {
            current = null;
            child.destroy();
        }
    }
}
