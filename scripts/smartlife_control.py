"""Continue the actual vendor UI after a fabric appears; require visible evidence.

Only the single disposable WOOW Lab Light is eligible for control. Unknown
panels stop for review; no vendor internals or independent controller are used.
"""
from pathlib import Path
import re
import time
from matter_stack import snapshot, request, ROOT

APP = 'com.tuya.smartlife'
NAME = 'WOOW Lab Light'


def pairing_failure(labels):
    error = next((s for s in labels if re.fullmatch(r'Error \d+', s)), None)
    if error:
        return {'app_error_code': error.split()[-1], 'matter_pairing': 'failed_app_error_' + error.split()[-1]}
    if any(s.strip().casefold() == 'failed to add the device' for s in labels):
        return {'matter_pairing': 'failed_app_pairing_reason_unknown'}
    return None


def safe_failure_picture(root, labels, packages, meta):
    """Preserve an identified terminal failure, never setup/camera/account screens."""
    return (bool(pairing_failure(labels)) and set(packages) == {APP}
            and meta.get('focus_package') == APP and meta.get('focus_stable') is True
            and not any(any(s in label.casefold() for s in ('[redacted', 'qr', 'scan', 'password')) for label in labels)
            and not any(any(c in n.get('class', '') for c in ('EditText', 'SurfaceView', 'TextureView')) for n in root.iter('node')))


def identified_panel_loading(root, labels):
    """Observed empty/native loading destinations; this authorizes observation only."""
    return not labels or any(n.get('package') == APP and n.get('resource-id') in {
        APP + ':id/panel_status_layout', APP + ':id/panel_loading_back'} for n in root.iter('node'))


def visible_switch(root, device_name=NAME):
    """An unambiguous native switch on the identified device's panel only."""
    labels = {n.get('text') or n.get('content-desc') for n in root.iter('node')}
    if device_name not in labels or {'Home', 'Smart', 'Me'}.issubset(labels):
        return None
    switches = [n for n in root.iter('node') if n.get('package') == APP
                and n.get('class', '').rsplit('.', 1)[-1] in ('Switch', 'SwitchCompat')
                and n.get('enabled') == 'true' and n.get('clickable') == 'true'
                and n.get('checkable') == 'true' and n.get('checked') in ('true', 'false')]
    if len(switches) != 1:
        return None
    node = switches[0]
    meaning = ' '.join(node.get(k, '') for k in ('text', 'content-desc', 'resource-id')).casefold()
    if not re.search(r'\bpower\b|(?:^|[_/])power(?:$|_)', meaning):
        return None
    bounds = [int(x) for x in re.findall(r'\d+', node.get('bounds', ''))]
    if len(bounds) != 4 or bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
        return None
    return (node, bounds), 'on' if node.get('checked') == 'true' else 'off'



def completed_device(root, state):
    """One complete success card from this empty guest session (run24 structure)."""
    def find(scope, suffix):
        return [n for n in scope.iter('node') if n.get('package') == APP
                and n.get('resource-id') == APP + ':id/' + suffix]
    def text_is(scope, suffix, value):
        return [n.get('text', '') for n in find(scope, suffix)] == [value]
    lists = find(root, 'rvDeviceList')
    names = find(root, 'tv_name')
    done = find(root, 'btnDone')
    if (len(lists) != 1 or len(names) != 1 or len(done) != 1
            or not text_is(root, 'toolbar_title', 'Add Device')
            or not text_is(lists[0], 'tvContent', '1 device(s) added successfully')
            or done[0].get('text') != 'Done' or done[0].get('class') != 'android.widget.Button'
            or done[0].get('enabled') != 'true' or done[0].get('clickable') != 'true'
            or state.get('fabric_count') != 1 or state.get('commissioned') is not True):
        return None
    name = names[0]
    parents = {c: p for p in root.iter() for c in p}
    parent = parents.get(name)
    card = parents.get(parent)
    value = name.get('text', '')
    if (name not in list(lists[0].iter('node')) or not value or len(value) > 64
            or '[redacted' in value or parent is None or card is None
            or not text_is(parent, 'tv_message', 'Added successfully')
            or len(find(card, 'successView')) != 1):
        return None
    return value


