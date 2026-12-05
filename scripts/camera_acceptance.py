"""Assert only camera transport; a public fixture is not a Matter device."""
from pathlib import Path
import json
import sys

path = Path('artifacts/qr-preview-check.json')
preview = json.loads(path.read_text()) if path.exists() else {}
passed = preview.get('public_camera_control') is True and preview.get('matches_expected_payload') is True
report = {'camera_control': 'PASS' if passed else 'FAIL',
          'smartlife_pairing': 'NOT_RUN', 'full_path': 'NOT_ACCEPTED',
          'scope': 'Public non-Matter QR visible in actual Smart Life camera preview'}
Path('artifacts/camera-acceptance.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report))
sys.exit(0 if passed else 1)
