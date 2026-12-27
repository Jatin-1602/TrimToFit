package app.trimtofit.check;

import java.io.*;
import java.nio.file.Files;
import java.util.Arrays;

/** Plain JVM exercise of the same storage class compiled into the APK. */
public final class ResultStoreTest {
    private static void require(boolean value, String reason) {
        if (!value) throw new AssertionError(reason);
    }
    public static void main(String[] args) throws Exception {
        File work = new File(args[0]);
        File workerResult = new File(args[1]);
        File priv = new File(args[2]);
        File saved = new File(args[3]);
        ResultStore store = new ResultStore(priv);
        File listed = new File(work, workerResult.getName());
        byte[] bytes = Files.readAllBytes(workerResult.toPath());
        require(bytes.length>0 && Files.isSameFile(listed.toPath(),workerResult.toPath()),"identity");
        if (args[4].equals("alias")) {
            require(!listed.equals(workerResult), "fixture did not reproduce the alias mismatch");
        }
        File ready = store.publish(work, workerResult);
        ResultStore.remove(work);
        require(!work.exists(), "job should be gone");
        require(ready.getName().equals(workerResult.getName()), "display name changed");
        require(ready.equals(store.current()), "output must survive cleanup");
        try (FileInputStream preview = ResultStore.open(ready)) {
            require(preview.getFD().valid() && preview.read()>=0, "unreadable preview");
        }
        // Model activity recreation while the document picker is open.
        store = new ResultStore(priv);
        store.tidy();
        require(ready.equals(store.current()), "lost result on reopening");
        try (InputStream source = ResultStore.open(store.current())) {
            Files.copy(source, saved.toPath());
        }
        require(Arrays.equals(bytes, Files.readAllBytes(saved.toPath())), "export changed the bytes");
        // Two kinds of failure must leave the previous result intact.
        require(work.mkdirs(), "could not create second job");
        File empty = new File(work, ready.getName());
        require(empty.createNewFile(), "empty file setup");
        try {
            store.publish(work, empty);
            throw new AssertionError("accepted empty output");
        } catch (IOException expected) {}
        Files.write(empty.toPath(),bytes);
        try {
            store.publish(work, saved);
            throw new AssertionError("accepted a file outside the job");
        } catch (IOException expected) {}
        require(ready.equals(store.current()) && ready.isFile(), "lost original on failure");
        // Repeating a name is safe. A stale clear action must not discard its successor.
        File next = store.publish(work, empty);
        ResultStore.remove(work);
        store.discard(ready);
        require(!ready.exists() && next.equals(store.current()), "replacing same name");
        store.discard(next);
        require(store.current()==null && !next.exists(), "failed to clear private result");
        require(Arrays.equals(bytes,Files.readAllBytes(saved.toPath())), "cleared external copy");
        try {
            ResultStore.open(next);
            throw new AssertionError("opened stale result");
        } catch (IOException expected) {
            require(ResultStore.MISSING.equals(expected.getMessage()), "unclear missing-file error");
        }
        System.out.println("PASS "+args[4]+" • "+bytes.length+" bytes");
    }
}
