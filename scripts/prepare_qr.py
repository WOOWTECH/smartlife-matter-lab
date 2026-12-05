"""Render the actual node QR for the emulator camera; never upload this image."""
from pathlib import Path
import json
import png
import qrcode

root = Path('runtime/matter')
payload = json.loads((root / 'pairing.json').read_text())['qr_code']
if not payload.startswith('MT:'):
    raise ValueError('Expected original Matter QR payload')
qr = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
qr.add_data(payload)
qr.make(fit=True)
matrix = qr.get_matrix()
width, height = 640, 480
scale = min(10, 400 // len(matrix))
size = len(matrix) * scale
left, top = (width-size)//2, (height-size)//2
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
Path('artifacts/qr-camera.json').write_text(json.dumps({
    'source': 'Actual RiDDiX commissioning.qrPairingCode, unchanged',
    'camera': 'Android Emulator imagefile back camera',
    'resolution': [width, height], 'qr_image_uploaded': False,
    'scan_result': 'Must be observed in the real Smart Life UI'}, indent=2))
print('Prepared private real-node QR image for emulator camera.')
