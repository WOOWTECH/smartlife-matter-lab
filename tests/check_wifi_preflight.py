"""Replay network-readiness transitions; does not simulate vendor App success."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import importlib.util
import json
import ast
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wifi_preflight', ROOT / 'scripts/wifi_preflight.py')
wifi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wifi)


def replay(sequence, probe_seconds=0, *, validated=True, require_validated=False):
    calls, clock = [], [0.0]
    samples = iter(sequence)
    last = sequence[-1]

    def adb(*args, **kwargs):
        nonlocal last
        calls.append(args)
        if args[:3] == ('shell', 'settings', 'get'):
            return '0'
        assert args[:4] == ('shell', 'am', 'instrument', '-w'), args
        last = next(samples, last)
        clock[0] += probe_seconds
        state = {key: False for key in wifi.FIELDS}
        state.update(wifi_enabled=True, any_wifi=True, wifi_internet=True,
                     wifi_validated=validated, completed=True, active_wifi=last,
                     active_internet=last, active_validated=last and validated)
        return '\n'.join('INSTRUMENTATION_RESULT: ' + key + '=' + str(value).lower()
                         for key, value in state.items())

    def sleep(seconds):
        clock[0] += seconds

    with TemporaryDirectory(prefix='smartlife-wifi-check-') as temp:
        wifi.OUT = Path(temp) / 'wifi-state.json'
        wifi.time = SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0], sleep=sleep)
        result = wifi.wait_ready(adb, 'immediately_before_app', require_validated=require_validated)
        history = json.loads(wifi.OUT.read_text())['samples']
    assert all(call[1] != 'svc' for call in calls), 'Read-only wait changed network settings'
    assert len(history) <= 12
    return result, history


assert hasattr(wifi, 'wait_ready'), 'Missing bounded read-only readiness wait before App launch'
# Run36 observed an initial false default network despite available validated Wi-Fi.
result, history = replay([False, True, False, True, True])
assert result['ready'] is True and result['consecutive_ready_samples'] == 2
assert len(history) == 5 and [item['active_wifi'] for item in history] == [False, True, False, True, True]
assert history[0]['wifi_validated'] is True and history[0]['ready'] is False

result, history = replay([False, True] * 6)
assert result['ready'] is False and result['consecutive_ready_samples'] == 1
assert len(history) == 12, 'Alternating samples must not satisfy stability'

result, history = replay([False] * 12)
assert result['ready'] is False and len(history) == 12

result, history = replay([True, True], probe_seconds=25)
assert result['ready'] is False, 'A probe returning after the deadline must not pass'
assert len(history) == 2
print('PASS: transient recovery retained, two consecutive samples required, never-ready and deadline rejected; wait is read-only')

# The actual9b failure: transport is selected but Android has not validated Internet.
result, history = replay([True, True], validated=False, require_validated=True)
assert result['ready'] is False and len(history)==12
assert all(x['internet_validation_required'] and not x['ready'] for x in history)
result, history = replay([True, True], validated=False)
assert result['ready'] is True, 'Legacy transport-only policy changed'
result, history = replay([True, True], require_validated=True)
assert result['ready'] is True and len(history)==2
print('PASS: actual9b unvalidated Internet rejected for batch; validated batch accepted; legacy transport policy retained')

# Execute the real caller block in each mode, without booting Android or the App.
tree = ast.parse((ROOT / 'scripts/android_probe.py').read_text())
relay_if = next(node for node in ast.walk(tree) if isinstance(node, ast.If)
                and 'SMARTLIFE_PAIRING_METHOD' in ast.unparse(node.test)
                and 'qr_guest_dns_relay' in ast.unparse(node.test))
container = next(value for node in ast.walk(tree) for _, value in ast.iter_fields(node)
                 if isinstance(value, list) and relay_if in value)
start = container.index(relay_if)
stop = next(index for index in range(start + 1, len(container))
            if isinstance(container[index], ast.If)
            and 'LabDefaultWifiTransportNotObservedBeforeApp' in ast.unparse(container[index]))
snippet = compile(ast.fix_missing_locations(ast.Module(body=container[start:stop + 1], type_ignores=[])),
                  'actual-before-App-caller', 'exec')
relay_temp=TemporaryDirectory(prefix='wifi-caller-fixture-')
relay_out=Path(relay_temp.name)
(relay_out/'guest-dns-relay.json').write_text('{}')
for mode in ['manual', 'qr', 'qr_guest_dns_relay', 'manual_guest_dns_relay']:
    for is_ready in [False, True]:
        calls = []

        def wait(adb, stage, *, require_validated=False):
            assert require_validated == (mode == 'manual_guest_dns_relay')
            calls.append(('wait', stage))
            return {'ready': is_ready}

        modules = {'wifi_preflight': SimpleNamespace(wait_ready=wait),
                   'android_internet_probe': SimpleNamespace(run=lambda stage: calls.append(('internet',stage)) or {'identity':'offline_fixture'}),
                   'android_dns_relay': SimpleNamespace(start=lambda: calls.append(('relay',)) or {'status':'fixture'}, read_report=lambda:{}, ready_for_app=lambda value:True)}
        scope = {'os': SimpleNamespace(environ={'SMARTLIFE_PAIRING_METHOD': mode}),
                 'adb': object(), 'report': {}, 'BATCH': mode == 'manual_guest_dns_relay', 'OUT':relay_out, 'json':json}
        with patch.dict(sys.modules, modules):
            try:
                exec(snippet, scope)
            except RuntimeError as error:
                assert not is_ready and str(error) == 'LabDefaultWifiTransportNotObservedBeforeApp'
            else:
                assert is_ready, 'Not-ready caller was allowed to start App'
        assert calls.count(('wait', 'immediately_before_app')) == 1
        assert (('relay',) in calls) == (mode in ('qr_guest_dns_relay','manual_guest_dns_relay'))
        assert (('internet','wifi_before_app_failure') in calls) == (mode=='manual_guest_dns_relay' and not is_ready)
relay_temp.cleanup()
print('PASS: actual caller waits and rejects not-ready samples in every pairing mode')
