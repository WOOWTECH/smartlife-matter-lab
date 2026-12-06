"""A lone App "Loading..." spinner is observed without any input; mocks are not vendor functionality proof.

The fixture is the real hierarchy of run47659123693 capture 14 (leak, bridge): the single child tap had been
made, the hierarchy held only the App's modal spinner while the picture taken a moment later already showed
the loaded panel. The flow used to stop there as unknown_post_fabric_ui_requires_review.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import copy
import os
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import smartlife_control as subject
import smartlife_type_control as type_control

APP = subject.APP
SPINNER = ET.parse(ROOT / 'tests/fixtures/ui/app-progress-dialog-loading.xml').getroot()


def node(parent, text='', **attrs):
    return ET.SubElement(parent, 'node', {'package': APP, 'text': text, 'enabled': 'true',
                                          'visible-to-user': 'true', 'clickable': 'false', **attrs})


# --- recognizer: only the exact spinner shape authorizes observation -------------------------------------
assert subject.app_progress_dialog(SPINNER, ['Loading...'])
assert subject.identified_panel_loading(SPINNER, ['Loading...'])
assert subject.identified_panel_loading(ET.Element('hierarchy'), [])            # existing empty destination
assert not subject.identified_panel_loading(ET.Element('hierarchy'), ['Unknown'])


def spinner_variant(change):
    root = copy.deepcopy(SPINNER)
    change(root)
    return root


def bar(root):
    return next(n for n in root.iter('node') if n.get('resource-id') == subject.APP_PROGRESS_BAR)


def message(root):
    return next(n for n in root.iter('node') if n.get('resource-id') == subject.APP_PROGRESS_MESSAGE)


variants = {
    'another visible label': (SPINNER, ['Loading...', 'Color Light']),
    'no label at all is the old empty rule, a different label is not': (SPINNER, ['Loading']),
    'foreign package': (spinner_variant(lambda r: r.append(ET.Element('node', {'package': 'other.app'}))), ['Loading...']),
    'second bar': (spinner_variant(lambda r: r.append(copy.deepcopy(bar(r)))), ['Loading...']),
    'no bar': (spinner_variant(lambda r: bar(r).set('resource-id', '')), ['Loading...']),
    'bar of another package': (spinner_variant(lambda r: bar(r).set('resource-id', 'other.app:id/progress_dialog_bar')),
                               ['Loading...']),
    'second message': (spinner_variant(lambda r: r.append(copy.deepcopy(message(r)))), ['Loading...']),
    'failure text': (spinner_variant(lambda r: message(r).set('text', 'Loading failed')), ['Loading failed']),
    'other case': (spinner_variant(lambda r: message(r).set('text', 'loading...')), ['loading...']),
}
for name, (root, labels) in variants.items():
    if name.startswith('no label at all'):
        assert not subject.app_progress_dialog(root, labels), name
        continue
    assert not subject.app_progress_dialog(root, labels), name
    assert not subject.identified_panel_loading(root, labels), name


# --- flow replay: gateway -> one child tap -> spinner frames -> loaded panel --------------------------------
def run(spinner_frames, spinner_forever=False):
    clock = [0.0]
    trace = []
    frames = []
    after_tap = []
    done = ET.Element('hierarchy', fixture='completion')
    for label in ('Matter Gateway Fallback', 'Added successfully'):
        node(done, label)
    button = node(done, 'Done', **{'resource-id': APP + ':id/btnDone', 'bounds': '[0,0][100,100]'})
    gateway = ET.Element('hierarchy', fixture='gateway')
    node(gateway, **{'resource-id': APP + ':id/miniapp_container'})
    for title in ('Home', 'Gateway', 'Online device: 0 item'):
        node(gateway, title)
    card = node(gateway, **{'class': 'android.view.View', 'bounds': '[42,619][525,1008]'})
    node(card, 'Color Light', **{'class': 'android.widget.TextView', 'bounds': '[42,861][525,950]'})
    panel = ET.Element('hierarchy', fixture='panel')
    for label in ('Color Light', 'Contact Status'):
        node(panel, label)
    sequence = [copy.deepcopy(SPINNER) for _ in range(spinner_frames)] + ([] if spinner_forever else [panel])
    report = {'steps': []}

    def capture(index, secrets, **kwargs):
        assert kwargs == {'screenshot': False}
        if not frames:
            root = done
        elif 'child_tap' in trace:
            root = sequence[min(len(after_tap), len(sequence) - 1)]
            after_tap.append(root)
        else:
            root = gateway
        frames.append(root)
        return root, [n.get('text') for n in root.iter('node') if n.get('text')]
    capture.last_method = {'focus_package': APP, 'focus_stable': True}

    def adb(*args, **kwargs):
        if args == ('exec-out', 'screencap', '-p'):
            return b'collector-test-placeholder'
        assert args == ('shell', 'input', 'tap', '283', '905'), 'unexpected App input ' + repr(args)
        trace.append('child_tap')

    def type_run(report, result, *args):
        assert result['device_name'] == 'Color Light'
        trace.append('type_phase')
        result['status'] = 'TEST_ONLY_CHILD_DESTINATION_REACHED'

    original_dir = Path.cwd()
    old_env = {k: os.environ.get(k) for k in ('SMARTLIFE_ENTITY_PROFILE', 'SMARTLIFE_ENTITY_TOPOLOGY')}
    old_complete, old_time, old_type, old_snapshot = subject.completed_device, subject.time, type_control.run, subject.snapshot
    with TemporaryDirectory(prefix='progress-dialog-') as tmp:
        try:
            os.chdir(tmp)
            Path('artifacts/smartlife-guest').mkdir(parents=True)
            os.environ.update(SMARTLIFE_ENTITY_PROFILE='leak', SMARTLIFE_ENTITY_TOPOLOGY='bridge')
            subject.completed_device = lambda root, state: 'Matter Gateway Fallback' if root.get('fixture') == 'completion' else None
            subject.snapshot = lambda: {'fabric_count': 1, 'commissioned': True}
            subject.time = SimpleNamespace(monotonic=lambda: clock[0],
                                           sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds))
            type_control.run = type_run
            subject.run(report, 0, [], capture,
                        lambda root, names: (button, [0, 0, 100, 100]) if root.get('fixture') == 'completion' else None,
                        lambda target: trace.append('Done'), adb)
        finally:
            os.chdir(original_dir)
            subject.completed_device, subject.time, type_control.run, subject.snapshot = old_complete, old_time, old_type, old_snapshot
            for key, value in old_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
    observed = [s['action'] for s in report['steps'] if s.get('action') == 'observe_identified_panel_loading_only']
    return trace, report, observed, clock[0]


for count in (1, 3):
    trace, report, observed, _ = run(count)
    assert trace == ['Done', 'child_tap', 'type_phase'], (count, trace)
    assert len(observed) == count, (count, observed)
    assert report['post_fabric']['status'] == 'TEST_ONLY_CHILD_DESTINATION_REACHED', report['post_fabric']['status']

trace, report, observed, elapsed = run(1, spinner_forever=True)
assert trace == ['Done', 'child_tap'], 'A spinner that never ends must not cause any further input: %r' % (trace,)
assert report['post_fabric']['status'] == 'native_panel_not_identified_within_90s', report['post_fabric']['status']
assert elapsed >= 90 and observed, (elapsed, observed)
print('PASS lone App spinner waits without input (bounded at 90 s), exact shape only, panel used once loaded')
