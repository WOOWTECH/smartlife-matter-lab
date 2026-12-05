"""Public camera control is deliberately not a Matter setup payload."""
from pathlib import Path
import json
import os

PUBLIC_CAMERA_TEXT = 'WOOW CAMERA PROBE 20261205'


def public_control():
    return os.environ.get('SMARTLIFE_CAMERA_CONTROL') == 'true'


def expected_payload():
    if public_control():
        if os.environ.get('SMARTLIFE_MATTER_PAIRING') == 'true':
            raise ValueError('Public camera control cannot commission a Matter node')
        return PUBLIC_CAMERA_TEXT
    return json.loads(Path('runtime/matter/pairing.json').read_text())['qr_code']
