"""Inspect the actual Smart Life camera preview without retaining QR pixels."""
from pathlib import Path
import json
import cv2
import numpy as np
import time
import re
from camera_input import expected_payload, public_control


def inspect(adb):
    expected = expected_payload()
    frame = cv2.imdecode(np.frombuffer(adb('exec-out', 'screencap', '-p', binary=True),
                                      dtype=np.uint8), cv2.IMREAD_COLOR)
    report = {'source': 'Actual Smart Life scanner screen from adb screencap',
              'public_camera_control': public_control(),
              'preview_image_saved_or_uploaded_by_decoder': False,
              'public_preview_screenshots_saved_by_ui_driver': public_control(),
              'decoded_payload_saved_or_uploaded': False}
    if public_control():
        # Keep only numeric stream fields, never the full service dump or camera data.
        camera_dump = adb('shell', 'dumpsys', 'media.camera', check=False)
        stream_fields = []
        camera_id = stream_id = None
        for line in camera_dump.splitlines():
            camera_match = re.search(r'Camera device\s+(\d+)\b', line, flags=re.IGNORECASE)
            stream_match = re.search(r'\bStream\s+(\d+)\s*:', line, flags=re.IGNORECASE)
            if camera_match:
                camera_id, stream_id = int(camera_match.group(1)), None
            if stream_match:
                stream_id = int(stream_match.group(1))
            fields = re.findall(r'\b(width|height|format)\s*[:=]\s*(0x[0-9a-f]+|\d+)',
                                line, flags=re.IGNORECASE)
            if fields:
                stream_fields.append(dict(camera_id=camera_id, stream_id=stream_id,
                                          **{key.lower(): value for key, value in fields}))
        report['camera_service_numeric_stream_fields'] = stream_fields
        report['smartlife_package_listed_in_camera_service_dump'] = 'com.tuya.smartlife' in camera_dump
    if frame is None:
        report['status'] = 'screen_capture_decode_failed'
    else:
        decoded, corners, _ = cv2.QRCodeDetector().detectAndDecode(frame)
        report.update(status='inspected', resolution=[frame.shape[1], frame.shape[0]],
                      qr_detected=corners is not None,
                      qr_decoded=bool(decoded), matches_expected_payload=decoded == expected,
                      matches_original_node_payload=decoded == expected if not public_control() else None,
                      qr_bounds=corners.round(1).tolist() if corners is not None else None,
                      note='An independent decoder seeing the preview does not prove Smart Life decoded it or paired a device.')
    path = Path('artifacts/qr-preview-check.json')
    previous = json.loads(path.read_text()) if path.exists() else {}
    attempts = previous.get('attempts', [])
    attempts.append(dict(report))
    report['attempts'] = attempts
    path.write_text(json.dumps(report, indent=2))
    return report


def independent_camera(adb):
    """Read actual Camera API pixels only when the source is the public fixture."""
    if not public_control():
        raise ValueError('Independent camera artifacts require public camera control')
    expected = expected_payload()
    metadata = json.loads(Path('artifacts/qr-camera.json').read_text())
    if metadata.get('public_camera_control') is not True:
        raise ValueError('Public camera source was not prepared')
    package = 'io.woowtech.matterlab.probe'
    report = {'public_camera_control': True, 'source': 'Independent Android Camera NV21 preview callback'}
    try:
        adb('shell', 'am', 'force-stop', package)
        adb('shell', 'run-as', package, 'rm', '-f', 'files/camera-probe.json', 'files/camera-frame.png')
        adb('shell', 'pm', 'grant', package, 'android.permission.CAMERA')
        adb('shell', 'am', 'start', '-n', package + '/.CameraProbe',
            '--ez', 'camera_control', 'true')
        deadline = time.monotonic() + 35
        details = {}
        while time.monotonic() < deadline:
            raw = adb('shell', 'run-as', package, 'cat', 'files/camera-probe.json', check=False)
            try:
                details = json.loads(raw)
            except ValueError:
                pass
            if details.get('completed'):
                break
            time.sleep(1)
        report['camera_api'] = details
        if details.get('completed') and not details.get('error'):
            data = adb('exec-out', 'run-as', package, 'cat', 'files/camera-frame.png', binary=True)
            frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
            if frame is None:
                raise ValueError('Camera frame PNG is invalid')
            Path('artifacts/camera-independent-frame.png').write_bytes(data)
            decoded, corners, _ = cv2.QRCodeDetector().detectAndDecode(frame)
            report.update(qr_detected=corners is not None, matches_public_payload=decoded == expected,
                          frame_uploaded=True, frame_resolution=[frame.shape[1], frame.shape[0]])
            Path('artifacts/camera-independent-preview.png').write_bytes(
                adb('exec-out', 'screencap', '-p', binary=True))
        else:
            report['status'] = 'camera_probe_failed_or_timed_out'
    except Exception as exc:
        report['diagnostic_error'] = type(exc).__name__
    finally:
        adb('shell', 'am', 'force-stop', package, check=False)
        Path('artifacts/camera-independent.json').write_text(json.dumps(report, indent=2))
    return report
