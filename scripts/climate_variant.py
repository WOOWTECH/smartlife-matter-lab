"""Explicit climate software-fixture capability experiments; catalogue stays unchanged.

Standard library only so the scope/override logic is testable without HA.
Values follow HA 2026.9.1 (climate/const.py, demo/climate.py):
ClimateEntityFeature TARGET_TEMPERATURE=1, TARGET_TEMPERATURE_RANGE=2,
TARGET_HUMIDITY=4, FAN_MODE=8, TURN_OFF=128, TURN_ON=256. DemoClimate always
adds TURN_ON|TURN_OFF, adds RANGE when heat_cool/auto is in hvac_modes and
adds FAN_MODE when fan_mode is not None (fan_modes is a fixed list that
contains 'auto_low').
"""
import os

ENV = 'SMARTLIFE_CLIMATE_VARIANT'
VARIANTS = ('baseline', 'minimal', 'no_onoff', 'no_humidity', 'no_auto',
            'rac_fan', 'initial_heat')
FEATURE_BITS = {'TARGET_TEMPERATURE': 1, 'TARGET_TEMPERATURE_RANGE': 2,
                'TARGET_HUMIDITY': 4, 'FAN_MODE': 8, 'TURN_OFF': 128, 'TURN_ON': 256}
# Original fixture (entity_lab_ha.py climate branch), mode values as strings.
BASELINE_KWARGS = {'target_temperature': 22, 'unit_of_measurement': '°C', 'preset': None,
                   'current_temperature': 21.5, 'fan_mode': None, 'target_humidity': None,
                   'current_humidity': 40, 'swing_mode': None, 'swing_horizontal_mode': None,
                   'hvac_mode': 'off', 'hvac_action': 'off', 'target_temp_high': 25,
                   'target_temp_low': 19, 'hvac_modes': ['off', 'heat', 'cool', 'heat_cool']}
BASELINE_FEATURES = 1 | 2 | 128 | 256

_OVERRIDES = {
    'baseline': {},
    'minimal': {'hvac_modes': ['off', 'heat'], 'current_humidity': None,
                'target_temp_high': None, 'target_temp_low': None,
                'remove_features': ['TURN_ON', 'TURN_OFF', 'TARGET_TEMPERATURE_RANGE']},
    'no_onoff': {'remove_features': ['TURN_ON', 'TURN_OFF']},
    'no_humidity': {'current_humidity': None},
    'no_auto': {'hvac_modes': ['off', 'heat', 'cool'], 'target_temp_high': None,
                'target_temp_low': None, 'remove_features': ['TARGET_TEMPERATURE_RANGE']},
    'rac_fan': {'fan_mode': 'auto_low'},
    'initial_heat': {'hvac_mode': 'heat', 'hvac_action': 'heating'},
}


def current_variant():
    value = os.environ.get(ENV, 'baseline') or 'baseline'
    if value not in VARIANTS:
        raise ValueError('UnknownClimateFixtureVariant')
    return value


def validate_variant(profiles, topology):
    value = current_variant()
    if topology not in ('standalone', 'bridge'):
        raise ValueError('UnknownTopology')
    if value != 'baseline' and [p.get('id') for p in profiles] != ['climate']:
        raise ValueError('ClimateVariantRequiresSingleClimate')
    return value


def fixture_overrides(variant):
    if variant not in VARIANTS:
        raise ValueError('UnknownClimateFixtureVariant')
    data = _OVERRIDES[variant]
    return {k: (list(v) if isinstance(v, list) else v) for k, v in data.items()}


def fixture_kwargs(variant):
    """Full DemoClimate kwargs (strings for modes) and feature bits to clear."""
    overrides = fixture_overrides(variant)
    remove = overrides.pop('remove_features', [])
    kwargs = {k: (list(v) if isinstance(v, list) else v) for k, v in BASELINE_KWARGS.items()}
    kwargs.update(overrides)
    mask = 0
    for name in remove:
        mask |= FEATURE_BITS[name]
    return kwargs, mask


def expected_readback(variant):
    """Expected HA /api/states values; empty for baseline (no extra check)."""
    if variant == 'baseline':
        fixture_overrides(variant)
        return {}
    kwargs, mask = fixture_kwargs(variant)
    features = 1
    if 'heat_cool' in kwargs['hvac_modes'] or 'auto' in kwargs['hvac_modes']:
        features |= 2
    if kwargs['fan_mode'] is not None:
        features |= 8
    features |= 128 | 256
    features &= ~mask
    return {'state': kwargs['hvac_mode'], 'hvac_modes': kwargs['hvac_modes'],
            'current_humidity': kwargs['current_humidity'],
            'fan_mode': kwargs['fan_mode'], 'supported_features': features}


def readback_mismatches(variant, state):
    expected = expected_readback(variant)
    attrs = (state or {}).get('attributes', {})
    observed = {'state': (state or {}).get('state'), 'hvac_modes': attrs.get('hvac_modes'),
                'current_humidity': attrs.get('current_humidity'),
                'fan_mode': attrs.get('fan_mode'),
                'supported_features': attrs.get('supported_features')}
    return {k: {'expected': v, 'observed': observed[k]}
            for k, v in expected.items() if observed[k] != v}
