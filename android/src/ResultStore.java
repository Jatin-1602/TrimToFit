package app.trimtofit;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.UUID;

/**
 * Stores one completed result outside the scratch directory. Only the UI's
 * single worker queue writes here. The latest pointer is replaced atomically.
 */
final class ResultStore {
    private final File root;
    private final File latest;
    static final String MISSING = "This result is no longer available. Process the original file again.";

    ResultStore(File privateDir) {
        root = new File(privateDir, "completed");
        latest = new File(root, "latest");
    }

    static boolean readable(File file) {
        return file != null && file.isFile() && file.canRead() && file.length() > 0
                && !Files.isSymbolicLink(file.toPath());
    }

    static FileInputStream open(File file) throws IOException {
        if (!readable(file)) throw new IOException(MISSING);
        try {
            return new FileInputStream(file);
        } catch (FileNotFoundException gone) {
            throw new IOException(MISSING, gone);
        }
    }

    File current() {
        if (!latest.isFile() || latest.length() != 36) return null;
        try {
            String key = new String(Files.readAllBytes(latest.toPath()), StandardCharsets.US_ASCII);
            if (!UUID.fromString(key).toString().equals(key)) return null;
            File folder = new File(root, key);
            if (Files.isSymbolicLink(folder.toPath())) return null;
            File[] files = folder.listFiles();
            if (files != null && files.length == 1 && readable(files[0])) return files[0];
        } catch (IOException | IllegalArgumentException ignored) {
            // An incomplete pointer must not enable Preview or Save copy.
        }
        return null;
    }

    File publish(File work, File reported) throws IOException {
        // The process resolves its working path. Android can refer to that same
        // location using a different spelling. Validate identity, not path text.
        File source = new File(work, reported.getName());
        if (!readable(source) || !readable(reported)
                || !Files.isSameFile(source.toPath(), reported.toPath())
                || !Files.isSameFile(work.toPath(), reported.getParentFile().toPath())) {
            throw new IOException("No complete media file was produced. Please try again.");
        }
        long expected = source.length();
        String key = UUID.randomUUID().toString();
        File folder = new File(root, key);
        if (!folder.mkdirs()) throw new IOException("Cannot create the result folder. Check free storage.");
        File dest = new File(folder, source.getName());
        File staged = new File(root, "next-" + key);
        boolean committed = false;
        try {
            // Rename on the same volume to avoid copying large media files.
            if (!source.renameTo(dest)) Files.copy(source.toPath(), dest.toPath());
            try (FileInputStream check = open(dest)) {
                if (dest.length() != expected || check.read() == -1)
                    throw new IOException("Incomplete result. Check free storage.");
            }
            try (FileOutputStream pointer = new FileOutputStream(staged)) {
                pointer.write(key.getBytes(StandardCharsets.US_ASCII));
                pointer.getFD().sync();
            }
            // Both entries are in the same app-private directory: replace the pointer atomically.
            try {
                Files.move(staged.toPath(), latest.toPath(), StandardCopyOption.REPLACE_EXISTING,
                        StandardCopyOption.ATOMIC_MOVE);
            } catch (IOException e) {
                throw new IOException("Cannot keep the new result.", e);
            }
            committed = true;
        } finally {
            if (!committed) {
                staged.delete();
                remove(folder);
            }
        }
        prune(key);
        return dest;
    }

    void discard(File file) throws IOException {
        if (file == null || !file.equals(current())) return;
        if (!latest.delete()) throw new IOException("Couldn't clear the local result.");
        remove(file.getParentFile());
    }

    void tidy() {
        File active = current();
        if (active != null) prune(active.getParentFile().getName());
        else if (!latest.exists()) prune("");
    }

    private void prune(String keep) {
        File[] entries = root.listFiles();
        if (entries == null) return;
        for (File entry : entries) {
            String name = entry.getName();
            if (name.equals(keep) || name.equals("latest")) continue;
            if (name.startsWith("next-") || name.matches("[0-9a-f-]{36}")) remove(entry);
        }
    }

    static void remove(File file) {
        if (!Files.isSymbolicLink(file.toPath()) && file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) for (File child : children) remove(child);
        }
        file.delete();
    }
}
