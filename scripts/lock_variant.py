"""Explicit software-fixture capability experiments; catalogue stays unchanged."""
import os


def validate_variant(profiles, topology):
    value=os.environ.get('SMARTLIFE_LOCK_VARIANT','openable')
    if value not in ('openable','binary_no_open'):
        raise ValueError('UnknownLockFixtureVariant')
    if value=='binary_no_open' and (topology!='standalone'
            or [p['id'] for p in profiles]!=['lock']):
        raise ValueError('BinaryLockVariantRequiresSingleStandaloneLock')
    return value
