package io.woowtech.matterlab.probe;

import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.ImageFormat;
import android.hardware.Camera;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.AtomicFile;
import android.view.Gravity;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.TextView;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CancellationException;
import java.util.concurrent.TimeoutException;

/** Explicit host-only public camera control. Never reads pairing or account data. */
@SuppressWarnings("deprecation")
public class CameraProbe extends Activity implements SurfaceHolder.Callback, Camera.PreviewCallback {
    private static final long TIMEOUT_MS = 20000;
    private static final long SETTLE_MS = 2000;
    private static final int DISCARD_FRAMES = 5;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable timeout = () -> complete(new TimeoutException());
    private Camera camera;
    private SurfaceView surface;
    private TextView statusView;
    private boolean enabled;
    private boolean resumed;
    private boolean completed;
    private boolean previewStarted;
    private boolean frameSaved;
    private int cameraId = -1;
    private int width;
    private int height;
    private int frameCount;
    private int yMin = -1;
    private int yMax = -1;
    private long startedAt;
    private long previewStartedAt;
    private String error;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        enabled = getIntent() != null && getIntent().getBooleanExtra("camera_control", false);
        statusView = new TextView(this);
        statusView.setTextColor(0xffffffff);
        statusView.setBackgroundColor(0xcc000000);
        statusView.setPadding(16, 16, 16, 16);
        if (!enabled) {
            statusView.setText("Camera control disabled: explicit camera_control=true is required.");
            setContentView(statusView);
            return;
        }
        startedAt = SystemClock.elapsedRealtime();
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        FrameLayout layout = new FrameLayout(this);
        surface = new SurfaceView(this);
        surface.getHolder().addCallback(this);
        layout.addView(surface, new FrameLayout.LayoutParams(-1, -1, Gravity.CENTER));
        layout.addView(statusView, new FrameLayout.LayoutParams(-1, -2, Gravity.TOP));
        setContentView(layout);
        statusView.setText("Public camera control: waiting for back-camera preview.");
        handler.postDelayed(timeout, TIMEOUT_MS);
        try {
            // Remove only this Activity's previous public-control output, never other probe data.
            File oldFrame = new File(getFilesDir(), "camera-frame.png");
            if (oldFrame.exists() && !oldFrame.delete()) throw new IOException();
            saveReport();
            if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                throw new SecurityException();
            }
        } catch (Exception e) {
            complete(e);
        }
    }

    @Override public void onResume() {
        super.onResume();
        resumed = true;
        startPreview();
    }

    @Override public void surfaceCreated(SurfaceHolder holder) { startPreview(); }
    @Override public void surfaceChanged(SurfaceHolder holder, int format, int w, int h) {
        startPreview();
    }
    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        if (enabled && !completed) complete(new CancellationException());
        releaseCamera();
    }

    private void startPreview() {
        if (!enabled || completed || !resumed || camera != null || surface == null ||
                !surface.getHolder().getSurface().isValid()) return;
        try {
            Camera.CameraInfo info = new Camera.CameraInfo();
            for (int id = 0; id < Camera.getNumberOfCameras(); id++) {
                Camera.getCameraInfo(id, info);
                if (info.facing == Camera.CameraInfo.CAMERA_FACING_BACK) {
                    cameraId = id;
                    break;
                }
            }
            if (cameraId < 0) throw new UnsupportedOperationException();
            camera = Camera.open(cameraId);
            if (camera == null) throw new IllegalStateException();
            camera.setErrorCallback((code, source) -> complete(new IOException()));
            Camera.Parameters parameters = camera.getParameters();
            List<Integer> formats = parameters.getSupportedPreviewFormats();
            if (formats != null && !formats.contains(ImageFormat.NV21)) {
                throw new UnsupportedOperationException();
            }
            List<Camera.Size> sizes = parameters.getSupportedPreviewSizes();
            Camera.Size chosen = parameters.getPreviewSize();
            if (sizes != null && !sizes.isEmpty()) {
                chosen = sizes.get(0);
                for (Camera.Size size : sizes) {
                    if (sizeDistance(size) < sizeDistance(chosen)) chosen = size;
                }
            }
            parameters.setPreviewSize(chosen.width, chosen.height);
            parameters.setPreviewFormat(ImageFormat.NV21);
            camera.setParameters(parameters);
            parameters = camera.getParameters();
            if (parameters.getPreviewFormat() != ImageFormat.NV21) throw new IllegalStateException();
            width = parameters.getPreviewSize().width;
            height = parameters.getPreviewSize().height;
            int rotation = getWindowManager().getDefaultDisplay().getRotation();
            int degrees = rotation == Surface.ROTATION_90 ? 90 : rotation == Surface.ROTATION_180 ? 180 :
                    rotation == Surface.ROTATION_270 ? 270 : 0;
            int displayOrientation = (info.orientation - degrees + 360) % 360;
            camera.setDisplayOrientation(displayOrientation);
            camera.setPreviewDisplay(surface.getHolder());
            camera.setPreviewCallback(this);
            camera.startPreview();
            previewStartedAt = SystemClock.elapsedRealtime();
            previewStarted = true;
            statusView.setText("Public camera control: discarding five frames and waiting at least two seconds.");
            saveReport();
        } catch (Exception e) {
            complete(e);
        }
    }

    private static long sizeDistance(Camera.Size size) {
        return Math.abs(size.width - 640L) + Math.abs(size.height - 480L);
    }

    @Override public void onPreviewFrame(byte[] data, Camera source) {
        if (completed || source != camera || !previewStarted) return;
        frameCount++;
        long now = SystemClock.elapsedRealtime();
        if (now - startedAt >= TIMEOUT_MS) {
            complete(new TimeoutException());
            return;
        }
        if (frameCount <= DISCARD_FRAMES || now - previewStartedAt < SETTLE_MS) return;
        Bitmap bitmap = null;
        try {
            camera.setPreviewCallback(null);
            int pixels = Math.multiplyExact(width, height);
            if (width <= 0 || height <= 0 || data == null || data.length < pixels) {
                throw new IllegalArgumentException();
            }
            int[] gray = new int[pixels];
            yMin = 255;
            yMax = 0;
            for (int i = 0; i < pixels; i++) {
                int y = data[i] & 0xff;
                yMin = Math.min(yMin, y);
                yMax = Math.max(yMax, y);
                gray[i] = 0xff000000 | (y << 16) | (y << 8) | y;
            }
            bitmap = Bitmap.createBitmap(gray, width, height, Bitmap.Config.ARGB_8888);
            try (FileOutputStream stream = openFileOutput("camera-frame.png", MODE_PRIVATE)) {
                if (!bitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)) throw new IOException();
            }
            frameSaved = true;
            complete(null);
        } catch (Exception e) {
            new File(getFilesDir(), "camera-frame.png").delete();
            complete(e);
        } finally {
            if (bitmap != null) bitmap.recycle();
        }
    }

    private void complete(Exception failure) {
        if (!enabled || completed) return;
        completed = true;
        handler.removeCallbacks(timeout);
        error = failure == null ? null : failure.getClass().getSimpleName();
        if (failure != null) releaseCamera();
        try {
            saveReport();
        } catch (Exception e) {
            error = e.getClass().getSimpleName();
            releaseCamera();
            try { saveReport(); } catch (Exception ignored) { }
        }
        statusView.setText(error == null ?
                "Public camera control completed: grayscale NV21 Y frame saved. Live preview remains open for host capture." :
                "Public camera control ended: " + error);
        // No finish(): the host captures this Activity, then force-stops only this probe package.
    }

    private void saveReport() throws Exception {
        JSONObject report = new JSONObject();
        report.put("completed", completed);
        report.put("status", !completed ? "running" : error == null ? "success" : "failed");
        report.put("camera_control", true);
        report.put("camera_id", cameraId);
        report.put("preview_width", width);
        report.put("preview_height", height);
        report.put("preview_format", "NV21");
        report.put("frame_count", frameCount);
        report.put("y_min", yMin < 0 ? JSONObject.NULL : yMin);
        report.put("y_max", yMax < 0 ? JSONObject.NULL : yMax);
        report.put("elapsed_ms", SystemClock.elapsedRealtime() - startedAt);
        report.put("frame_saved", frameSaved);
        report.put("error", error == null ? JSONObject.NULL : error);
        AtomicFile file = new AtomicFile(new File(getFilesDir(), "camera-probe.json"));
        FileOutputStream stream = null;
        try {
            stream = file.startWrite();
            stream.write(report.toString(2).getBytes(StandardCharsets.UTF_8));
            file.finishWrite(stream);
        } catch (Exception e) {
            if (stream != null) file.failWrite(stream);
            throw e;
        }
    }

    private void releaseCamera() {
        Camera owned = camera;
        camera = null;
        if (owned == null) return;
        try { owned.setPreviewCallback(null); } catch (RuntimeException ignored) { }
        try { owned.setErrorCallback(null); } catch (RuntimeException ignored) { }
        try { if (previewStarted) owned.stopPreview(); } catch (RuntimeException ignored) { }
        previewStarted = false;
        try { owned.release(); } catch (RuntimeException ignored) { }
    }

    @Override public void onPause() {
        resumed = false;
        if (enabled && !completed) complete(new CancellationException());
        releaseCamera();
        super.onPause();
    }

    @Override public void onDestroy() {
        if (enabled && !completed) complete(new CancellationException());
        handler.removeCallbacks(timeout);
        releaseCamera();
        super.onDestroy();
    }
}