def run(report, start_index, secrets, capture, choose, tap, adb):
    report['post_fabric'] = {'source': 'actual_smartlife_ui', 'checks': [],
                             'status': 'waiting_app_completion'}
    result = report['post_fabric']
    index = start_index
    panel_deadline = None

    def frame():
        nonlocal index
        root, labels = capture(index, secrets, screenshot=False)
        packages = sorted({n.get('package') for n in root.iter('node') if n.get('package')})
        step = {'capture': f'{index:02d}', 'labels': labels, 'packages': packages,
                'hierarchy_capture': capture.last_method, 'phase': 'after_app_fabric',
                'matter_snapshot': snapshot()}
        report['steps'].append(step)
        report['matter_snapshot'] = step['matter_snapshot']
        index += 1
        failure = pairing_failure(labels)
        if failure:
            report.update(failure)
            if safe_failure_picture(root, labels, packages, step['hierarchy_capture']):
                (Path('artifacts/smartlife-guest') / (step['capture'] + '.png')).write_bytes(adb('exec-out', 'screencap', '-p', binary=True))
                step['screen_image'] = step['capture'] + '.png'
            step['action'] = 'stop_visible_pairing_failure_without_input'
            result['status'] = 'app_error_after_fabric' if 'app_error_code' in failure else 'app_pairing_failed_after_fabric'
            raise RuntimeError('VisibleAppPairingFailureAfterFabric')
        if any('password' in s.casefold() for s in labels):
            result['status'] = 'account_login_required'
            raise RuntimeError('VisibleAccountForm')
        # No power operation behind an unknown dialog or another application's UI.
        if APP not in packages or any(s.casefold() in ('cancel', 'retry', 'try again', 'log in', 'sign up') for s in labels):
            result['status'] = 'foreground_or_dialog_requires_review'
            raise RuntimeError('UnexpectedForegroundOrDialog')
        # Retain pictures only of an identified device power panel, never scanner,
        # setup input or QR/share screens. Images are reviewed before publication.
        unsafe = any('[redacted' in label or 'qr' in label.casefold() or 'scan' in label.casefold() for label in labels)
        unsafe = unsafe or any(any(c in n.get('class', '') for c in ('EditText', 'SurfaceView', 'TextureView')) for n in root.iter('node'))
        safe_panel = report.get('app_completion_ui_observed') and result.get('device_name') in labels
        safe_completion = bool(completed_device(root, step['matter_snapshot']))
        miniapp_panel = report.get('app_completion_ui_observed') and any(n.get('resource-id') == APP + ':id/miniapp_container' for n in root.iter('node'))
        if (safe_panel or safe_completion or miniapp_panel) and not unsafe:
            (Path('artifacts/smartlife-guest') / (step['capture'] + '.png')).write_bytes(adb('exec-out', 'screencap', '-p', binary=True))
            step['screen_image'] = step['capture'] + '.png'
        return root, labels, step

    deadline = time.monotonic() + 180
    last_action = None
    action_repeats = 0
    while time.monotonic() < deadline and index < start_index + 30:
        root, labels, step = frame()
        folded = {s.strip().casefold() for s in labels}
        if APP not in step['packages']:
            result['status'] = 'unexpected_foreground_requires_review'
            return
        error = next((s for s in labels if re.fullmatch(r'Error \d+', s)), None)
        if error:
            report['app_error_code'] = error.split()[-1]
            report['matter_pairing'] = 'failed_app_error_' + report['app_error_code']
            result['status'] = 'app_error_after_fabric'
            return
        if any('password' in s.casefold() for s in labels) or {'log in', 'sign up'}.issubset(folded):
            result['status'] = 'account_login_required'
            return
        state = step['matter_snapshot']
        added_name = completed_device(root, state)
        if added_name:
            result['device_name'] = added_name
            result['identity_source'] = 'single_success_card_for_actual_lab_setup_in_empty_guest'
            result['completion_capture'] = step['capture']
            report['app_completion_ui_observed'] = True
            report['app_pairing_confirmed'] = True
            report['matter_pairing'] = 'app_success_card_and_commissioned_node_observed'
        device_name = result.get('device_name', NAME)
        named = device_name in labels
        home = {'home', 'smart', 'me'}.issubset(folded)
        completion = any(s in folded for s in ('added successfully', 'device added successfully', 'successfully added'))
        state = step['matter_snapshot']
        if named and (home or completion) and state['fabric_count'] > 0 and state['commissioned'] is True:
            report['app_completion_ui_observed'] = True
            report['matter_pairing'] = 'app_completion_and_commissioned_node_observed'
            result['completion_capture'] = step['capture']
        miniapp = any(n.get('resource-id') == APP + ':id/miniapp_container' for n in root.iter('node'))
        if (report.get('app_completion_ui_observed') and not home and not completion
                and identified_panel_loading(root, labels)):
            if panel_deadline is None:
                panel_deadline = time.monotonic() + 90
            step['action'] = 'observe_identified_panel_loading_only'
            if time.monotonic() < panel_deadline:
                time.sleep(4)
                continue
            result['status'] = 'native_panel_not_identified_within_90s'
            return
        from entity_profiles import selected as selected_profile
        if (selected_profile() and report.get('app_completion_ui_observed')
                and named and not home and not completion):
            from smartlife_type_control import run as run_type_control
            run_type_control(report, result, frame, adb)
            return
        if report.get('app_completion_ui_observed') and named and not home:
            control = visible_switch(root, result.get('device_name', NAME))
            if control:
                report['app_pairing_confirmed'] = True
                result['panel_capture'] = step['capture']
                result['status'] = 'native_power_switch_observed'
                break
            if not completion and not miniapp:
                result['status'] = 'device_panel_requires_review'
                return
        # The observed run25 transition was an empty miniapp WebView six seconds
        # after Done. Let that identified destination load; never tap empty content.
        miniapp = any(n.get('resource-id') == APP + ':id/miniapp_container' for n in root.iter('node'))
        if miniapp and named and report.get('app_pairing_confirmed') and step.get('screen_image'):
            from smartlife_visual import locate_power
            raw_image = (Path('artifacts/smartlife-guest') / step['screen_image']).read_bytes()
            if locate_power(raw_image):
                from smartlife_visual_control import run as run_visual_control
                run_visual_control(report, result, frame, adb)
                return
        if miniapp and report.get('app_completion_ui_observed'):
            if panel_deadline is None:
                panel_deadline = time.monotonic() + 90
            step['action'] = 'observe_miniapp_loading_only'
            if time.monotonic() < panel_deadline:
                time.sleep(4)
                continue
            result['status'] = 'miniapp_panel_not_identified_within_90s'
            return
        target = None
        if named and home:
            target = choose(root, [device_name])
        elif added_name and completion:
            target = choose(root, ['Done'])
            if target and target[0].get('resource-id') != APP + ':id/btnDone':
                target = None
        elif not any('Linking device' in s or 'Searching for devices' in s for s in labels):
            result['status'] = 'unknown_post_fabric_ui_requires_review'
            return
        if target:
            signature = (tuple(labels), target[0].get('text') or target[0].get('content-desc'))
            action_repeats = action_repeats + 1 if signature == last_action else 1
            last_action = signature
            if action_repeats > 2:
                result['status'] = 'repeated_completion_control_requires_review'
                return
            step['action'] = 'tap_visible_label'
            step['target'] = tap(target)
        time.sleep(4)
    else:
        result['status'] = 'app_completion_not_confirmed_within_bound'
        return

    def check(name, passed, **evidence):
        result['checks'].append({'name': name, 'status': 'PASS' if passed else 'FAIL', **evidence})
        if not passed:
            raise RuntimeError('SmartLifeControlCheckFailed:' + name)

    check('baseline_ha_and_app_off', state['ha_state'] == 'off' and control[1] == 'off',
          snapshot=state, ui_capture=step['capture'], app_state=control[1])
    # Until both App transitions complete, HA is read-only.
    for expected in ('on', 'off'):
        root, labels, step = frame()
        control = visible_switch(root, result.get('device_name', NAME))
        opposite = 'off' if expected == 'on' else 'on'
        check('app_' + expected + '_precondition', bool(control) and control[1] == opposite
              and step['matter_snapshot']['ha_state'] == opposite, ui_capture=step['capture'])
        step['action'] = 'tap_identified_device_native_switch'
        step['target'] = tap(control[0]) or 'single native Power switch on identified lab device panel'
        until = time.monotonic() + 30
        after = snapshot()
        stable = 0
        while time.monotonic() < until:
            stable = stable + 1 if after['ha_state'] == expected else 0
            if stable >= 2:
                break
            time.sleep(1); after = snapshot()
        root, labels, observed = frame()
        current = visible_switch(root, result.get('device_name', NAME))
        check('app_' + expected + '_updates_ha', stable >= 2 and after['ha_state'] == expected
              and observed['matter_snapshot']['ha_state'] == expected,
              before=step['matter_snapshot'], after=after, action_capture=step['capture'],
              observed_capture=observed['capture'])
        check('app_' + expected + '_state_visible', bool(current) and current[1] == expected,
              ui_capture=observed['capture'], app_state=current[1] if current else None)
    report['ha_control'] = 'PASS'
    token = (ROOT / 'ha-token').read_text().strip()
    for expected in ('on', 'off'):
        root, labels, before = frame()
        current = visible_switch(root, result.get('device_name', NAME))
        opposite = 'off' if expected == 'on' else 'on'
        check('ha_' + expected + '_precondition', bool(current) and current[1] == opposite
              and before['matter_snapshot']['ha_state'] == opposite, ui_capture=before['capture'])
        request('http://127.0.0.1:18123/api/services/light/turn_' + expected,
                {'entity_id': 'light.matter_lab'}, token=token)
        until = time.monotonic() + 30
        stable = 0
        while True:
            root, labels, observed = frame()
            current = visible_switch(root, result.get('device_name', NAME))
            matched = bool(current) and current[1] == expected and observed['matter_snapshot']['ha_state'] == expected
            stable = stable + 1 if matched else 0
            if stable >= 2 or time.monotonic() >= until:
                break
            time.sleep(2)
        check('ha_' + expected + '_updates_app', matched and stable >= 2, before=before['matter_snapshot'],
              after=observed['matter_snapshot'], ui_capture=observed['capture'],
              app_state=current[1] if current else None, app_input_during_wait=False)
    report['reverse_sync'] = 'PASS'
    result['status'] = 'bidirectional_control_passed'
