"""Exercise the real Smart Life UI without supplying a personal account.

Only visible, named controls are selected. No credentials, account creation,
hidden activity launches, fabricated pairing results, or app-data extraction.
"""
from pathlib import Path
import json
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from camera_input import public_control

OUT = Path('artifacts/smartlife-guest')


def adb(*args, check=True, binary=False, include_stderr=False, timeout=90):
    result = subprocess.run(['adb', *args], capture_output=True,
                            text=not binary, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError('adb command failed: ' + args[0])
    if include_stderr:
        if binary:
            raise ValueError('Text diagnostics required')
        return result.stdout + '\n' + result.stderr
    return result.stdout


def focused_window():
    """Read only the focused window's identity and owner; retain no raw dump."""
    output = adb('shell', 'dumpsys', 'window', timeout=15)
    match = re.search(r'^\s*mCurrentFocus=(Window\{[^\n}]+\})\s*$', output, re.M)
    if not match:
        return None
    identity = match.group(1)
    section = re.search(r'^\s*Window #\d+ ' + re.escape(identity) +
                        r':(.*?)(?=^\s*Window #\d+ |\Z)', output, re.M | re.S)
    owner = re.search(r'\bmOwnerUid=\d+[^\n]*\bpackage=([A-Za-z0-9_.]+)',
                      section.group(1)) if section else None
    # Application windows also carry an explicit package/activity component.
    component = re.search(r'\bu\d+ ([A-Za-z0-9_.]+)/', identity)
    package = owner.group(1) if owner else component.group(1) if component else None
    return {'identity': identity, 'package': package} if package else None


def fresh_hierarchy():
    """Use a new own-probe capture with cache refresh and stable window ownership."""
    package = 'io.woowtech.matterlab.probe'
    for attempt in range(1, 4):
        before = focused_window()
        adb('shell', 'run-as', package, 'rm', '-f', 'files/ui-dump.xml')
        result = adb('shell', 'am', 'instrument', '-w', package + '/.UiDump',
                     check=False, timeout=20)
        fields = dict(re.findall(r'^INSTRUMENTATION_RESULT: ([a-z_]+)=([^\r\n]*)', result, re.M))
        if (any(fields.get(key) != value for key, value in
                {'completed': 'true', 'success': 'true', 'status': 'ok', 'cache_cleared': 'true'}.items())
                or not re.search(r'^INSTRUMENTATION_CODE: -1\s*$', result, re.M)):
            raise RuntimeError('FreshUiProbeDidNotComplete')
        xml = adb('shell', 'run-as', package, 'cat', 'files/ui-dump.xml', check=False)
        after = focused_window()
        try:
            root = ET.fromstring(xml)
            if (root.tag != 'hierarchy' or not list(root.iter('node'))
                    or int(root.get('captured-at-elapsed-ms', '0')) <= 0):
                raise ValueError('EmptyOrUndatedHierarchy')
        except (ET.ParseError, ValueError):
            raise RuntimeError('FreshUiHierarchyUnavailable') from None
        root_package = root.find('node').get('package')
        if before and before == after and root_package == before['package']:
            metadata = {'method': 'own_probe_live_accessibility',
                        'instrumentation_finished': True, 'cache_cleared': True,
                        'focus_package': before['package'], 'focus_stable': True,
                        'focus_matches_root': True, 'capture_attempt': attempt}
            for key in ('root_attempts', 'node_count', 'xml_bytes', 'elapsed_ms'):
                if fields.get(key, '').isdigit():
                    metadata[key] = int(fields[key])
            return root, metadata
        if attempt < 3:
            time.sleep(1)
    raise RuntimeError('FreshUiForegroundMismatch: before=' + str((before or {}).get('package'))
                       + ', after=' + str((after or {}).get('package')) + ', root=' + str(root_package))


def capture(index, secret_values=(), screenshot=True):
    name = f'{index:02d}'
    root, method = fresh_hierarchy()
    root, method = dismiss_system_anr(root, method, name)
    capture.last_method = method
    sensitive = False
    for node in root.iter('node'):
        for key in ('text', 'content-desc'):
            value = node.get(key, '')
            if value and (('EditText' in node.get('class', '') and key == 'text') or
                          any(secret and (secret in value or secret in re.sub(r'\D', '', value)) for secret in secret_values)):
                node.set(key, '[redacted input]')
                sensitive = True
    (OUT / (name + '.xml')).write_text(ET.tostring(root, encoding='unicode'))
    if not sensitive and screenshot:
        (OUT / (name + '.png')).write_bytes(adb('exec-out', 'screencap', '-p', binary=True))
    labels = list(dict.fromkeys(
        n.get('text') or n.get('content-desc') for n in root.iter('node')
        if n.get('text') or n.get('content-desc')))
    return root, labels


def choose(root, labels):
    wanted = {s.casefold() for s in labels}
    for node in root.iter('node'):
        if node.get('enabled') != 'true':
            continue
        if any(node.get(key, '').strip().casefold() in wanted
               for key in ('text', 'content-desc')):
            bounds = [int(n) for n in re.findall(r'\d+', node.get('bounds', ''))]
            if len(bounds) == 4 and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
                return node, bounds
    return None


def system_anr_wait_target(root):
    """Select only the Wait button of an Android "isn't responding" dialog.

    The dialog belongs to the system (package android) and is the only window in
    the hierarchy; it carries the framework ids aerr_close and aerr_wait. Waiting
    keeps the app running. Close app is never selected. Anything else, including a
    foreign package, a missing pair of buttons or several candidates, selects nothing.
    """
    nodes = list(root.iter('node'))
    if {n.get('package') for n in nodes if n.get('package')} != {'android'}:
        return None
    close = [n for n in nodes if n.get('resource-id') == 'android:id/aerr_close']
    wait = [n for n in nodes if n.get('resource-id') == 'android:id/aerr_wait'
            and n.get('text', '').strip().casefold() == 'wait'
            and n.get('enabled') == 'true' and n.get('visible-to-user') == 'true']
    if len(close) != 1 or len(wait) != 1:
        return None
    bounds = [int(n) for n in re.findall(r'\d+', wait[0].get('bounds', ''))]
    if len(bounds) == 4 and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
        return wait[0], bounds
    return None


LAB_LAUNCHER_ANR_TITLE = "Pixel Launcher isn't responding"
MAX_ANR_DISMISSALS = 3


def system_anr_target(root):
    """Pick the button that answers an Android "isn't responding" dialog.

    Returns (node, bounds, dialog title) or None. Every app is answered with Wait, so
    nothing under test is ever closed. The one exception is the lab's own Pixel Launcher:
    it is not under test and a hung launcher raises the dialog again after every input,
    so it is answered with Close app (the system restarts it), only when the title matches
    exactly and the Close app button passes the same checks as Wait.
    """
    wait = system_anr_wait_target(root)
    if wait is None:
        return None
    nodes = list(root.iter('node'))
    titles = [n.get('text', '').strip() for n in nodes if n.get('resource-id') == 'android:id/alertTitle']
    title = titles[0] if len(titles) == 1 else ''
    if title == LAB_LAUNCHER_ANR_TITLE:
        close = [n for n in nodes if n.get('resource-id') == 'android:id/aerr_close'
                 and n.get('text', '').strip().casefold() == 'close app'
                 and n.get('enabled') == 'true' and n.get('visible-to-user') == 'true']
        bounds = [int(v) for v in re.findall(r'\d+', close[0].get('bounds', ''))] if len(close) == 1 else []
        if len(bounds) == 4 and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
            return close[0], bounds, title
    return wait[0], wait[1], title


def dismiss_system_anr(root, method, name=None):
    """Answer system not-responding dialogs before a caller looks at the frame.

    A hung launcher can raise the dialog again after any tap, which would hide the app
    behind a frame owned by the system. Each dialog frame is kept as NN-anrK.xml and the
    answers are listed in the returned capture metadata; after MAX_ANR_DISMISSALS answers
    the last frame is returned unchanged.
    """
    handled = []
    while len(handled) < MAX_ANR_DISMISSALS:
        found = system_anr_target(root)
        if found is None:
            break
        node, bounds, title = found
        if name:
            OUT.mkdir(parents=True, exist_ok=True)
            (OUT / f'{name}-anr{len(handled) + 1}.xml').write_text(ET.tostring(root, encoding='unicode'))
        handled.append({'dialog': title, 'button': tap((node, bounds))})
        time.sleep(3)
        root, method = fresh_hierarchy()
    if handled:
        method = {**method, 'system_anr_dismissed': handled}
    return root, method


def tap(target):
    node, (left, top, right, bottom) = target
    adb('shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))
    return node.get('text') or node.get('content-desc')


def submit_generated_setup_code(root, setup_code):
    """Type once, inspect only in memory, and submit from the same visible form."""
    def control(tree, resource, label=None):
        candidates = [n for n in tree.iter('node')
                      if n.get('package') == 'com.tuya.smartlife'
                      and n.get('resource-id') == 'com.tuya.smartlife:id/' + resource
                      and n.get('enabled') == 'true'
                      and n.get('visible-to-user') == 'true'
                      and (label is None or n.get('text') == label)]
        if len(candidates) != 1:
            return None
        node = candidates[0]
        bounds = [int(v) for v in re.findall(r'\d+', node.get('bounds', ''))]
        if len(bounds) != 4 or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
            return None
        return node, bounds

    field = control(root, 'et_input')
    if not field:
        raise RuntimeError('SetupCodeFieldUnavailable')
    tap(field)
    adb('shell', 'input', 'text', setup_code)
    # Back can leave this page if the IME has not opened. Next is visible above
    # the keyboard; do not dismiss it or retype the credential.
    for attempt in range(4):
        populated, _ = fresh_hierarchy()
        title_present = any('setup code of matter device' in n.get('text', '').casefold()
                            and n.get('package') == 'com.tuya.smartlife'
                            for n in populated.iter('node'))
        entered = control(populated, 'et_input')
        if not title_present or not entered:
            raise RuntimeError('SetupCodeFormUnavailableAfterInput')
        if re.sub(r'\D', '', entered[0].get('text', '')) == setup_code:
            next_button = control(populated, 'btn_next', 'Next')
            if next_button:
                tap(next_button)
                return True
        if attempt < 3:
            time.sleep(.5)
    raise RuntimeError('SetupCodeInputOrNextNotReady')


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {'app': 'com.tuya.smartlife', 'mode': 'guest_only',
              'personal_account_login': 'not_run', 'guest_home_observed': False,
              'matter_pairing': 'not_run', 'ha_control': 'not_run',
              'reverse_sync': 'not_run', 'steps': [], 'status': 'running'}
    guest_requested = False
    add_requested = False
    matter_requested = False
    menu_requested = False
    scan_requested = False
    pairing_path = Path('runtime/matter/pairing.json')
    setup_code = json.loads(pairing_path.read_text())['manual_code'] if pairing_path.exists() else None
    qr_mode = os.environ.get('SMARTLIFE_PAIRING_METHOD') in ('qr', 'qr_then_android_control', 'qr_guest_dns_relay')
    camera_control = public_control()
    if camera_control:
        metadata = json.loads(Path('artifacts/qr-camera.json').read_text())
        if not metadata.get('public_camera_control') or setup_code:
            raise ValueError('Public camera screenshots require a public fixture and no Matter node')
        report['experiment'] = 'public_camera_control_only_not_a_pairing_attempt'
    secrets = [setup_code] if setup_code else []
    if qr_mode and pairing_path.exists():
        secrets.append(json.loads(pairing_path.read_text())['qr_code'])
    report['pairing_method'] = 'real_camera_qr' if qr_mode else 'manual_code'
    if setup_code and not re.fullmatch(r'\d{11}|\d{21}', setup_code):
        raise ValueError('Unexpected generated Matter setup-code format')
    code_submitted = False
    permission_rows_selected = set()
    wifi_settings_requested = False
    unchanged = 0
    previous = None
    previous_action = None
    repeated_action = 0
    try:
        for index in range(40 if setup_code else 20):
            # Camera preview contains a real pairing credential, so no screenshots
            # are retained after entering Scan in QR mode (including overlays).
            root, labels = capture(index, secrets, screenshot=camera_control or not (qr_mode and scan_requested))
            packages = sorted({n.get('package') for n in root.iter('node') if n.get('package')})
            step = {'capture': f'{index:02d}', 'labels': labels, 'packages': packages,
                    'hierarchy_capture': capture.last_method}
            report['steps'].append(step)
            if 'com.tuya.smartlife' in packages:
                report['app_ui_observed'] = True
            folded = {s.casefold() for s in labels}
            if any('unable to use the current network' in s for s in folded):
                report['status'] = 'vendor_network_unavailable_before_pairing' if not code_submitted else 'vendor_network_unavailable_after_submission'
                step['action'] = 'stop_visible_vendor_network_error_without_input'
                if os.environ.get('SMARTLIFE_ENTITY_BATCH') == 'true':
                    from android_internet_probe import run as observe_internet
                    report['internet_diagnostic'] = observe_internet('vendor_network_error')
                break
            if wifi_settings_requested and 'com.android.settings' in packages:
                if any(any(text in label.casefold() for text in ('stay connected', 'has no internet', 'use this network')) for label in labels):
                    report['status'] = 'wifi_no_internet_dialog_requires_review'
                    break
                from wifi_preflight import observe as observe_wifi, ready as wifi_ready
                wifi = observe_wifi(adb, 'visible_wifi_settings')
                if wifi_ready(wifi) and any('wi-fi' in label.casefold() or label.casefold() == 'internet' for label in labels):
                    step['action'] = 'return_from_wifi_settings_after_observed_connection'
                    wifi_settings_requested = False
                    adb('shell', 'input', 'keyevent', '4')
                    time.sleep(3)
                    continue
                report['status'] = 'wifi_settings_connection_requires_review'
                break
            if qr_mode and scan_requested and "scan the device's qr code" in folded:
                report['nondevice_qr_prompt_observed'] = True
                report['status'] = ('public_fixture_device_qr_prompt_observed' if camera_control
                                    else 'real_qr_device_prompt_requires_review')
                if not camera_control:
                    report['matter_pairing'] = 'real_qr_device_prompt_not_confirmed'
                break
            if (qr_mode and scan_requested and not report.get('camera_preview_matches_expected_payload') and
                    report.get('camera_preview_attempts', 0) < 3 and
                    any('Align the QR code/barcode' in label for label in labels)):
                report['camera_preview_attempts'] = report.get('camera_preview_attempts', 0) + 1
                try:
                    from camera_probe import inspect
                    preview = inspect(adb)
                    report['camera_preview_matches_expected_payload'] = preview.get('matches_expected_payload', False)
                except Exception as exc:
                    report.setdefault('camera_diagnostic_errors', []).append(type(exc).__name__)
                report['camera_preview_checked'] = True
            if qr_mode and not camera_control and scan_requested and not code_submitted and any('Searching for devices' in label for label in labels):
                code_submitted = True
                report['qr_scan_search_observed'] = True
                report['matter_pairing'] = 'real_camera_qr_search_observed_not_confirmed'
            if guest_requested and ('add device' in folded or 'no devices' in folded or {'home', 'smart', 'me'}.issubset(folded)):
                report['guest_home_observed'] = True
            if any('HMS Core' in label for label in labels):
                report['hms_core_warning_observed'] = True
            if not qr_mode and scan_requested and any('EditText' in n.get('class', '') for n in root.iter('node')) and any('setup code' in label.casefold() for label in labels):
                report['matter_code_entry_observed'] = True
                if not setup_code:
                    report['status'] = 'matter_setup_code_required'
                    break
                if not code_submitted:
                    report['setup_code_input_matches_generated'] = submit_generated_setup_code(root, setup_code)
                    code_submitted = True
                    report['matter_pairing'] = 'real_setup_code_submitted_not_confirmed'
                    step['action'] = 'submit_generated_lab_setup_code'
                    time.sleep(5)
                    continue
            pairing_active = code_submitted or (qr_mode and scan_requested)
            if pairing_active:
                from smartlife_control import pairing_failure
                failure = pairing_failure(labels)
                if failure:
                    report.update(failure)
                    report['status'] = 'pairing_failed'
                    step['action'] = 'stop_visible_pairing_failure_without_input'
                    break
            if pairing_active and setup_code:
                if any('Searching for devices' in label for label in labels) and not report.get('discovery_diagnostics_collected'):
                    from smartlife_diagnostics import discovery
                    discovery(adb)
                    report['discovery_diagnostics_collected'] = True
                from matter_stack import snapshot
                report['matter_snapshot'] = snapshot()
                if report['matter_snapshot']['fabric_count'] > 0:
                    report['matter_pairing'] = 'fabric_observed_after_app_submission'
                    report['status'] = 'fabric_observed_continuing_app_ui'
                    from smartlife_control import run as continue_app
                    continue_app(report, index + 1, secrets, capture, choose, tap, adb)
                    report['status'] = report['post_fabric']['status']
                    break
            if add_requested and any('matter' in s.casefold() for s in labels):
                report['matter_option_observed'] = True
            # Stop on account forms; this public job never handles passwords/OTP.
            if guest_requested and any('password' in s.casefold() for s in labels) and not choose(root, ['Try as Guest', 'Try now']):
                report['status'] = 'account_login_required'
                break
            target = choose(root, ['Agree', 'Agree and Continue', 'Accept',
                                   'While using the app', 'Only this time', 'Allow',
                                   'Continue', 'Got it', 'OK'])
            if not target and pairing_active:
                target = choose(root, ['Next', 'Done', 'Add Anyway', 'Add anyway'])
                if target and target[0].get('text', '').casefold() == 'add anyway':
                    report['development_attestation_warning_accepted'] = True
            if not target and pairing_active and any('Grant the following permissions' in label for label in labels):
                for label in ['Turn on Bluetooth', 'Location', 'Turn on Wi-Fi']:
                    if label not in permission_rows_selected:
                        target = choose(root, [label])
                        if target:
                            permission_rows_selected.add(label)
                            if label == 'Turn on Wi-Fi':
                                from wifi_preflight import enable as enable_lab_wifi
                                report['wifi_gate_observed'] = True
                                report['wifi_gate_probe'] = enable_lab_wifi(adb, 'app_wifi_gate')
                                # Re-read after setup before tapping a potentially stale row.
                                current, _ = fresh_hierarchy()
                                target = choose(current, ['Turn on Wi-Fi'])
                                wifi_settings_requested = bool(target)
                            break
            if not target and guest_requested:
                target = choose(root, ['Continue as Guest'])
            if not target and not guest_requested:
                target = choose(root, ['Try as Guest', 'Try now', 'Guest mode', 'Continue as Guest'])
                if target:
                    guest_requested = True
                    report['guest_requested'] = True
            if not target and guest_requested and not add_requested:
                if menu_requested and not scan_requested:
                    target = choose(root, ['Scan', 'Scan QR Code', 'Scan to Add'])
                    if target:
                        scan_requested = True
                        report['scan_requested'] = True
                if not target and not scan_requested:
                    target = choose(root, ['Add Device', 'Add device'])
                    if target:
                        add_requested = True
                        report['add_device_requested'] = True
            if not target and report['guest_home_observed'] and not menu_requested:
                target = choose(root, ['More manipulate menu'])
                if target:
                    menu_requested = True
                    report['home_plus_menu_requested'] = True
            if not target and scan_requested and not qr_mode:
                target = choose(root, ['Enter Setup Code', 'Enter Setup Code of Matter Device', 'Enter Code', 'Input setup code'])
            if not target and add_requested and not matter_requested:
                target = choose(root, ['Matter', 'Matter Device', 'Matter devices'])
                if target:
                    matter_requested = True
                    report['matter_option_selected'] = True
            if target:
                step['action'] = 'tap_visible_label'
                signature = (tuple(labels), target[0].get('text') or target[0].get('content-desc'))
                repeated_action = repeated_action + 1 if signature == previous_action else 1
                previous_action = signature
                if repeated_action > 3:
                    step['action'] = 'stop_repeated_ineffective_control'
                    report['status'] = 'repeated_visible_control_requires_review'
                    break
                step['target'] = tap(target)
                unchanged = 0
            else:
                unchanged = unchanged + 1 if labels == previous else 0
                if unchanged >= (12 if code_submitted or (qr_mode and scan_requested) else 2):
                    report['status'] = 'ui_checkpoint_requires_review'
                    break
            previous = labels
            time.sleep(4)
        else:
            report['status'] = 'bounded_ui_walk_completed'
    except Exception as exc:
        report['status'] = 'ui_probe_error'
        report['error'] = type(exc).__name__ + ': ' + str(exc)
    finally:
        dismissed = sum(len((step.get('hierarchy_capture') or {}).get('system_anr_dismissed', []))
                        for step in report['steps'])
        if dismissed:
            report['system_anr_dismissals'] = dismissed
        report['acceptance'] = ('APP_CHECKS_PASSED_PENDING_FINAL_ACCEPTANCE' if
                                report.get('app_pairing_confirmed') and report['ha_control'] == 'PASS'
                                and report['reverse_sync'] == 'PASS' else
                                'NOT_ACCEPTED: App completion and bidirectional control not all verified')
        (OUT / 'report.json').write_text(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
