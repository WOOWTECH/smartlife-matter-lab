"""E4 hub mapping downgrade experiment: table, scope, apply/readback, effective flows.

Default 'none' must be byte-for-byte equivalent to the pre-E4 code (compared against
the parent commit's scripts when git is available). Mocks are not vendor proof.
"""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import yaml
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))
import mapping_experiment as mx
import smartlife_type_control as type_control
import run_entity_app_batch as batch
from entity_profiles import catalogue

APP = type_control.APP
# Pre-E4 parent (exp/full-matrix tip when E4 branched); override after a rebase.
BASE_REF = os.environ.get('MAPPING_EXPERIMENT_BASE_REF', 'a287dd84784af429e71533a1169ea49d061b981b')
ENV_KEYS = (mx.ENV, 'SMARTLIFE_ENTITY_PROFILE', 'SMARTLIFE_LIGHT_VARIANT', 'SMARTLIFE_EXTENDED_SUITE',
            'SMARTLIFE_BRIDGE_CHILD_DISCOVERY', 'SMARTLIFE_ENTITY_TOPOLOGY', 'GITHUB_ACTIONS',
            'GITHUB_RUN_ID', 'GITHUB_STEP_SUMMARY', 'SMARTLIFE_HA_SERVICE_AUDIT', 'SMARTLIFE_SUBSCRIBE_TRACE')
SAVED_ENV = {k: os.environ.get(k) for k in ENV_KEYS}


def restore_env():
    for key, value in SAVED_ENV.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def rejected(fn, name):
    try:
        fn()
    except ValueError as error:
        assert str(error) == name, (str(error), name)
    else:
        raise AssertionError('NotRejected:' + name)


PROFILES = {p['id']: p for p in catalogue()}

# ---- 1. Table and validation ------------------------------------------------
assert tuple(mx.EXPERIMENTS) == ('none', 'workarounds_v1', 'rgb_as_dimmable')
assert mx.EXPERIMENTS['none'] == {}
expected_table = {
    'workarounds_v1': {
        'valve': ('on_off_plugin_unit', 'valve_as_plug', 'switch', False),
        'light_rgb': ('color_temperature_light', 'light_dimmable', 'light_dimmable', False),
        'light_rgbw': ('color_temperature_light', 'light_dimmable', 'light_dimmable', False),
        'light_rgbww': ('color_temperature_light', 'light_dimmable', 'light_dimmable', False),
        'smoke': ('contact_sensor', 'binary_sensor', 'binary_sensor', True),
        'carbon_monoxide': ('contact_sensor', 'binary_sensor', 'binary_sensor', True)},
    'rgb_as_dimmable': {k: ('dimmable_light', 'light_dimmable', 'light_dimmable', False)
                        for k in ('light_rgb', 'light_rgbw', 'light_rgbww')}}
for name, rows in expected_table.items():
    assert set(mx.EXPERIMENTS[name]) == set(rows), name
    for pid, (dt, flow, locator, diag) in rows.items():
        row = mx.EXPERIMENTS[name][pid]
        assert row['override'] == {'matterDeviceType': dt} and row['flow_kind'] == flow
        assert row['locator_kind'] == locator and row['diagnostic_only'] is diag
        assert row['domain'] == PROFILES[pid]['entity_id'].split('.')[0]
        env = {mx.ENV: name}
        assert mx.flow_kind(PROFILES[pid], env) == flow and mx.locator_kind(PROFILES[pid], env) == locator
        label = mx.describe(name, PROFILES[pid])
        assert label['variant_not_original_profile'] is True and label['original_profile'] == pid
        assert label['effective_flow_kind'] == flow and label['override'] == row['override']
        if diag:
            assert 'do_not_claim_smoke_or_co_alarm_support' in label['note']
