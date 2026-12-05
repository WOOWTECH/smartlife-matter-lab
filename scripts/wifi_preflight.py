"""Observe public Android transport state; only enable Wi-Fi in this lab guest."""
from pathlib import Path
import json
import re
import time

OUT = Path('artifacts/wifi-state.json')
FIELDS = ('wifi_enabled', 'active_wifi', 'active_ethernet', 'active_cellular',
          'active_vpn', 'active_internet', 'active_validated', 'any_wifi',
          'wifi_internet', 'wifi_validated', 'completed')


def parse(output):
    result = {}
    for field in FIELDS:
        match = re.search(r'^INSTRUMENTATION_RESULT: ' + field + r'=(true|false)\s*$', output, re.M)
        if match:
            result[field] = match.group(1) == 'true'
    error = re.search(r'^INSTRUMENTATION_RESULT: error=([A-Za-z0-9_.]+)\s*$', output, re.M)
    if error:
        result['error_type'] = error.group(1)
    result['status'] = 'probe_error' if result.get('error_type') else ('observed' if result.get('completed') else 'probe_incomplete')
    return result


def ready(state):
    return (state.get('status') == 'observed' and state.get('completed') is True
            and all(state.get(k) is True for k in ('wifi_enabled', 'any_wifi', 'wifi_internet')))


def observe(adb, stage):
    output = adb('shell', 'am', 'instrument', '-w',
                 'io.woowtech.matterlab.probe/.NetworkState', check=False, timeout=15)
    result = {'at': time.time(), 'stage': stage, 'identity': 'own_probe_not_vendor_app', **parse(output)}
    result['ready'] = ready(result)
    history = json.loads(OUT.read_text()) if OUT.exists() else {'samples': []}
    history['samples'].append(result)
    OUT.write_text(json.dumps(history, indent=2))
    return result


def enable(adb, stage):
    # This function is used only on the disposable emulator from this workflow.
    if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != '1':
        raise RuntimeError('WiFiSetupRequiresLabEmulator')
    observe(adb, stage + '_before')
    adb('shell', 'svc', 'wifi', 'enable')
    state = {}
    for attempt in range(6):
        time.sleep(2)
        state = observe(adb, stage + '_after_' + str(attempt + 1))
        if ready(state):
            break
    return state
