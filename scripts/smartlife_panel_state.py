"""Match only exact content from visually reviewed Run30 on/off panels.

The caller must establish the live foreground, paired node, and device identity.
Unknown pixels are never guessed as a state. Crop excludes system clock/nav only.
"""
from io import BytesIO
import hashlib
from PIL import Image

REVIEW_SOURCE = 'evidence/2026-12-05-smartlife-app/reviewed-acceptance-30.json'
REVIEWED = {
    '5824db3f8e8a0096dd727c13bc4825cb03fb272d1c8a172eeb03db204d91f406': 'off',
    '79800008e89e510cdc48c73afaa51d6b63adc730ba6d48eef1854c14961eb9bf': 'on',
}
CROP = (0, 160, 1080, 2320)


def reviewed_state(raw):
    if not isinstance(raw, bytes) or len(raw) > 16 * 1024 * 1024:
        return {'state': None, 'reason': 'invalid_image'}
    try:
        with Image.open(BytesIO(raw)) as source:
            if source.format != 'PNG' or source.size != (1080, 2400) or getattr(source, 'n_frames', 1) != 1:
                return {'state': None, 'reason': 'unreviewed_image_format'}
            digest = hashlib.sha256(source.convert('RGB').crop(CROP).tobytes()).hexdigest()
    except (OSError, ValueError):
        return {'state': None, 'reason': 'invalid_image'}
    return {'state': REVIEWED.get(digest), 'content_sha256': digest,
            'method': 'exact_reviewed_run30_rgb_content', 'crop': list(CROP),
            'review_source': REVIEW_SOURCE}