# cover is intentionally not in any experiment (see report): workarounds_v1 rejects it.
assert all('cover' not in rows for rows in mx.EXPERIMENTS.values())
assert mx.DEVICE_TYPE_IDS == {'on_off_plugin_unit': 266, 'color_temperature_light': 268,
                              'dimmable_light': 257, 'contact_sensor': 21}

assert mx.current({}) == 'none' and mx.current({mx.ENV: ''}) == 'none'
for bad in ('None', 'workarounds', 'cover_as_dimmable', ' none'):
    rejected(lambda: mx.current({mx.ENV: bad}), 'UnknownMappingExperiment')
    rejected(lambda: mx.validate([PROFILES['valve']], 'standalone', {mx.ENV: bad}), 'UnknownMappingExperiment')
all_profiles = list(PROFILES.values())
for topo in ('standalone', 'bridge'):
    assert mx.validate(all_profiles, topo, {}) == 'none'
    assert mx.validate(all_profiles, topo, {mx.ENV: 'none', 'SMARTLIFE_LIGHT_VARIANT': 'ct_only'}) == 'none'
    assert mx.validate([PROFILES[k] for k in expected_table['workarounds_v1']], topo,
                       {mx.ENV: 'workarounds_v1'}) == 'workarounds_v1'
    assert mx.validate([PROFILES['light_rgb']], topo, {mx.ENV: 'rgb_as_dimmable'}) == 'rgb_as_dimmable'
for name, group in (('workarounds_v1', ['cover']), ('workarounds_v1', ['valve', 'switch']),
                    ('workarounds_v1', []), ('rgb_as_dimmable', ['valve']),
                    ('rgb_as_dimmable', ['light_ct']), ('rgb_as_dimmable', ['smoke'])):
    rejected(lambda: mx.validate([PROFILES[k] for k in group], 'standalone', {mx.ENV: name}),
             'MappingExperimentNotApplicable')
rejected(lambda: mx.validate([{**PROFILES['valve'], 'entity_id': 'switch.x'}], 'standalone',
                             {mx.ENV: 'workarounds_v1'}), 'MappingExperimentNotApplicable')
for extra in ({'SMARTLIFE_LIGHT_VARIANT': 'ct_only'}, {'SMARTLIFE_EXTENDED_SUITE': 'true'},
              {'SMARTLIFE_BRIDGE_CHILD_DISCOVERY': 'true'}):
    rejected(lambda: mx.validate([PROFILES['light_rgb']], 'bridge', {mx.ENV: 'rgb_as_dimmable', **extra}),
             'MappingExperimentConflictsWithOtherExperiment')
rejected(lambda: mx.validate([PROFILES['valve']], 'mesh', {mx.ENV: 'workarounds_v1'}), 'UnknownTopology')
# 'none' never produces a row or a changed kind.
for p in all_profiles:
    assert mx.entry(p, {}) is None and mx.flow_kind(p, {}) == p['kind'] and mx.locator_kind(p, {}) == p['kind']

# Batch main() validates before any lab resource: unknown/incompatible fails with no run_case.
def main_fails_early(env, expected):
    calls = []
    saved = batch.run_case
    try:
        os.environ.update({'GITHUB_ACTIONS': 'true', 'GITHUB_RUN_ID': '1', **env})
        batch.run_case = lambda *a, **k: calls.append(a)
        with TemporaryDirectory(prefix='e4-main-') as tmp:
            original = Path.cwd(); os.chdir(tmp)
            try:
                saved_argv = sys.argv; sys.argv = ['run_entity_app_batch.py']
                rejected(batch.main, expected)
            finally:
                sys.argv = saved_argv; os.chdir(original)
            assert not (Path(tmp) / 'artifacts').exists() and calls == []
    finally:
        batch.run_case = saved; restore_env()
main_fails_early({mx.ENV: 'bogus', 'SMARTLIFE_ENTITY_PROFILES': 'valve'}, 'UnknownMappingExperiment')
main_fails_early({mx.ENV: 'workarounds_v1', 'SMARTLIFE_ENTITY_PROFILES': 'valve,cover'}, 'MappingExperimentNotApplicable')
main_fails_early({mx.ENV: 'rgb_as_dimmable', 'SMARTLIFE_ENTITY_PROFILES': 'valve'}, 'MappingExperimentNotApplicable')

