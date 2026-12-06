"""Opt-in hub mapping "downgrade" experiments (E4); default 'none' changes nothing.

A downgrade exposes an HA entity as a different Matter device type through the
hub's per-entity mapping (matterDeviceType). It is a workaround, never proof that
the original profile is supported: every result is labelled as a variant.

Hub facts (RiDDiX home-assistant-matter-hub 2.1.0, dist/backend/cli.js):
- PUT /api/entity-mappings/:bridgeId/:entityId stores the mapping only
  (entityMappingApi; the router is mounted under "/api").
- Bridge and server-mode endpoint managers recreate an endpoint when the stored
  mapping fingerprint changes during refreshDevices; POST
  /api/matter/bridges/:id/actions/refresh runs that refresh immediately.
- createLegacyEndpointType picks matterDeviceTypeFactories[matterDeviceType]
  (snake_case keys) for both bridge and standalone (asStandaloneEndpointType).
- GET /api/matter/bridges/:id/devices returns endpointToJson: type.id is the
  hex Matter device type and state.descriptor.deviceTypeList the advertised list.
Matter device type ids (matter.js definitions in the same bundle):
OnOffPlugInUnit 266, ColorTemperatureLight 268, DimmableLight 257,
ContactSensor 21, ExtendedColorLight 269.
"""
import json
import os
import urllib.parse
import urllib.request

ENV = 'SMARTLIFE_MAPPING_EXPERIMENT'
HUB = 'http://127.0.0.1:18482'

DEVICE_TYPE_IDS = {'on_off_plugin_unit': 266, 'color_temperature_light': 268,
                   'dimmable_light': 257, 'contact_sensor': 21}
# Root node, power source, aggregator, bridged node: infrastructure, not the entity type.
INFRASTRUCTURE_DEVICE_TYPES = {22, 17, 14, 19}

_SENSOR_NOTE = 'diagnostic_only_semantics_lost_do_not_claim_smoke_or_co_alarm_support'


def _row(domain, override, flow_kind, locator_kind, note=None):
    row = {'domain': domain, 'override': override, 'flow_kind': flow_kind,
           'locator_kind': locator_kind, 'diagnostic_only': note is not None}
    if note:
        row['note'] = note
    return row


_PLUG = {'matterDeviceType': 'on_off_plugin_unit'}
_CT = {'matterDeviceType': 'color_temperature_light'}
_DIM = {'matterDeviceType': 'dimmable_light'}
_CONTACT = {'matterDeviceType': 'contact_sensor'}

# One table drives validation, apply/readback, the effective flow and the docs.
# cover (coverExposeAsDimmableLight) is deliberately absent: see the E4 report.
EXPERIMENTS = {
    'none': {},
    'workarounds_v1': {
        'valve': _row('valve', _PLUG, 'valve_as_plug', 'switch'),
        'light_rgb': _row('light', _CT, 'light_dimmable', 'light_dimmable'),
        'light_rgbw': _row('light', _CT, 'light_dimmable', 'light_dimmable'),
        'light_rgbww': _row('light', _CT, 'light_dimmable', 'light_dimmable'),
        'smoke': _row('binary_sensor', _CONTACT, 'binary_sensor', 'binary_sensor', _SENSOR_NOTE),
        'carbon_monoxide': _row('binary_sensor', _CONTACT, 'binary_sensor', 'binary_sensor', _SENSOR_NOTE),
    },
    'rgb_as_dimmable': {
        'light_rgb': _row('light', _DIM, 'light_dimmable', 'light_dimmable'),
        'light_rgbw': _row('light', _DIM, 'light_dimmable', 'light_dimmable'),
        'light_rgbww': _row('light', _DIM, 'light_dimmable', 'light_dimmable'),
    },
}
# valve_as_plug: App power on/off uses the switch locator; HA expects open/closed.
VALVE_AS_PLUG = {'on_state': 'open', 'off_state': 'closed',
                 'on_service': 'valve.open_valve', 'off_service': 'valve.close_valve'}


def current(environ=None):
    value = (os.environ if environ is None else environ).get(ENV, 'none') or 'none'
    if value not in EXPERIMENTS:
        raise ValueError('UnknownMappingExperiment')
    return value


