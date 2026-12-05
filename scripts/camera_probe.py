"""Inspect the actual Smart Life camera preview without retaining QR pixels."""
from pathlib import Path
import json
import cv2
import numpy as np
from camera_input import expected_payload, public_control


def inspect(adb):
    expected = expected_payload()
    frame = cv2.imdecode(np.frombuffer(adb('exec-out', 'screencap', '-p', binary=True),
                                      dtype=np.uint8), cv2.IMREAD_COLOR)
    report = {'source': 'Actual Smart Life scanner screen from adb screencap',
              'public_camera_control': public_control(),
              'image_saved_or_uploaded': False,
              'decoded_payload_saved_or_uploaded': False}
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