# ---- 2. Domain allow-lists from the local hub bundle (optional) -------------
cli = Path(os.environ['HUB_BUNDLE']) if os.environ.get('HUB_BUNDLE') else None
if cli and cli.exists():
    src = cli.read_text(errors='replace')
    start = src.index('var matterDeviceTypeFactories = {')
    factories = src[start:src.index('\n};', start)]
    for dt in mx.DEVICE_TYPE_IDS:
        assert re.search(r'\n  %s: ' % dt, factories), dt  # snake_case keys are the real API strings
    for name, dt_id in (('OnOffPlugInUnit', 266), ('ColorTemperatureLight', 268),
                        ('DimmableLight', 257), ('ContactSensor', 21)):
        assert re.search(r'name: "%s",\n  deviceType: %d,' % (name, dt_id), src), name
    assert 'color_temperature_light: (ha) => ColorTemperatureLightType.set(' in factories
    assert 'var ColorTemperatureLightType = ColorTemperatureLightDevice.with(' in src
    assert 'if (domain === "valve") {\n    return { action: on ? "valve.open_valve" : "valve.close_valve" };' in src
    assert 'router.put("/:bridgeId/:entityId"' in src and '"/entity-mappings",' in src
    assert 'router.post("/bridges/:bridgeId/actions/refresh"' in src
    assert 'Mapping changed for ${endpoint.entityId}, recreating endpoint' in src
    frontend = sorted((cli.parents[1] / 'frontend/assets').glob('index-*.js'))
    assert len(frontend) == 1, 'FrontendBundleAmbiguous'
    web = frontend[0].read_text(errors='replace')
    match = re.search(r'=\{(alarm_control_panel:\[[^=]*?water_heater:\[[^\]]*\])\}', web)
    assert match, 'DomainToDefaultMatterTypesNotFound'
    allowed = {k: re.findall(r'`([a-z0-9_]+)`', v) for k, v in
               re.findall(r'([a-z_]+):\[([^\]]*)\]', match.group(1))}
    for name, rows in mx.EXPERIMENTS.items():
        for pid, row in rows.items():
            assert row['override']['matterDeviceType'] in allowed[row['domain']], (name, pid, allowed[row['domain']])
    print('hub bundle facts verified (factories, device type ids, domain allow-lists, mapping API)')
else:
    print('SKIP hub bundle check: HUB_BUNDLE not set (set it to dist/backend/cli.js to verify allow-lists)')

# ---- 3. Apply and readback against a fake hub --------------------------------
row = mx.EXPERIMENTS['workarounds_v1']['valve']
calls = []
def fake_hub(device_type, stored_override=None, standalone=True):
    def call(method, url, body=None):
        calls.append((method, url, body))
        if method == 'PUT':
            return {'entityId': 'valve.lab_valve', **(stored_override if stored_override is not None else body)}
        if method == 'POST':
            return {'id': 'b 1', 'status': 'running'}
        part = {'type': {'name': 'X', 'id': '0x%04x' % device_type}, 'endpoint': 1,
                'state': {'descriptor': {'deviceTypeList': [{'deviceType': device_type, 'revision': 1}]}}, 'parts': []}
        if not standalone:
            part['state']['descriptor']['deviceTypeList'].append({'deviceType': 19, 'revision': 1})
            part = {'type': {'name': 'Aggregator', 'id': '0x000e'}, 'endpoint': 1, 'state': {}, 'parts': [part]}
        return {'type': {'name': 'RootNode', 'id': '0x0016'}, 'endpoint': 0, 'state': {}, 'parts': [part]}
    return call
