"""Locate the visually reviewed run27 power glyph; never infer power state.

Caller must separately establish the paired Smart Life device panel, then tap only
against a fresh capture of that same foreground UI. A matching image alone cannot
establish package/device identity. No images or screen text are retained here.
"""
from io import BytesIO
import hashlib
from PIL import Image, ImageChops, ImageDraw, UnidentifiedImageError


def _count(mask):
    return mask.histogram()[255]


def _components(mask):
    width, height = mask.size
    pixels = mask.tobytes()
    remaining = {(i % width, i // width) for i, value in enumerate(pixels) if value}
    result = []
    while remaining:
        todo = [remaining.pop()]
        component = []
        while todo:
            x, y = todo.pop()
            component.append((x, y))
            for neighbor in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    todo.append(neighbor)
        if len(component) >= 12:
            result.append(component)
    return sorted(result, key=len, reverse=True)


def _box(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def locate_power(png_bytes):
    """Return measured bounds and safe geometry metadata, or None; no state claim."""
    if not isinstance(png_bytes, bytes) or len(png_bytes) > 16 * 1024 * 1024:
        return None
    try:
        with Image.open(BytesIO(png_bytes)) as source:
            if source.format != 'PNG' or source.size != (1080, 2400):
                return None
            if getattr(source, 'n_frames', 1) != 1:
                return None
            image = source.convert('RGB')
    except (OSError, ValueError, UnidentifiedImageError):
        return None
    # Search a lower central region; actual bounds come from the blue pixels.
    origin = (216, 1800)
    region = image.crop((origin[0], origin[1], 864, 2304))
    red, green, blue = region.split()
    blue_mask = ImageChops.multiply(red.point(lambda v: 255 if v < 110 else 0),
                                   green.point(lambda v: 255 if 85 <= v <= 205 else 0))
    blue_mask = ImageChops.multiply(blue_mask, blue.point(lambda v: 255 if v >= 220 else 0))
    blue_mask = ImageChops.multiply(blue_mask,
                                  ImageChops.subtract(blue, green).point(lambda v: 255 if v > 35 else 0))
    bounds = blue_mask.getbbox()
    if bounds is None:
        return None
    left, top, right, bottom = bounds
    width, height = right - left, bottom - top
    if not (160 <= width <= 215 and 160 <= height <= 215 and abs(width - height) <= 4):
        return None
    diameter = (width + height) / 2
    cx, cy = width / 2, height / 2
    mask = blue_mask.crop(bounds)
    disk = Image.new('L', mask.size, 0)
    ImageDraw.Draw(disk).ellipse((0, 0, width - 1, height - 1), fill=255)
    intersection = _count(ImageChops.multiply(mask, disk))
    union = _count(ImageChops.lighter(mask, disk))
    circle_iou = intersection / max(1, union)
    if circle_iou < 0.90 or _count(mask) - intersection > 0.015 * diameter ** 2:
        return None
    crop = region.crop(bounds)
    channels = crop.split()
    minimum = ImageChops.darker(ImageChops.darker(channels[0], channels[1]), channels[2])
    maximum = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    white = ImageChops.multiply(minimum.point(lambda v: 255 if v >= 225 else 0),
                               ImageChops.subtract(maximum, minimum).point(lambda v: 255 if v < 25 else 0))
    components = _components(white)
    if len(components) != 2:
        return None
    ring, stem = components
    rl, rt, rr, rb = _box(ring)
    sl, st, sr, sb = _box(stem)
    if not (0.28 <= (rr - rl) / diameter <= 0.36
            and 0.24 <= (rb - rt) / diameter <= 0.33
            and 0.012 <= (sr - sl) / diameter <= 0.045
            and 0.14 <= (sb - st) / diameter <= 0.21
            and abs((rl + rr) / 2 - cx) <= 0.02 * diameter
            and abs((sl + sr) / 2 - cx) <= 0.015 * diameter
            and abs(sb - cy) <= 0.03 * diameter
            and 0.13 <= (rb - cy) / diameter <= 0.18
            and 0.012 <= len(ring) / diameter ** 2 <= 0.027
            and 0.002 <= len(stem) / diameter ** 2 <= 0.006):
        return None
    annular = sum((0.105 * diameter) ** 2 <= (x - cx) ** 2 + (y - cy) ** 2
                  <= (0.17 * diameter) ** 2 for x, y in ring) / len(ring)
    top_gap = sum(abs(x - cx) < 0.06 * diameter and y < cy - 0.09 * diameter for x, y in ring)
    sectors = [sum(x < cx - 0.10 * diameter for x, y in ring),
               sum(x > cx + 0.10 * diameter for x, y in ring),
               sum(y > cy + 0.10 * diameter for x, y in ring)]
    if annular < 0.90 or top_gap > 2 or min(sectors) < 0.07 * len(ring):
        return None
    measured = [left + origin[0], top + origin[1], right + origin[0], bottom + origin[1]]
    return {'bounds': measured, 'resolution': [1080, 2400],
            'target': 'visually reviewed Power button',
            'method': 'blue_disk_and_separate_open_ring_vertical_stem_v1',
            'circle_iou': round(circle_iou, 5), 'glyph_annular_fraction': round(annular, 5),
            'blue_pixels': _count(mask), 'ring_pixels': len(ring), 'stem_pixels': len(stem),
            'image_sha256': hashlib.sha256(png_bytes).hexdigest()}
