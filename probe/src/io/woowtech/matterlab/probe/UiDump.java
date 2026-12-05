package io.woowtech.matterlab.probe;

import android.app.Activity;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.content.Context;
import android.graphics.Point;
import android.graphics.Rect;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import android.util.Xml;
import android.view.Display;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityNodeInfo;
import org.xmlpull.v1.XmlSerializer;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.concurrent.TimeoutException;

/**
 * Explicit own-package instrumentation; observes the active accessibility window.
 * Does not launch activities, wait for global idle, inject input, or adopt permissions.
 * Only the private XML contains UI values. Instrumentation results contain no labels.
 */
@SuppressWarnings("deprecation")
public final class UiDump extends Instrumentation {
    private static final String OUTPUT = "ui-dump.xml";
    private static final String TEMPORARY = "ui-dump.xml.tmp";
    private static final long ROOT_RETRY_MS = 5000;
    private static final long OPERATION_MS = 10000;
    private static final long SELF_STOP_MS = 12000;
    private static final int MAX_NODES = 2000;
    private static final int MAX_DEPTH = 64;
    private static final int MAX_ATTRIBUTE_CHARS = 4096;
    private static final int MAX_XML_BYTES = 1024 * 1024;
    private final Object completionLock = new Object();
    private volatile boolean completed;
    private volatile int nodeCount;
    private volatile int rootAttempts;
    private volatile boolean cacheCleared;
    private long startedAt;
    private long deadline;

    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        startedAt = SystemClock.elapsedRealtime();
        deadline = startedAt + OPERATION_MS;
        // Blocking accessibility/Binder calls run on the instrumentation thread,
        // not this main looper. finish() can itself block or fail while connecting.
        Handler guard = new Handler(Looper.getMainLooper());
        guard.postDelayed(() -> {
            Thread finisher = new Thread(() -> fail(new TimeoutException()), "UiDump-timeout");
            finisher.setDaemon(true);
            finisher.start();
        }, OPERATION_MS);
        // Last resort for this own, instrumented process only. No vendor PID.
        guard.postDelayed(() -> Process.killProcess(Process.myPid()), SELF_STOP_MS);
        start();
    }

    @Override public void onStart() {
        AccessibilityNodeInfo root = null;
        File temporary = null;
        try {
            Context context = getTargetContext();
            temporary = new File(context.getFilesDir(), TEMPORARY);
            File destination = new File(context.getFilesDir(), OUTPUT);
            if (temporary.exists() && !temporary.delete()) throw new IOException();
            // The host also removes the old file. Never expose it after a failure.
            if (destination.exists() && !destination.delete()) throw new IOException();
            checkDeadline();
            UiAutomation automation = getUiAutomation(
                    UiAutomation.FLAG_DONT_SUPPRESS_ACCESSIBILITY_SERVICES);
            if (automation == null) throw new IllegalStateException();
            root = getFreshRoot(automation);

            WindowManager manager = (WindowManager) context.getSystemService(Context.WINDOW_SERVICE);
            if (manager == null) throw new IllegalStateException();
            Display display = manager.getDefaultDisplay();
            Point size = new Point();
            display.getRealSize(size);
            Rect screen = new Rect(0, 0, size.x, size.y);
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            XmlSerializer xml = Xml.newSerializer();
            xml.setOutput(new BoundedOutput(bytes), "UTF-8");
            xml.startDocument("UTF-8", true);
            xml.startTag("", "hierarchy");
            xml.attribute("", "rotation", Integer.toString(display.getRotation()));
            xml.attribute("", "captured-at-elapsed-ms",
                    Long.toString(SystemClock.elapsedRealtime()));
            writeNode(xml, root, 0, 0, screen);
            xml.endTag("", "hierarchy");
            xml.endDocument();
            xml.flush();
            if (nodeCount == 0) throw new IllegalStateException();
            checkDeadline();
            byte[] output = bytes.toByteArray();
            try (FileOutputStream stream = context.openFileOutput(TEMPORARY, Context.MODE_PRIVATE)) {
                stream.write(output);
                stream.flush();
            }
            // Only a fully serialized file can be published. A timeout that wins
            // this lock prevents a delayed Binder call from publishing afterwards.
            synchronized (completionLock) {
                checkDeadline();
                if (!temporary.renameTo(destination)) throw new IOException();
                completed = true;
            }
            finishSafely(Activity.RESULT_OK, result(true, null, output.length));
        } catch (Throwable error) {
            fail(error);
        } finally {
            if (root != null) root.recycle();
            if (temporary != null) temporary.delete();
        }
    }

    private AccessibilityNodeInfo getFreshRoot(UiAutomation automation) throws Exception {
        long rootDeadline = Math.min(deadline, SystemClock.elapsedRealtime() + ROOT_RETRY_MS);
        while (SystemClock.elapsedRealtime() < rootDeadline) {
            checkDeadline();
            // Public API verified in Android 35; older supported SDKs still use
            // a new UiAutomation connection plus AccessibilityNodeInfo.refresh().
            if (Build.VERSION.SDK_INT >= 35) cacheCleared |= automation.clearCache();
            rootAttempts++;
            AccessibilityNodeInfo candidate = automation.getRootInActiveWindow();
            if (candidate != null) {
                boolean keep = false;
                try {
                    boolean refreshed = candidate.refresh();
                    checkDeadline();
                    if (SystemClock.elapsedRealtime() >= rootDeadline) throw new TimeoutException();
                    if (refreshed) {
                        keep = true;
                        return candidate;
                    }
                } finally {
                    if (!keep) candidate.recycle();
                }
            }
            long remaining = rootDeadline - SystemClock.elapsedRealtime();
            if (remaining > 0) Thread.sleep(Math.min(100, remaining));
        }
        throw new TimeoutException();
    }

    private void writeNode(XmlSerializer xml, AccessibilityNodeInfo node, int index,
                           int depth, Rect screen) throws Exception {
        checkDeadline();
        if (depth > MAX_DEPTH || ++nodeCount > MAX_NODES) throw new SnapshotLimitException();
        xml.startTag("", "node");
        xml.attribute("", "index", Integer.toString(index));
        attribute(xml, "text", node.isPassword() ? "[redacted]" : node.getText());
        attribute(xml, "resource-id", node.getViewIdResourceName());
        attribute(xml, "class", node.getClassName());
        attribute(xml, "package", node.getPackageName());
        attribute(xml, "content-desc", node.isPassword() ? "[redacted]" : node.getContentDescription());
        xml.attribute("", "checkable", Boolean.toString(node.isCheckable()));
        xml.attribute("", "checked", Boolean.toString(node.isChecked()));
        xml.attribute("", "clickable", Boolean.toString(node.isClickable()));
        xml.attribute("", "enabled", Boolean.toString(node.isEnabled()));
        xml.attribute("", "focusable", Boolean.toString(node.isFocusable()));
        xml.attribute("", "focused", Boolean.toString(node.isFocused()));
        xml.attribute("", "scrollable", Boolean.toString(node.isScrollable()));
        xml.attribute("", "long-clickable", Boolean.toString(node.isLongClickable()));
        xml.attribute("", "password", Boolean.toString(node.isPassword()));
        xml.attribute("", "selected", Boolean.toString(node.isSelected()));
        xml.attribute("", "visible-to-user", Boolean.toString(node.isVisibleToUser()));
        AccessibilityNodeInfo.RangeInfo range = node.getRangeInfo();
        if (range != null) {
            xml.attribute("", "range-min", Float.toString(range.getMin()));
            xml.attribute("", "range-max", Float.toString(range.getMax()));
            xml.attribute("", "range-current", Float.toString(range.getCurrent()));
        }
        Rect bounds = new Rect();
        node.getBoundsInScreen(bounds);
        if (!bounds.intersect(screen)) bounds.setEmpty();
        xml.attribute("", "bounds", "[" + bounds.left + "," + bounds.top + "]["
                + bounds.right + "," + bounds.bottom + "]");
        int children = node.getChildCount();
        if (children > MAX_NODES) throw new SnapshotLimitException();
        for (int i = 0; i < children; i++) {
            checkDeadline();
            AccessibilityNodeInfo child = node.getChild(i);
            if (child == null) continue;
            try {
                // Match uiautomator's visible-child traversal so choose() does
                // not tap an enabled but offscreen/invisible label.
                if (child.isVisibleToUser()) writeNode(xml, child, i, depth + 1, screen);
            } finally {
                child.recycle();
            }
        }
        xml.endTag("", "node");
    }

    private static void attribute(XmlSerializer xml, String name, CharSequence value)
            throws IOException {
        if (value == null) {
            xml.attribute("", name, "");
            return;
        }
        if (value.length() > MAX_ATTRIBUTE_CHARS) throw new SnapshotLimitException();
        String text = value.toString();
        StringBuilder safe = new StringBuilder(text.length());
        for (int i = 0; i < text.length();) {
            int cp = text.codePointAt(i);
            i += Character.charCount(cp);
            boolean valid = cp == 9 || cp == 10 || cp == 13
                    || (cp >= 0x20 && cp <= 0xD7FF)
                    || (cp >= 0xE000 && cp <= 0xFFFD)
                    || (cp >= 0x10000 && cp <= 0x10FFFF);
            safe.appendCodePoint(valid ? cp : 0xFFFD);
        }
        xml.attribute("", name, safe.toString());
    }

    private void checkDeadline() throws TimeoutException {
        if (completed || SystemClock.elapsedRealtime() >= deadline) throw new TimeoutException();
    }

    private Bundle result(boolean success, Throwable error, int bytes) {
        Bundle result = new Bundle();
        result.putBoolean("completed", true);
        result.putBoolean("success", success);
        result.putString("status", success ? "ok" : error instanceof TimeoutException ? "timeout" : "error");
        if (error != null) result.putString("error", error.getClass().getSimpleName());
        result.putInt("node_count", nodeCount);
        result.putInt("root_attempts", rootAttempts);
        result.putInt("xml_bytes", bytes);
        result.putBoolean("cache_cleared", cacheCleared);
        result.putLong("elapsed_ms", SystemClock.elapsedRealtime() - startedAt);
        return result;
    }

    private void fail(Throwable error) {
        synchronized (completionLock) {
            if (completed) return;
            completed = true;
        }
        finishSafely(Activity.RESULT_CANCELED, result(false, error, 0));
    }

    private void finishSafely(int code, Bundle details) {
        try {
            // Preserve a safe result even if framework disconnect blocks below.
            sendStatus(0, details);
        } catch (Throwable ignored) {
            // The caller's transport may already be gone.
        }
        try {
            finish(code, details);
        } catch (Throwable error) {
            // A connection still being established may reject disconnect inside
            // finish(). Emit only safe metadata; the own-process watchdog remains.
            try {
                sendStatus(Activity.RESULT_CANCELED, result(false, error, 0));
            } catch (Throwable ignored) {
                // No exception messages, stacks, or UI labels in our output.
            }
        }
    }

    private static final class SnapshotLimitException extends IOException {}

    private static final class BoundedOutput extends OutputStream {
        private final OutputStream target;
        private int count;
        BoundedOutput(OutputStream target) { this.target = target; }
        @Override public void write(int value) throws IOException {
            if (count >= MAX_XML_BYTES) throw new SnapshotLimitException();
            target.write(value);
            count++;
        }
        @Override public void write(byte[] data, int offset, int length) throws IOException {
            if (length > MAX_XML_BYTES - count) throw new SnapshotLimitException();
            target.write(data, offset, length);
            count += length;
        }
        @Override public void flush() throws IOException { target.flush(); }
    }
}
