"""Exercise the real Smart Life UI without supplying a personal account.

Only visible, named controls are selected. No credentials, account creation,
hidden activity launches, fabricated pairing results, or app-data extraction.
"""
from pathlib import Path
import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET

OUT = Path('artifacts/smartlife-guest')


def adb(*args, check=True, binary=False):
    result = subprocess.run(['adb', *args], capture_output=True,
                            text=not binary, timeout=90)
    if check and result.returncode:
        raise RuntimeError('adb command failed: ' + args[0])
    return result.stdout


def capture(index):
    name = f'{index:02d}'
    adb('shell', 'uiautomator', 'dump', '/sdcard/guest-window.xml')
    xml = adb('shell', 'cat', '/sdcard/guest-window.xml')
    (OUT / (name + '.xml')).write_text(xml)
    (OUT / (name + '.png')).write_bytes(adb('exec-out', 'screencap', '-p', binary=True))
    root = ET.fromstring(xml)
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


def tap(target):
    node, (left, top, right, bottom) = target
    adb('shell', 'input', 'tap', str((left + right) // 2), str((top + bottom) // 2))
    return node.get('text') or node.get('content-desc')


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
    unchanged = 0
    previous = None
    try:
        for index in range(20):
            root, labels = capture(index)
            packages = sorted({n.get('package') for n in root.iter('node') if n.get('package')})
            step = {'capture': f'{index:02d}', 'labels': labels, 'packages': packages}
            report['steps'].append(step)
            if 'com.tuya.smartlife' in packages:
                report['app_ui_observed'] = True
            folded = {s.casefold() for s in labels}
            if guest_requested and ('add device' in folded or 'no devices' in folded or {'home', 'smart', 'me'}.issubset(folded)):
                report['guest_home_observed'] = True
            if any('HMS Core' in label for label in labels):
                report['hms_core_warning_observed'] = True
            if scan_requested and any('EditText' in n.get('class', '') for n in root.iter('node')) and any('setup code' in label.casefold() for label in labels):
                report['matter_code_entry_observed'] = True
                report['status'] = 'matter_setup_code_required'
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
            if not target and scan_requested:
                target = choose(root, ['Enter Setup Code', 'Enter Setup Code of Matter Device', 'Enter Code', 'Input setup code'])
            if not target and add_requested and not matter_requested:
                target = choose(root, ['Matter', 'Matter Device', 'Matter devices'])
                if target:
                    matter_requested = True
                    report['matter_option_selected'] = True
            if target:
                step['action'] = 'tap_visible_label'
                step['target'] = tap(target)
                unchanged = 0
            else:
                unchanged = unchanged + 1 if labels == previous else 0
                if unchanged >= 2:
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
        report['acceptance'] = 'NOT_ACCEPTED: no Smart Life Matter pairing or HA control evidence'
        (OUT / 'report.json').write_text(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