stored = mx.apply('b 1', 'valve.lab_valve', row, call=fake_hub(266), base='http://hub')
assert calls == [('PUT', 'http://hub/api/entity-mappings/b%201/valve.lab_valve', {'matterDeviceType': 'on_off_plugin_unit'}),
                 ('POST', 'http://hub/api/matter/bridges/b%201/actions/refresh', {})], calls
assert stored['matterDeviceType'] == 'on_off_plugin_unit'
try:
    mx.apply('b', 'valve.lab_valve', row, call=fake_hub(266, stored_override={}), base='http://hub')
except RuntimeError as error:
    assert str(error) == 'MappingExperimentNotApplied'
else:
    raise AssertionError('UnstoredMappingAccepted')
for standalone in (True, False):
    calls.clear()
    good = mx.readback('b', row, call=fake_hub(266, standalone=standalone), base='http://hub')
    assert calls == [('GET', 'http://hub/api/matter/bridges/b/devices', None)]
    assert good == {'expected_matter_device_type': 266, 'observed_matter_device_types': [266],
                    'source': 'hub_api_bridge_devices_endpointToJson', 'applied': True}
    bad = mx.readback('b', row, call=fake_hub(65, standalone=standalone), base='http://hub')  # still WaterValve
    assert bad['applied'] is False and bad['observed_matter_device_types'] == [65]
# color_temperature_light override that still advertises Extended Color (269) must fail.
ct_row = mx.EXPERIMENTS['workarounds_v1']['light_rgb']
assert mx.readback('b', ct_row, call=fake_hub(269), base='http://hub')['applied'] is False
assert mx.readback('b', ct_row, call=fake_hub(268), base='http://hub')['applied'] is True
assert mx.device_types({'type': {'id': '0x0016'}, 'parts': [{'type': {'id': '0x010c'}, 'state': {'descriptor': {
    'deviceTypeList': [{'deviceType': 268}, {'deviceType': 269}]}}}]}) == [268, 269]

ms = (REPO / 'scripts/matter_stack.py').read_text()
i = ms.index('    bridge = until(ready)\n    mapping_readback = None')
j = ms.index("raise RuntimeError('MappingExperimentNotApplied')", i)
k = ms.index("private = ROOT / 'pairing.json'")
assert i < j < k, 'MappingMustBeVerifiedBeforePairingMaterialIsReleased'
assert "mapping_name = mapping_experiment.validate(" in ms
assert "if mapping_readback is not None:\n        report['mapping_experiment'] = mapping_readback" in ms


# ---- 4. Effective flows with a replayed panel ---------------------------------
def png_bytes():
    buffer = BytesIO(); Image.new('RGB', (108, 240), 'white').save(buffer, 'PNG'); return buffer.getvalue()
PNG = png_bytes()


def node(parent, text='', desc='', cls='android.widget.TextView', bounds=(0, 0, 10, 10), clickable='false'):
    return ET.SubElement(parent, 'node', {'package': APP, 'text': text, 'content-desc': desc, 'class': cls,
                                          'enabled': 'true', 'visible-to-user': 'true', 'clickable': clickable,
                                          'bounds': '[%d,%d][%d,%d]' % bounds})


def switch_panel(state):
    root = ET.Element('hierarchy')
    node(root, 'pages/home/index'); node(root, 'TEST_PRODUCT')
    node(root, 'Power On' if state['ha_state'] in ('open', 'on') else 'Power Off')
    node(root, 'Power', bounds=(500, 2260, 580, 2300))
    node(root, '\ue63b', bounds=(500, 2150, 580, 2240))
    return root


def homescene_panel(state):
    root = ET.Element('hierarchy')
    node(root, 'TEST_PRODUCT')
    group = node(root, desc='HomeScene_SwitchView_Switch', cls='android.view.ViewGroup', bounds=(300, 800, 660, 1500))
    node(group, 'Switch', bounds=(400, 900, 500, 950))
    slider = node(root, cls='android.widget.SeekBar', bounds=(100, 1600, 900, 1700))
    slider.set('range-min', '0'); slider.set('range-max', '100')
    node(root, 'Color', bounds=(600, 300, 700, 400), clickable='true')
    return root


