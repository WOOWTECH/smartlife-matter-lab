"""Match only exact content from visually reviewed Run30 on/off panels.

The caller must establish the live foreground, paired node, and device identity.
Unknown pixels are never guessed as a state. Crop excludes system clock/nav and header; device identity is checked separately.
"""
from io import BytesIO
import hashlib
from PIL import Image

REVIEW_SOURCE = 'evidence/2026-12-05-smartlife-app/reviewed-acceptance-30.json'
REVIEWED = {
    'e370043c752ec598d1cd40af202d43d4209ece51113cd29e7d4ff8d2b2c01f3b': 'off',
    '1ab0c697848613b4b81996405993845802678893b8ce96952d7739ba0a7d73b0': 'on',
}
CROP = (0, 450, 1080, 2320)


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
