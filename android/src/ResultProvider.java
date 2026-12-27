package app.trimtofit;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/** Read-only access to finished results for Share. Only files registered here are visible. */
public final class ResultProvider extends ContentProvider {
    static final String AUTHORITY = "app.trimtofit.results";
    private static final Map<String, File> FILES = new ConcurrentHashMap<>();
    private static final Map<String, String> NAMES = new ConcurrentHashMap<>();

    /** Make one file shareable under a display name. Returns its content:// address. */
    static Uri register(File file, String displayName) {
        String token = UUID.randomUUID().toString();
        FILES.put(token, file);
        NAMES.put(token, displayName);
        return Uri.parse("content://" + AUTHORITY + "/" + token);
    }

    private static String token(Uri uri) {
        String t = uri.getLastPathSegment();
        if (t == null || !FILES.containsKey(t)) return null;
        return t;
    }

    @Override public boolean onCreate() { return true; }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        String t = token(uri);
        if (t == null || !"r".equals(mode)) throw new FileNotFoundException("Not available");
        return ParcelFileDescriptor.open(FILES.get(t), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override public Cursor query(Uri uri, String[] projection, String sel, String[] args, String order) {
        String t = token(uri);
        if (t == null) return null;
        String[] cols = projection != null ? projection : new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(cols);
        Object[] row = new Object[cols.length];
        for (int i = 0; i < cols.length; i++) {
            if (OpenableColumns.DISPLAY_NAME.equals(cols[i])) row[i] = NAMES.get(t);
            else if (OpenableColumns.SIZE.equals(cols[i])) row[i] = FILES.get(t).length();
        }
        c.addRow(row);
        return c;
    }

    @Override public String getType(Uri uri) {
        String t = token(uri);
        return t == null ? null : MainActivity.mime(NAMES.get(t));
    }

    @Override public Uri insert(Uri uri, ContentValues values) { return null; }

    @Override public int delete(Uri uri, String sel, String[] args) { return 0; }

    @Override public int update(Uri uri, ContentValues values, String sel, String[] args) { return 0; }
}