def named_panel(labels):
    def build(state):
        root = ET.Element('hierarchy'); node(root, 'TEST_PRODUCT')
        for i, text in enumerate(labels):
            node(root, text, bounds=(100, 300 + i * 200, 900, 450 + i * 200), clickable='true')
        return root
    return build


def run_flow(module, profile_id, experiment, panel, initial, on_tap):
    state = {'ha_state': initial, 'ha_attributes': {}}
    taps, writes, clock, counter = [], [], [0.0], [0]

    def frame():
        counter[0] += 1
        root = panel(state)
        labels = [n.get('text') or n.get('content-desc') for n in root.iter('node')]
        return root, labels, {'capture': str(counter[0]), 'packages': [APP], 'screen_image': 's.png',
                              'hierarchy_capture': {'focus_package': APP, 'focus_stable': True},
                              'matter_snapshot': copy.deepcopy(state)}

    def adb(*args, **kwargs):
        taps.append(args)
        if args[:3] == ('shell', 'input', 'tap'):
            on_tap(state, (int(args[3]), int(args[4])))
        return ''

    def request(url, body, token=None):
        service = '.'.join(url.split('/api/services/')[1].split('/'))
        writes.append((service, {k: v for k, v in body.items() if k != 'entity_id'}))
        action = service.split('.')[1]
        state['ha_state'] = {'turn_on': 'on', 'turn_off': 'off', 'open_valve': 'open',
                             'close_valve': 'closed'}.get(action, state['ha_state'])
        if 'value' in body:
            state['ha_state'] = 'on' if body['value'] is True else 'off' if body['value'] is False else str(body['value'])
        for key in ('brightness', 'hs_color', 'color_temp_kelvin'):
            if key in body:
                state['ha_attributes'][key] = body[key]

    report, result = {}, {'device_name': 'TEST_PRODUCT'}
    original = Path.cwd()
    saved = (module.ROOT, module.snapshot, module.time, module.request)
    with TemporaryDirectory(prefix='e4-flow-') as tmp:
        try:
            os.chdir(tmp)
            Path('artifacts/smartlife-guest').mkdir(parents=True)
            Path('artifacts/smartlife-guest/s.png').write_bytes(PNG)
            Path('ha-token').write_text('test-only')
            os.environ.update(SMARTLIFE_ENTITY_PROFILE=profile_id, SMARTLIFE_EXTENDED_SUITE='false')
            os.environ.pop(mx.ENV, None)
            if experiment is not None:
                os.environ[mx.ENV] = experiment
            module.ROOT = Path(tmp)
            module.snapshot = lambda: copy.deepcopy(state)
            module.time = SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0],
                                          sleep=lambda s: clock.__setitem__(0, clock[0] + s))
            module.request = request
            module.run(report, result, frame, adb)
        finally:
            os.chdir(original)
            module.ROOT, module.snapshot, module.time, module.request = saved
            restore_env()
    return taps, writes, report['entity_functional'], result


def toggle_valve(state, point):
    state['ha_state'] = 'closed' if state['ha_state'] == 'open' else 'open'


# valve_as_plug: switch locator, HA expects open/closed, reverse via valve services.
taps, writes, data, _ = run_flow(type_control, 'valve', 'workarounds_v1', switch_panel, 'closed', toggle_valve)
# Open from HA first (the hub plug is On for every non-"off" state), then close and re-open from the App.
assert [c['name'] for c in data['checks']] == ['ha_to_app_valve.open_valve', 'app_power_off',
                                               'app_power_on', 'ha_to_app_valve.close_valve'], data['checks']
