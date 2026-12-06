"""Explicit colour-light software-fixture experiments (M1); catalogue stays unchanged.

Standard library only so scope/override logic is testable without HA.

Hub mapping (RiDDiX home-assistant-matter-hub 2.1.0, dist/backend/cli.js,
"legacy/light/index.ts" lightShape/LightDevice and "extended-color-light.ts"):
- colour modes = hs, rgb, xy, rgbw, rgbww; any of them -> supportsColorControl.
- rank 2 (any colour mode OR color_temp) -> ExtendedColorLightType (DT 0x010D=269);
  LightDevice never selects ColorTemperatureLightType (DT 268); it is reachable only via
  an entity mapping override matterDeviceType=color_temperature_light (not used here).
- ExtendedColorLightType always adds ColorControl features Xy + ColorTemperature
  and adds HueSaturation only when supportsColorControl.
So in this hub version the only ColorControl difference between the passing
light_ct profile and the failing RGB profiles is the HueSaturation feature
(FeatureMap bit0). hs / xy / rgbw / rgbww all yield the same feature set.
"""
import os

ENV = 'SMARTLIFE_LIGHT_VARIANT'
VARIANTS = ('baseline', 'ct_only', 'hs_only', 'xy_only', 'hs_ct')
COLOR_KINDS = ('light_rgb', 'light_rgbw', 'light_rgbww')
# Matter ColorControl FeatureMap bits: HS=0, EHUE=1, CL=2, XY=3, CT=4.
FEATURE_BITS = {'HueSaturation': 1, 'Xy': 8, 'ColorTemperature': 16}
EXTENDED_COLOR_LIGHT_DT = 269

# Baseline modes from entity_lab_ha.py (light_rgb uses HS in the current fixture).
BASELINE_MODES = {'light_rgb': ['hs'], 'light_rgbw': ['rgbw'], 'light_rgbww': ['rgbww']}

_VARIANT_MODES = {
    # Control group: should behave like the passing light_ct profile.
    'ct_only': ['color_temp'],
    'hs_only': ['hs'],
    # DemoLight has no xy_color argument (not verified offline); colour value stays None.
    'xy_only': ['xy'],
    'hs_ct': ['color_temp', 'hs'],
}
_COLOR = {'hs', 'rgb', 'xy', 'rgbw', 'rgbww'}


def current_variant():
    value = os.environ.get(ENV, 'baseline') or 'baseline'
    if value not in VARIANTS:
        raise ValueError('UnknownLightFixtureVariant')
    return value


def validate_variant(profiles, topology):
    value = current_variant()
    if topology not in ('standalone', 'bridge'):
        raise ValueError('UnknownTopology')
    if value != 'baseline' and (len(profiles) != 1 or profiles[0].get('kind') not in COLOR_KINDS):
        raise ValueError('LightVariantRequiresSingleColorLight')
    return value


def fixture_modes(variant, kind):
    """Sorted HA supported_color_modes strings for this kind under variant."""
    if variant not in VARIANTS:
        raise ValueError('UnknownLightFixtureVariant')
    if kind not in COLOR_KINDS:
        raise ValueError('LightVariantRequiresSingleColorLight')
    modes = BASELINE_MODES[kind] if variant == 'baseline' else _VARIANT_MODES[variant]
    return sorted(modes)


def fixture_kwargs(variant, kind):
    """(modes, primary color_mode, extra DemoLight kwargs) for a non-baseline variant."""
    modes = fixture_modes(variant, kind)
    extra = {'ct': 4000}
    if 'hs' in modes:
        extra['hs_color'] = (0, 100)
    primary = 'hs' if 'hs' in modes else modes[0]
    return modes, primary, extra


def expected_matter(variant, kind):
    """Expected hub endpoint shape (inferred from hub 2.1.0 source; needs CI readback)."""
    modes = fixture_modes(variant, kind)
    features = FEATURE_BITS['Xy'] | FEATURE_BITS['ColorTemperature']
    if any(m in _COLOR for m in modes):
        features |= FEATURE_BITS['HueSaturation']
    return {'device_type': EXTENDED_COLOR_LIGHT_DT, 'color_control_feature_map': features}


def expected_readback(variant, kind):
    if variant == 'baseline':
        fixture_modes(variant, kind)
        return {}
    return {'supported_color_modes': fixture_modes(variant, kind)}


def readback_mismatches(variant, kind, state):
    expected = expected_readback(variant, kind)
    attrs = (state or {}).get('attributes', {})
    raw = attrs.get('supported_color_modes')
    observed = {'supported_color_modes': sorted(raw) if isinstance(raw, list) else raw}
    return {k: {'expected': v, 'observed': observed[k]}
            for k, v in expected.items() if observed[k] != v}
