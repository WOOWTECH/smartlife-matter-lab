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


def ready(state, *, require_validated=False):
    # Transport selection only; Internet validation remains a separate observation.
    transport = (state.get('status') == 'observed' and state.get('completed') is True and state.get('active_cellular') is False
                 and all(state.get(k) is True for k in ('wifi_enabled', 'any_wifi', 'wifi_internet', 'active_wifi')))
    return transport and (not require_validated or all(state.get(k) is True for k in
                             ('active_internet', 'active_validated', 'wifi_validated')))


def observe(adb, stage, *, require_validated=False):
    output = adb('shell', 'am', 'instrument', '-w',
                 'io.woowtech.matterlab.probe/.NetworkState', check=False, timeout=15)
    result = {'at': time.time(), 'stage': stage, 'identity': 'own_probe_not_vendor_app', **parse(output)}
    result['internet_validation_required'] = require_validated
    result['ready'] = ready(result, require_validated=require_validated)
    mobile = adb('shell', 'settings', 'get', 'global', 'mobile_data', check=False, timeout=15).strip()
    result['mobile_data_setting'] = mobile if mobile in ('0', '1') else 'unknown'
    history = json.loads(OUT.read_text()) if OUT.exists() else {'samples': []}
    history['samples'].append(result)
    OUT.write_text(json.dumps(history, indent=2))
    return result


def wait_ready(adb, stage, *, require_validated=False):
    """Read-only stability check; an in-flight observe may take up to 30s.

    At most twelve samples with a 45s observation deadline. A late sample is
    retained but cannot pass, even if it is the second consecutive ready sample.
    """
    state = {}
    stable = 0
    deadline = time.monotonic() + 45
    for attempt in range(12):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(2, remaining))
        if time.monotonic() >= deadline:
            break
        state = observe(adb, stage + '_after_' + str(attempt + 1), require_validated=require_validated)
        stable = stable + 1 if ready(state, require_validated=require_validated) else 0
        if stable >= 2 or time.monotonic() >= deadline:
            break
    state['latest_sample_ready'] = ready(state, require_validated=require_validated)
    state['consecutive_ready_samples'] = stable
    state['deadline_reached'] = time.monotonic() >= deadline
    state['ready'] = stable >= 2 and not state['deadline_reached']
    return state


def enable(adb, stage, *, require_validated=False):
    # This function is used only on the disposable emulator from this workflow.
    if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != '1':
        raise RuntimeError('WiFiSetupRequiresLabEmulator')
    observe(adb, stage + '_before')
    # Run28 selected validated virtual cellular data while Wi-Fi was unvalidated.
    # Change only this disposable emulator; do not alter Internet-validation results.
    adb('shell', 'svc', 'data', 'disable', timeout=15)
    adb('shell', 'svc', 'wifi', 'enable', timeout=15)
    return wait_ready(adb, stage, require_validated=require_validated)