assert data['checks'][0]['app_inputs'] == 0 and data['checks'][3]['app_inputs'] == 0
for check in data['checks'][1:3]:
    assert check['target']['method'] == 'reviewed_visible_switch_Power_glyph' and check['status'] == 'PASS_HA_TRANSITION'
assert data['checks'][1]['before']['ha_state'] == 'open' and data['checks'][1]['ha_observations'][-1]['ha_state'] == 'closed'
assert data['checks'][2]['before']['ha_state'] == 'closed' and data['checks'][2]['ha_observations'][-1]['ha_state'] == 'open'
assert writes == [('valve.open_valve', {}), ('valve.close_valve', {})], writes
assert [t for t in taps if t[:3] == ('shell', 'input', 'tap')] == [('shell', 'input', 'tap', '540', '2195')] * 2
assert data['profile']['id'] == 'valve' and data['profile']['kind'] == 'valve'
assert data['mapping_experiment'] == {'name': 'workarounds_v1', 'effective_flow_kind': 'valve_as_plug',
                                      'locator_kind': 'switch', 'variant_not_original_profile': True}
assert data['status'] == 'FUNCTIONAL_EVIDENCE_REQUIRES_VISUAL_REVIEW'
# Same switch panel without the experiment: the original valve flow never uses the switch locator.
taps, writes, data, _ = run_flow(type_control, 'valve', None, switch_panel, 'closed', toggle_valve)
assert [t for t in taps if t[:3] == ('shell', 'input', 'tap')] == [] and 'mapping_experiment' not in data
assert data['checks'][0]['name'] == 'app_valve_open' and data['checks'][0]['status'] == 'NOT_TESTED_CONTROL_NOT_IDENTIFIED'


def light_tap(state, point):
    if point == (480, 1150):
        state['ha_state'] = 'off' if state['ha_state'] == 'on' else 'on'
    elif point == (500, 1650):
        state['ha_attributes']['brightness'] = 128


# RGB light downgraded: light_dimmable flow only (power, brightness, power off, reverse on/off).
for experiment in ('workarounds_v1', 'rgb_as_dimmable'):
    for pid in ('light_rgb', 'light_rgbw', 'light_rgbww'):
        taps, writes, data, _ = run_flow(type_control, pid, experiment, homescene_panel, 'off', light_tap)
        names = [c['name'] for c in data['checks']]
        assert names == ['app_power_on', 'app_brightness_midpoint', 'app_power_off',
                         'ha_to_app_light.turn_on', 'ha_to_app_light.turn_off'], names
        assert not any(n in names for n in ('open_visible_color_tab', 'app_select_green', 'app_select_blue',
                                            'app_warm_color_temperature', 'app_cool_color_temperature'))
        assert data['checks'][0]['target']['method'] == 'reviewed_native_HomeScene_switch'
        assert data['checks'][1]['target']['method'] == 'unambiguous_native_range_midpoint'
        assert writes == [('light.turn_on', {}), ('light.turn_off', {})], writes
        assert all(c['status'] in ('PASS_HA_TRANSITION', 'VISUAL_REVIEW_REQUIRED') for c in data['checks'])
        assert data['mapping_experiment']['effective_flow_kind'] == 'light_dimmable'
        assert data['profile']['kind'] == pid


def no_tap(state, point):
    pass


# Sensor downgrade: existing HA->App flow unchanged apart from the variant label.
for pid in ('smoke', 'carbon_monoxide'):
    t1, w1, d1, _ = run_flow(type_control, pid, 'workarounds_v1', named_panel([]), 'off', no_tap)
    t0, w0, d0, _ = run_flow(type_control, pid, None, named_panel([]), 'off', no_tap)
    assert d1.pop('mapping_experiment')['effective_flow_kind'] == 'binary_sensor'
    assert (t1, w1, d1) == (t0, w0, d0) and t0 == [] and w0 == [('matter_lab.set_fixture', {'value': True}),
                                                               ('matter_lab.set_fixture', {'value': False})]


