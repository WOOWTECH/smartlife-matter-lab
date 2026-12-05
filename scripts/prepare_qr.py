"""Render a real-node QR or an explicitly selected public camera fixture."""
from pathlib import Path
import json
import png
import qrcode
import cv2
import shutil
from camera_input import expected_payload, public_control

root = Path('runtime/matter')
root.mkdir(parents=True, exist_ok=True)
payload = expected_payload()
if not public_control() and not payload.startswith('MT:'):
    raise ValueError('Expected original Matter QR payload')
qr = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
qr.add_data(payload)
qr.make(fit=True)
matrix = qr.get_matrix()
width, height = 640, 480
# Run16 and AOSP camera-format-converters.c show an origin-anchored rotation crop.
# Shift the unchanged QR into the region visible at both 4:3 and 16:9.
scale = min(5, 180 // len(matrix))
size = len(matrix) * scale
center_x, center_y = 110, height // 2
left, top = center_x-size//2, center_y-size//2
rows = [[255] * width for _ in range(height)]
for y, line in enumerate(matrix):
    for x, black in enumerate(line):
        if black:
            for dy in range(scale):
                rows[top+y*scale+dy][left+x*scale:left+(x+1)*scale] = [0] * scale
image = root / 'pairing.png'
with image.open('wb') as file:
    png.Writer(width, height, greyscale=True, bitdepth=8).write(file, rows)
image.chmod(0o600)
decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(image)))
if decoded != payload:
    raise RuntimeError('Rendered source QR does not decode to original node payload')
if public_control():
    shutil.copyfile(image, 'artifacts/camera-public-source.png')
Path('artifacts/qr-camera.json').write_text(json.dumps({
    'source': 'Public non-Matter camera control' if public_control() else 'Actual RiDDiX commissioning.qrPairingCode, unchanged',
    'public_camera_control': public_control(),
    'camera': 'Android Emulator imagefile back camera',
    'resolution': [width, height], 'source_orientation': 'landscape',
    'qr_center': [center_x, center_y], 'qr_square_pixels': size,
    'placement_note': 'Emulator rotation-crop compensation; public camera control must verify actual App visibility',
    'source_image_decodes_to_expected_payload': True, 'qr_image_uploaded': public_control(),
    'scan_result': 'Must be observed in the real Smart Life UI'}, indent=2))
print('Prepared and decoded camera input; source type is recorded in qr-camera.json.')
