"""Opt-in bridge child discovery: one tap, label recorded, no guessed input after it.

Replays de-identified real Gateway pages; mocks are not vendor functionality proof.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import copy
import json
import os
import sys
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))
import smartlife_control as subject
import smartlife_type_control as type_control
import run_entity_app_batch as batch

APP = subject.APP
FIXTURES = REPO / 'tests/fixtures/ui'
ENV_KEYS = ('SMARTLIFE_ENTITY_PROFILE', 'SMARTLIFE_ENTITY_TOPOLOGY', subject.DISCOVERY_ENV,
            'SMARTLIFE_ENTITY_PROFILES', 'SMARTLIFE_EXTENDED_SUITE')
SAVED_ENV = {k: os.environ.get(k) for k in ENV_KEYS}


def restore_env():
    for key, value in SAVED_ENV.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def page(name):
    return ET.parse(FIXTURES / name).getroot()


def caption(root):
    return next(n for n in root.iter('node') if n.get('text') in ('mts150', 'Color Light'))


def card(root):
    parents = {c: p for p in root.iter() for c in p}
    return caption(root), parents[caption(root)], parents


for name in ('bridge-gateway-climate-14.xml', 'bridge-gateway-contact-12.xml'):
    assert (FIXTURES / name).stat().st_size < 40 * 1024

climate = page('bridge-gateway-climate-14.xml')
contact = page('bridge-gateway-contact-12.xml')

# Reviewed behaviour is byte-for-byte the historical return value.
reviewed = subject.gateway_child_card(climate, 'climate')
assert reviewed == {'label': 'mts150', 'point': reviewed['point'], 'bounds': reviewed['bounds'],
                    'card_bounds': reviewed['card_bounds'], 'online_device_label': 'Online device: 0 item',
                    'method': 'reviewed_single_gateway_child_caption',
                    'accessibility_clickable': reviewed['accessibility_clickable']}
assert 'label_reviewed' not in reviewed
assert subject.gateway_child_card(climate, 'climate', discovery=True) == reviewed
assert subject.gateway_child_card(contact, 'contact')['label'] == 'Color Light'

# Default off: unreviewed profiles stay None.
for profile in ('switch', 'fan', 'light_onoff', 'humidity', 'lock', 'valve'):
    assert subject.gateway_child_card(climate, profile) is None
    assert subject.gateway_child_card(contact, profile) is None

# Discovery on: an unreviewed profile gets the observed label, marked unreviewed.
found = subject.gateway_child_card(climate, 'switch', discovery=True)
assert found['label'] == 'mts150' and found['label_reviewed'] is False
assert found['point'] == reviewed['point']
assert found['method'] == 'unreviewed_single_gateway_child_caption_discovery'
assert subject.gateway_child_card(contact, 'fan', discovery=True)['label'] == 'Color Light'

# Reviewed profiles still require their own label even with discovery on.
assert subject.gateway_child_card(contact, 'climate', discovery=True) is None
assert subject.gateway_child_card(climate, 'cover', discovery=True) is None


def mutated(edit, source=climate):
    root = copy.deepcopy(source)
    edit(root)
    return root


def zero_cards(root):
    text, box, parents = card(root)
    parents[box].remove(box)


def two_cards(root):
    text, box, parents = card(root)
    parents[box].append(copy.deepcopy(box))


def counter(value):
    def edit(root):
        next(n for n in root.iter('node') if n.get('text', '').startswith('Online device:')).set('text', value)
    return edit


def oversize(root):
    card(root)[1].set('bounds', '[0,0][1080,2400]')


def caption_outside(root):
    card(root)[0].set('bounds', '[0,0][10,10]')


def label(value):
    return lambda root: caption(root).set('text', value)


def drop(text):
    def edit(root):
        node = next(n for n in root.iter('node') if n.get('text') == text)
        node.set('text', '')
    return edit


rejections = {
    'zero_cards': zero_cards, 'two_cards': two_cards,
    'counter_two': counter('Online device: 2 item'), 'counter_missing_brackets': counter('Online device: [10] item'),
    'card_too_large': oversize, 'caption_outside_card': caption_outside,
    'missing_home': drop('Home'), 'missing_gateway': drop('Gateway'),
    'empty_label': label('   '), 'redacted_label': label('[redacted-code]'),
}
for action in ('Add', 'add device', 'Scan', 'Log in', 'Sign up', 'Retry', 'Cancel', 'Try again', 'OK', 'Done'):
    rejections['action_' + action] = label(action)
for name, edit in rejections.items():
    for source in (climate, contact):
        assert subject.gateway_child_card(mutated(edit, source), 'switch', discovery=True) is None, name
for action in ('Add', 'Scan', 'Log in', 'Sign up', 'Retry', 'Cancel'):
    assert not subject.discovery_label_allowed(action)
# Counter "[01] item" form (the pattern allows 0 or 1 online device).
assert subject.gateway_child_card(mutated(counter('Online device: 1 item')), 'switch', discovery=True)

# Environment parsing fails closed.
os.environ.pop(subject.DISCOVERY_ENV, None)
assert subject.bridge_child_discovery_enabled() is False
os.environ[subject.DISCOVERY_ENV] = 'TRUE'
assert subject.bridge_child_discovery_enabled() is True
os.environ[subject.DISCOVERY_ENV] = 'yes'
try:
    subject.bridge_child_discovery_enabled()
    raise AssertionError('invalid discovery value accepted')
except ValueError as error:
    assert str(error) == 'UnknownBridgeChildDiscoveryValue'
restore_env()


# Full post-fabric replay: one tap, recorded label, nothing else.
def run_flow(profile, discovery, child_frame):
    clock = [0.0]; trace = []; frames = []
    done = ET.Element('hierarchy', fixture='completion')
    for text in ('Matter Gateway Fallback', 'Added successfully'):
        ET.SubElement(done, 'node', {'package': APP, 'text': text, 'enabled': 'true', 'visible-to-user': 'true'})
    button = ET.SubElement(done, 'node', {'package': APP, 'text': 'Done', 'resource-id': APP + ':id/btnDone',
                                          'enabled': 'true', 'visible-to-user': 'true', 'bounds': '[0,0][100,100]'})
    report = {'steps': []}
    point = [str(v) for v in subject.gateway_child_card(climate, 'climate')['point']]

    def capture(index, secrets, **kwargs):
        root = done if not frames else (child_frame if 'child_tap' in trace and child_frame is not None else climate)
        frames.append(root)
        return root, [n.get('text') for n in root.iter('node') if n.get('text')]
    capture.last_method = {'focus_package': APP, 'focus_stable': True}

    def adb(*args, **kwargs):
        if args == ('exec-out', 'screencap', '-p'):
            return b'collector-test-placeholder'
        assert args == ('shell', 'input', 'tap', *point), args
        trace.append('child_tap')

    def type_run(report, result, *args):
        trace.append('type_phase')
        result['status'] = 'TEST_ONLY_TYPE_PHASE'

    def tap(target):
        trace.append('tap:' + (target[0].get('text') or ''))

    def choose(root, names):
        if root.get('fixture') == 'completion':
            return (button, [0, 0, 100, 100])
        return None
    original = Path.cwd()
    saved = (subject.completed_device, subject.time, subject.snapshot, type_control.run)
    with TemporaryDirectory(prefix='bridge-discovery-') as tmp:
        try:
            os.chdir(tmp); Path('artifacts/smartlife-guest').mkdir(parents=True)
            os.environ.update(SMARTLIFE_ENTITY_PROFILE=profile, SMARTLIFE_ENTITY_TOPOLOGY='bridge')
            os.environ[subject.DISCOVERY_ENV] = 'true' if discovery else 'false'
            subject.completed_device = lambda root, state: 'Matter Gateway Fallback' if root.get('fixture') == 'completion' else None
            subject.snapshot = lambda: {'fabric_count': 1, 'commissioned': True}
            subject.time = SimpleNamespace(monotonic=lambda: clock[0],
                                           sleep=lambda s: clock.__setitem__(0, clock[0] + s))
            type_control.run = type_run
            subject.run(report, 0, [], capture, choose, tap, adb)
        finally:
            os.chdir(original)
            subject.completed_device, subject.time, subject.snapshot, type_control.run = saved
            restore_env()
    return trace, report


trace, report = run_flow('switch', False, None)
assert trace == ['tap:Done'] and 'bridge_child_discovery' not in report['post_fabric']
assert report['post_fabric']['status'] == 'gateway_child_destination_not_identified_within_90s'

trace, report = run_flow('switch', True, None)
assert trace == ['tap:Done', 'child_tap'], trace
assert report['post_fabric']['bridge_child_discovery'] == {
    'label': 'mts150', 'label_reviewed': False,
    'method': 'unreviewed_single_gateway_child_caption_discovery',
    'source_capture': report['post_fabric']['gateway_child_navigation']['source_capture']}

# Reviewed profile with discovery on: unchanged path, no discovery record.
trace, report = run_flow('climate', True, None)
assert trace == ['tap:Done', 'child_tap'] and 'bridge_child_discovery' not in report['post_fabric']
assert report['post_fabric']['identity_source'] == 'single_success_card_then_one_reviewed_gateway_child'

# Child panel arrives (named, not home): type phase runs but App input is refused there (below).
panel = ET.Element('hierarchy', fixture='child')
ET.SubElement(panel, 'node', {'package': APP, 'text': 'mts150', 'enabled': 'true', 'visible-to-user': 'true'})
trace, report = run_flow('switch', True, panel)
assert trace == ['tap:Done', 'child_tap', 'type_phase'], trace

# Child panel shows the label on Home (would invite a re-open tap) -> refused, no tap.
home = copy.deepcopy(panel)
for text in ('Home', 'Smart', 'Me'):
    ET.SubElement(home, 'node', {'package': APP, 'text': text, 'enabled': 'true', 'visible-to-user': 'true'})
trace, report = run_flow('switch', True, home)
assert trace == ['tap:Done', 'child_tap'], trace
assert report['post_fabric']['status'] == 'unreviewed_discovery_panel_input_refused'

# Miniapp child with completion text would reach measured visual control -> refused.
mini = copy.deepcopy(panel)
ET.SubElement(mini, 'node', {'package': APP, 'resource-id': APP + ':id/miniapp_container', 'enabled': 'true', 'visible-to-user': 'true'})
ET.SubElement(mini, 'node', {'package': APP, 'text': 'Added successfully', 'enabled': 'true', 'visible-to-user': 'true'})
trace, report = run_flow('switch', True, mini)
assert trace == ['tap:Done', 'child_tap'], trace
assert report['post_fabric']['status'] == 'unreviewed_discovery_panel_input_refused'


# Type phase: a plausible named "Power" control is tapped for reviewed panels
# but refused when the panel came from unreviewed discovery.
def run_type(discovery):
    root = ET.Element('hierarchy')
    ET.SubElement(root, 'node', {'package': APP, 'text': 'mts150', 'enabled': 'true', 'visible-to-user': 'true'})
    ET.SubElement(root, 'node', {'package': APP, 'text': 'Power', 'enabled': 'true', 'visible-to-user': 'true',
                                 'clickable': 'true', 'bounds': '[400,1800][600,2000]'})
    taps = []
    clock = [0.0]

    def frame():
        return root, ['mts150', 'Power'], {'capture': '20', 'packages': [APP], 'screen_image': '20.png',
                                           'hierarchy_capture': {'focus_package': APP, 'focus_stable': True},
                                           'matter_snapshot': {'ha_state': 'off', 'ha_attributes': {}}}

    def adb(*args, **kwargs):
        taps.append(args)
    report = {}
    result = {'device_name': 'mts150'}
    if discovery:
        result['bridge_child_discovery'] = {'label': 'mts150', 'label_reviewed': False}
    original = Path.cwd()
    saved = (type_control.ROOT, type_control.snapshot, type_control.time, type_control.request)
    with TemporaryDirectory(prefix='bridge-discovery-type-') as tmp:
        try:
            os.chdir(tmp)
            Path('artifacts/smartlife-guest').mkdir(parents=True)
            Path('artifacts/smartlife-guest/20.png').write_bytes(b'not-a-png')
            Path('ha-token').write_text('test-only')
            os.environ.update(SMARTLIFE_ENTITY_PROFILE='switch', SMARTLIFE_EXTENDED_SUITE='false')
            type_control.ROOT = Path(tmp)
            type_control.snapshot = lambda: {'ha_state': 'off', 'ha_attributes': {}}
            type_control.time = SimpleNamespace(time=lambda: 0.0, monotonic=lambda: clock[0],
                                                sleep=lambda s: clock.__setitem__(0, clock[0] + s))
            type_control.request = lambda *a, **k: (_ for _ in ()).throw(AssertionError('HA write'))
            type_control.run(report, result, frame, adb)
        finally:
            os.chdir(original)
            type_control.ROOT, type_control.snapshot, type_control.time, type_control.request = saved
            restore_env()
    return taps, report['entity_functional']


taps, data = run_type(False)
assert taps == [('shell', 'input', 'tap', '500', '1900')], 'control guard test lost its contrast case'
taps, data = run_type(True)
assert taps == [], taps
assert data['checks'][0]['status'] == 'NOT_TESTED_CONTROL_NOT_IDENTIFIED'
assert data['app_input_policy'] == 'refused_unreviewed_bridge_child_discovery_panel'



# Discovery type phase per control kind: zero App taps inside type_control, reverse
# observation still runs. The single child-card tap belongs to smartlife_control.run
# (covered by run_flow above); here type_control.run gets its own adb recorder, so any
# tap recorded below would have been issued by the type phase on the unreviewed panel.
def run_discovery_type(profile_id, initial, labels=('mts150', 'Power', 'On', 'Off', 'Unlock', 'Lock', 'Middle')):
    root = ET.Element('hierarchy')
    for i, text in enumerate(labels):
        ET.SubElement(root, 'node', {'package': APP, 'text': text, 'enabled': 'true', 'visible-to-user': 'true',
                                     'clickable': 'true', 'bounds': '[100,%d][900,%d]' % (300 + i * 200, 450 + i * 200)})
    state = {'ha_state': initial, 'ha_attributes': {}}
    taps, writes = [], []
    clock = [0.0]
    counter = [20]

    def frame():
        counter[0] += 1
        return root, list(labels), {'capture': str(counter[0]), 'packages': [APP], 'screen_image': '20.png',
                                    'hierarchy_capture': {'focus_package': APP, 'focus_stable': True},
                                    'matter_snapshot': copy.deepcopy(state)}

    def request(url, body, token=None):
        action = url.rsplit('/', 1)[-1]
        writes.append(action)
        state['ha_state'] = {'turn_on': 'on', 'turn_off': 'off', 'unlock': 'unlocked', 'lock': 'locked'}.get(action, state['ha_state'])
        if 'value' in body:
            state['ha_state'] = str(body['value'])
        for key in ('percentage', 'brightness'):
            if key in body:
                state['ha_attributes'][key] = body[key]
    report = {}
    result = {'device_name': 'mts150', 'bridge_child_discovery': {'label': 'mts150', 'label_reviewed': False}}
    original = Path.cwd()
    saved = (type_control.ROOT, type_control.snapshot, type_control.time, type_control.request)
    with TemporaryDirectory(prefix='bridge-discovery-kind-') as tmp:
        try:
            os.chdir(tmp)
            Path('artifacts/smartlife-guest').mkdir(parents=True)
            Path('artifacts/smartlife-guest/20.png').write_bytes(b'not-a-png')
            Path('ha-token').write_text('test-only')
            os.environ.update(SMARTLIFE_ENTITY_PROFILE=profile_id, SMARTLIFE_EXTENDED_SUITE='false')
            type_control.ROOT = Path(tmp)
            type_control.snapshot = lambda: copy.deepcopy(state)
            type_control.time = SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0],
                                                sleep=lambda s: clock.__setitem__(0, clock[0] + s))
            type_control.request = request
            type_control.run(report, result, frame, lambda *a, **k: taps.append(a))
        finally:
            os.chdir(original)
            type_control.ROOT, type_control.snapshot, type_control.time, type_control.request = saved
            restore_env()
    return taps, writes, report['entity_functional']


UNREVIEWED_STATUS = 'UNREVIEWED_DISCOVERY_REVERSE_OBSERVATION_ONLY_REQUIRES_VISUAL_REVIEW'
for profile_id, initial, expected_writes in (('light_onoff', 'off', ['turn_on', 'turn_off']),
                                             ('switch', 'off', ['turn_on', 'turn_off']),
                                             ('fan', 'off', ['turn_on', 'turn_off']),
                                             ('lock', 'locked', ['unlock', 'lock'])):
    taps, writes, data = run_discovery_type(profile_id, initial)
    assert taps == [], (profile_id, taps)
    assert writes == expected_writes, (profile_id, writes)
    commands = [c for c in data['checks'] if c.get('direction') != 'ha_to_app']
    reverses = [c for c in data['checks'] if c.get('direction') == 'ha_to_app']
    assert commands and all(c['status'] == 'NOT_TESTED_CONTROL_NOT_IDENTIFIED' and 'target' not in c for c in commands)
    assert len(reverses) == 2 and all(c['app_inputs'] == 0 and c['ha_service_transition'] == 'PASS'
                                      and len(c['captures']) == 2 and all(x['image_sha256'] for x in c['captures'])
                                      for c in reverses), profile_id
    assert data['status'] == UNREVIEWED_STATUS and 'PASS' not in data['status']
    assert data['app_input_policy'] == 'refused_unreviewed_bridge_child_discovery_panel'

# Terminal dialog still stops first: no reverse, no HA write, no tap.
taps, writes, data = run_discovery_type('switch', 'off', ('mts150', 'Offline Device'))
assert taps == [] and writes == [] and data['status'] == 'device_offline'

# Sensor kinds unchanged: reverse only, historical status.
taps, writes, data = run_discovery_type('temperature', '20.0')
assert taps == [] and data['status'] == 'SENSOR_UPDATES_RECORDED_REQUIRES_VISUAL_REVIEW'

# Label rules: action words by word boundary, navigation words exact only.
for bad in ('Add Scene', 'Scan QR', 'Log in now', 'Sign up', 'Cancel Setup', 'retry', 'OK', 'Home', 'Settings', 'more'):
    assert not subject.discovery_label_allowed(bad), bad
for good in ('Smart Plug', 'Color Light', 'Wi-Fi Window Covering Motor', 'mts150', 'Occupancy Sensor', 'Home Sensor',
             'Addison Lamp', 'Backdoor Contact'):
    assert subject.discovery_label_allowed(good), good
assert subject.gateway_child_card(mutated(label('Smart Plug')), 'switch', discovery=True)['label'] == 'Smart Plug'
assert subject.gateway_child_card(mutated(label('Add Scene')), 'switch', discovery=True) is None

# Batch validation before any lab resource; workflow wiring.
source = (REPO / 'scripts/run_entity_app_batch.py').read_text()
validate = source.index("raise ValueError('BridgeChildDiscoveryRequiresBridge')")
assert validate < source.index("(repo / 'artifacts/entity-types').mkdir") < source.index('case=run_case(')
assert batch.bridge_child_discovery_enabled is subject.bridge_child_discovery_enabled
saved_argv, saved_gh = sys.argv, {k: os.environ.get(k) for k in ('GITHUB_ACTIONS', 'GITHUB_RUN_ID')}
original = Path.cwd()
with TemporaryDirectory(prefix='bridge-discovery-batch-') as tmp:
    try:
        os.chdir(tmp)
        sys.argv = ['run_entity_app_batch.py', '--profiles', 'switch']
        os.environ.update(GITHUB_ACTIONS='true', GITHUB_RUN_ID='1', SMARTLIFE_ENTITY_TOPOLOGY='standalone')
        os.environ[subject.DISCOVERY_ENV] = 'true'
        try:
            batch.main()
            raise AssertionError('standalone discovery accepted')
        except ValueError as error:
            assert str(error) == 'BridgeChildDiscoveryRequiresBridge'
        assert not Path('artifacts').exists(), 'resources created before validation'
    finally:
        os.chdir(original); sys.argv = saved_argv; restore_env()
        for key, value in saved_gh.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
import yaml
workflow = yaml.safe_load((REPO / '.github/workflows/entity-types.yml').read_text())
inputs = workflow[True]['workflow_dispatch']['inputs']
assert len(inputs) == 14 <= 25
assert inputs['bridge_child_discovery']['type'] == 'boolean' and inputs['bridge_child_discovery']['default'] is False
text = (REPO / '.github/workflows/entity-types.yml').read_text()
assert 'SMARTLIFE_BRIDGE_CHILD_DISCOVERY: ${{ inputs.bridge_child_discovery }}' in text
print('PASS opt-in bridge child discovery: default unchanged, single tap, label recorded, unreviewed panel input refused')