def validate(profiles, topology, environ=None):
    """Fail before any lab resource starts; returns the selected experiment name."""
    env = os.environ if environ is None else environ
    value = current(env)
    if topology not in ('standalone', 'bridge'):
        raise ValueError('UnknownTopology')
    if value == 'none':
        return value
    table = EXPERIMENTS[value]
    if not profiles or any(p.get('id') not in table for p in profiles):
        raise ValueError('MappingExperimentNotApplicable')
    for p in profiles:
        if table[p['id']]['domain'] != p.get('entity_id', '').split('.')[0]:
            raise ValueError('MappingExperimentNotApplicable')
    # Never stack with other fixture/flow experiments: results must stay attributable.
    if (env.get('SMARTLIFE_LIGHT_VARIANT') or 'baseline') != 'baseline':
        raise ValueError('MappingExperimentConflictsWithOtherExperiment')
    if (env.get('SMARTLIFE_EXTENDED_SUITE') or '').lower() == 'true':
        raise ValueError('MappingExperimentConflictsWithOtherExperiment')
    if (env.get('SMARTLIFE_BRIDGE_CHILD_DISCOVERY') or '').lower() == 'true':
        raise ValueError('MappingExperimentConflictsWithOtherExperiment')
    return value


def entry(profile, environ=None):
    """Table row for this profile under the selected experiment, or None for 'none'."""
    value = current(environ)
    if value == 'none' or not profile:
        return None
    row = EXPERIMENTS[value].get(profile['id'])
    if row is None:
        raise ValueError('MappingExperimentNotApplicable')
    return row


def flow_kind(profile, environ=None):
    row = entry(profile, environ)
    return profile['kind'] if row is None else row['flow_kind']


def locator_kind(profile, environ=None):
    row = entry(profile, environ)
    return profile['kind'] if row is None else row['locator_kind']


def expected_device_type(row):
    return DEVICE_TYPE_IDS[row['override']['matterDeviceType']]


def describe(name, profile):
    """Case/batch label; never presents a downgrade as the original profile."""
    row = EXPERIMENTS[name][profile['id']]
    return {'name': name, 'original_profile': profile['id'], 'original_kind': profile['kind'],
            'override': dict(row['override']), 'effective_flow_kind': row['flow_kind'],
            'expected_matter_device_type': expected_device_type(row),
            'diagnostic_only': row['diagnostic_only'], **({'note': row['note']} if 'note' in row else {}),
            'variant_not_original_profile': True}


def http(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=10) as response:
        raw = response.read()
    return json.loads(raw) if raw else None


def mapping_path(bridge_id, entity_id):
    return '/api/entity-mappings/%s/%s' % (urllib.parse.quote(bridge_id, safe=''),
                                           urllib.parse.quote(entity_id, safe=''))


def apply(bridge_id, entity_id, row, call=http, base=HUB):
    """Store the override, then force a refresh so the endpoint is recreated now."""
    stored = call('PUT', base + mapping_path(bridge_id, entity_id), dict(row['override']))
    if not isinstance(stored, dict) or any(stored.get(k) != v for k, v in row['override'].items()):
        raise RuntimeError('MappingExperimentNotApplied')
    call('POST', base + '/api/matter/bridges/%s/actions/refresh' % urllib.parse.quote(bridge_id, safe=''), {})
    return stored


def device_types(tree):
    """All non-infrastructure device types advertised in an endpointToJson tree."""
    found = set()

    def walk(node):
        if not isinstance(node, dict):
            return
        type_id = (node.get('type') or {}).get('id')
        if isinstance(type_id, str):
            try:
                found.add(int(type_id, 16))
            except ValueError:
                pass
        descriptor = (node.get('state') or {}).get('descriptor') or {}
        for item in descriptor.get('deviceTypeList') or []:
            if isinstance(item, dict) and type(item.get('deviceType')) is int:
                found.add(item['deviceType'])
        for part in node.get('parts') or []:
            walk(part)
    walk(tree)
    return sorted(found - INFRASTRUCTURE_DEVICE_TYPES)


def readback(bridge_id, row, call=http, base=HUB):
    tree = call('GET', base + '/api/matter/bridges/%s/devices' % urllib.parse.quote(bridge_id, safe=''))
    observed = device_types(tree)
    expected = expected_device_type(row)
    return {'expected_matter_device_type': expected, 'observed_matter_device_types': observed,
            'source': 'hub_api_bridge_devices_endpointToJson',
            'applied': observed == [expected]}