# ---- 5. 'none' equivalence with the parent commit -----------------------------
def load_base(name):
    try:
        source = subprocess.run(['git', '-C', str(REPO), 'show', '%s:scripts/%s.py' % (BASE_REF, name)],
                                capture_output=True, text=True, check=True, timeout=30).stdout
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    spec = importlib.util.spec_from_loader('base_' + name, loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(REPO / 'scripts' / (name + '.py'))
    exec(compile(source, module.__file__, 'exec'), module.__dict__)
    return module


base_tc = load_base('smartlife_type_control')
base_batch = load_base('run_entity_app_batch')
if base_tc is None or base_batch is None:
    print('SKIP parent-commit equivalence: git ref %s unavailable' % BASE_REF)
else:
    def valve_named_tap(state, point):
        state['ha_state'] = 'open' if point[1] < 450 else 'closed'
    def rgb_named_tap(state, point):
        state['ha_state'] = 'off' if state['ha_state'] == 'on' else 'on'
    cases = [('valve', named_panel(['Open', 'Close']), 'closed', valve_named_tap),
             ('valve', switch_panel, 'closed', toggle_valve),
             ('light_rgb', named_panel(['Power', 'Color']), 'off', rgb_named_tap),
             ('light_rgb', homescene_panel, 'off', light_tap),
             ('smoke', named_panel([]), 'off', no_tap), ('switch', switch_panel, 'off', toggle_valve)]
    for experiment in (None, 'none', ''):
        for pid, panel, initial, tap in cases:
            new = run_flow(type_control, pid, experiment, panel, initial, tap)
            old = run_flow(base_tc, pid, None, panel, initial, tap)
            assert json.dumps(new, sort_keys=True, default=str) == json.dumps(old, sort_keys=True, default=str), pid
            assert 'mapping_experiment' not in json.dumps(new[2])

    # Batch-level: batch.json written by main() and the run_case result keys are identical.
    def run_main(module, env):
        captured = {}
        saved = module.run_case
        def fake_case(repo, profile, b):
            b['cases'].append({'profile': profile, 'cleanup_verified': True, 'status': 'evidence_collected',
                               'ha_service_audit': {'requested': False}, 'matter_subscribe_trace': {'requested': False},
                               'functional': {'status': 'X'}})
            return b['cases'][-1]
        with TemporaryDirectory(prefix='e4-batch-') as tmp:
            original = Path.cwd(); os.chdir(tmp); saved_argv = sys.argv
            try:
                os.environ.update({'GITHUB_ACTIONS': 'true', 'GITHUB_RUN_ID': '7',
                                   'GITHUB_STEP_SUMMARY': str(Path(tmp) / 'summary.md'), **env})
                module.run_case = fake_case; sys.argv = ['run_entity_app_batch.py']
                captured['code'] = module.main()
                captured['batch'] = (Path(tmp) / 'artifacts/entity-types/batch.json').read_text()
                captured['summary'] = (Path(tmp) / 'summary.md').read_text()
            finally:
                module.run_case = saved; sys.argv = saved_argv; os.chdir(original); restore_env()
        return captured
    for env in ({}, {mx.ENV: 'none'}, {mx.ENV: ''}):
        for profiles in ('valve,light_rgb,smoke', 'all'):
            new = run_main(batch, {'SMARTLIFE_ENTITY_PROFILES': profiles, **env})
            old = run_main(base_batch, {'SMARTLIFE_ENTITY_PROFILES': profiles})
            assert new == old and 'mapping_experiment' not in new['batch'], profiles

    def run_case_result(module, env, profile_id):
        """Drive run_case until its first lab check fails; no subprocess or adb is real."""
        with TemporaryDirectory(prefix='e4-case-') as tmp:
            repo = Path(tmp)
            (repo / 'artifacts/entity-types').mkdir(parents=True)
            (repo / 'artifacts/apk-verification.json').write_text('{}')
            saved = (module.adb, module.subprocess, module.time)
            module.adb = lambda *a, **k: SimpleNamespace(stdout='0', returncode=0)
            module.subprocess = SimpleNamespace(run=lambda *a, **k: SimpleNamespace(returncode=0),
                                                TimeoutExpired=subprocess.TimeoutExpired, Popen=None)
            module.time = SimpleNamespace(time=lambda: 1.0, monotonic=lambda: 1.0, sleep=lambda s: None)
            try:
                os.environ.update({'GITHUB_RUN_ID': '7', **env})
                b = {'cases': []}
                return module.run_case(repo, PROFILES[profile_id], b)
            finally:
                module.adb, module.subprocess, module.time = saved; restore_env()
    for env in ({}, {mx.ENV: 'none'}):
        for pid in ('valve', 'light_rgb', 'smoke', 'switch'):
            new = run_case_result(batch, env, pid); old = run_case_result(base_batch, {}, pid)
            assert new == old and new['error'] == 'RequiresDisposableLabEmulator', (pid, new)
    variant = run_case_result(batch, {mx.ENV: 'workarounds_v1'}, 'valve')
    assert variant['variant_not_original_profile'] is True
    assert variant['mapping_experiment'] == mx.describe('workarounds_v1', PROFILES['valve'])
    assert variant['profile']['id'] == 'valve'
    print('parent-commit equivalence verified for none/"" (type_control, batch.json, summary, run_case)')

# Opt-in batch.json labels the variant and never claims the original profile.
def variant_batch():
    saved = batch.run_case
    with TemporaryDirectory(prefix='e4-variant-') as tmp:
        original = Path.cwd(); os.chdir(tmp); saved_argv = sys.argv
        try:
            os.environ.update({'GITHUB_ACTIONS': 'true', 'GITHUB_RUN_ID': '7', mx.ENV: 'workarounds_v1',
                               'SMARTLIFE_ENTITY_PROFILES': 'valve', 'GITHUB_STEP_SUMMARY': str(Path(tmp) / 's.md')})
            def fake_case(repo, profile, b):
                case = {'profile': profile, 'cleanup_verified': True, 'status': 'evidence_collected',
                        'ha_service_audit': {'requested': False}, 'matter_subscribe_trace': {'requested': False},
                        'functional': {'status': 'X'}, 'variant_not_original_profile': True,
                        'mapping_experiment': mx.describe('workarounds_v1', profile)}
                b['cases'].append(case); return case
            batch.run_case = fake_case; sys.argv = ['x']
            batch.main()
            return json.loads((Path(tmp) / 'artifacts/entity-types/batch.json').read_text()), (Path(tmp) / 's.md').read_text()
        finally:
            batch.run_case = saved; sys.argv = saved_argv; os.chdir(original); restore_env()
data, summary = variant_batch()
assert data['mapping_experiment']['name'] == 'workarounds_v1' and data['mapping_experiment']['variant_not_original_profile']
assert data['mapping_experiment']['profiles'][0]['override'] == {'matterDeviceType': 'on_off_plugin_unit'}
assert 'valve (variant mapping_experiment=workarounds_v1, not original profile)' in summary

# ---- 6. Workflow wiring ------------------------------------------------------
workflow = yaml.safe_load((REPO / '.github/workflows/entity-types.yml').read_text())
inputs = workflow[True]['workflow_dispatch']['inputs']
spec = inputs['mapping_experiment']
assert spec['type'] == 'choice' and spec['default'] == 'none' and spec['options'] == list(mx.EXPERIMENTS)
assert 'separate' in spec['description'] and 'single lab' in spec['description']
assert len(inputs) == 14 <= 25
assert workflow['jobs']['entity-app']['env']['SMARTLIFE_MAPPING_EXPERIMENT'] == '${{ inputs.mapping_experiment }}'
print('PASS mapping experiment: table/scope fail-fast, apply+readback, valve_as_plug/light_dimmable/sensor flows, none equivalent')
