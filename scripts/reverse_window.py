"""HA->App reverse observation offsets (seconds after HA reaches the target state).

Dependency-free so it can be validated offline. The default reproduces the
historical 10/30-second sampling exactly; longer windows only when requested.
"""
import os

DEFAULT = '10,30'
ALLOWED = (10, 30, 60, 90)
# android_probe.py has a 600-second outer timeout per case; keep headroom.
MAX_OFFSET = 90


def parse_offsets(value=None):
    text = (DEFAULT if value is None or str(value).strip() == '' else str(value)).replace(' ', '')
    try:
        offsets = tuple(int(part) for part in text.split(','))
    except ValueError:
        raise ValueError('ReverseWindowNotIntegerList')
    if not offsets or any(o not in ALLOWED for o in offsets):
        raise ValueError('ReverseWindowOffsetNotAllowed')
    if list(offsets) != sorted(set(offsets)):
        raise ValueError('ReverseWindowNotStrictlyIncreasing')
    return offsets


def selected_offsets(environ=None):
    environ = os.environ if environ is None else environ
    return parse_offsets(environ.get('SMARTLIFE_REVERSE_OFFSETS'))
