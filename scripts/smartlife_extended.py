"""Owned-emulator persistence and conflicting-command convergence experiments."""
from pathlib import Path
import time
from matter_stack import ROOT, request, snapshot
from smartlife_panel_state import reviewed_state

APP = 'com.tuya.smartlife'


def run(report, result, observe, frame, adb, stable_ha):
    suite = {'source': 'actual_smartlife_ui', 'checks': [], 'persistence': [],
             'interleaving': [], 'status': 'running', 'pairing_actions': 0}
    result['extended_suite'] = suite

    def panel():
        root, labels, step, button = observe()
        state = reviewed_state((Path('artifacts/smartlife-guest') / step['screen_image']).read_bytes())
        step['reviewed_panel'] = state
        if state['state'] is None:
            raise RuntimeError('ExtendedPanelPixelsRequireReview')
        return root, labels, step, button, state['state']

    def click(step, button, phase):
        if button is None:
            raise RuntimeError('ExtendedPowerGlyphNotObserved')
        left, top, right, bottom = button['bounds']
        point = [(left + right) // 2, (top + bottom) // 2]
        step.update(action='tap_reviewed_power_' + phase, tap_point=point)
        adb('shell', 'input', 'tap', str(point[0]), str(point[1]))

    def causal_cycle(phase):
        operations = []
        for expected in ('on', 'off'):
            _, _, before, button, visible = panel()
            opposite = 'off' if expected == 'on' else 'on'
            if before['matter_snapshot']['ha_state'] != opposite or visible != opposite:
                raise RuntimeError('ExtendedCyclePreconditionFailed')
            op = {'phase': phase, 'expected': expected, 'before_capture': before['capture'],
                  'before_snapshot': before['matter_snapshot'], 'ha_api_write': False,
                  'tap_at': time.time()}
            operations.append(op)
            click(before, button, phase)
            op['ha_observations'] = stable_ha(expected)
            time.sleep(3)
            _, _, after, _, visible = panel()
            op.update(after_capture=after['capture'], after_snapshot=after['matter_snapshot'], app_state=visible)
            if visible != expected or after['matter_snapshot']['ha_state'] != expected:
                raise RuntimeError('ExtendedCycleStateMismatch')
            op['status'] = 'PASS'
        return operations

    try:
        if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != '1':
            raise RuntimeError('ExtendedSuiteRequiresDisposableEmulator')
        # Only the current App process is stopped; its data and fabric are kept.
        old_pid = adb('shell', 'pidof', APP, check=False).strip()
        if not old_pid:
            raise RuntimeError('ExtendedAppProcessNotObserved')
        adb('shell', 'am', 'force-stop', APP)
        if adb('shell', 'pidof', APP, check=False).strip():
            raise RuntimeError('ExtendedAppDidNotStop')
        restart = {'kind': 'app_relaunch', 'data_cleared': False, 'pairing_actions': 0,
                   'old_pid': old_pid, 'operations': [], 'status': 'running'}
        suite['persistence'].append(restart)
        adb('shell', 'monkey', '-p', APP, '-c', 'android.intent.category.LAUNCHER', '1')
        time.sleep(10)
        from smartlife_guest import choose, tap
        selected = False
        intro_skipped = False
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            root, labels, step = frame()
            if any(n.get('resource-id') == APP + ':id/miniapp_container' for n in root.iter('node')):
                if result['device_name'] in labels:
                    break
            elif {'Skip', 'Your AI Assistant for Living'}.issubset(set(labels)):
                skips = [n for n in root.iter('node') if n.get('text') == 'Skip']
                subtitles = [n for n in root.iter('node')
                             if n.get('resource-id') == APP + ':id/tv_subTitle'
                             and n.get('text') == 'Your AI Assistant for Living']
                target = choose(root, ['Skip'])
                if (step['packages'] != [APP] or intro_skipped or len(skips) != 1 or len(subtitles) != 1 or target is None
                        or target[0] is not skips[0]
                        or target[0].get('resource-id') != APP + ':id/tv_skip'
                        or target[0].get('clickable') != 'true'
                        or target[0].get('visible-to-user') != 'true'
                        or target[0].get('class') != 'android.widget.TextView'
                        or any('EditText' in n.get('class', '') for n in root.iter('node'))):
                    raise RuntimeError('ExtendedRelaunchIntroRequiresReview')
                step.update(action='skip_observed_startup_ai_intro', target=tap(target))
                restart['intro_skip_capture'] = step['capture']
                intro_skipped = True
            elif {'home', 'smart', 'me'}.issubset({label.casefold() for label in labels}):
                targets = [n for n in root.iter('node') if (n.get('text') or n.get('content-desc')) == result['device_name']]
                target = choose(root, [result['device_name']])
                if len(targets) != 1 or target is None or selected:
                    raise RuntimeError('ExtendedRelaunchDeviceCardAmbiguous')
                step.update(action='open_existing_visible_device_card', target=tap(target))
                selected = True
            else:
                raise RuntimeError('ExtendedRelaunchUnknownUI')
            time.sleep(3)
        else:
            raise RuntimeError('ExtendedRelaunchPanelTimeout')
        new_pid = adb('shell', 'pidof', APP, check=False).strip()
        if not new_pid or new_pid == old_pid:
            raise RuntimeError('ExtendedAppNewProcessNotObserved')
        restart['new_pid'] = new_pid
        restart['operations'] = causal_cycle('after_app_relaunch')
        restart['status'] = 'PASS'

        from smartlife_hub_restart import restart_owned_hub
        restart = {'kind': 'hub_restart_keep_data', 'operations': [], 'status': 'running'}
        suite['persistence'].append(restart)
        restart['restart'] = restart_owned_hub()
        time.sleep(5)
        restart['operations'] = causal_cycle('after_hub_restart')
        restart['status'] = 'PASS'
        suite['checks'].append({'name': 'SL-04', 'status': 'PASS'})

        token = (ROOT / 'ha-token').read_text().strip()
        # Both orders carry conflicting intents. We assert eventual agreement,
        # not a guessed winner across two independent transport queues.
        for trial, order in enumerate(('app_then_ha', 'ha_then_app') * 3, 1):
            state = snapshot()
            if state['ha_state'] != 'off':
                request('http://127.0.0.1:18123/api/services/light/turn_off',
                        {'entity_id': 'light.matter_lab'}, token=token)
                stable_ha('off')
                time.sleep(3)
            _, _, before, button, visible = panel()
            if visible != 'off' or before['matter_snapshot']['ha_state'] != 'off' or button is None:
                raise RuntimeError('InterleavingBaselineNotOff')
            op = {'trial': trial, 'order': order, 'before_capture': before['capture'],
                  'app_intent': 'on', 'ha_intent': 'off', 'spacing_seconds': 0.15,
                  'observations': [], 'status': 'running', 'winner_requirement': 'none_convergence_only'}
            suite['interleaving'].append(op)
            def ha_off():
                op['ha_command_at'] = time.time()
                request('http://127.0.0.1:18123/api/services/light/turn_off',
                        {'entity_id': 'light.matter_lab'}, token=token)
                op['ha_command_returned_at'] = time.time()
            def app_on():
                op['app_tap_at'] = time.time()
                click(before, button, 'interleaving')
                op['app_tap_returned_at'] = time.time()
            first, second = (app_on, ha_off) if order == 'app_then_ha' else (ha_off, app_on)
            first()
            time.sleep(0.15)
            second()
            op['actual_command_start_spacing_seconds'] = abs(op['ha_command_at'] - op['app_tap_at'])
            quiescence = time.monotonic() + 5
            deadline = time.monotonic() + 30
            stable = 0
            previous = None
            while time.monotonic() < deadline:
                _, _, observed, _, visible = panel()
                ha = observed['matter_snapshot']['ha_state']
                op['observations'].append({'capture': observed['capture'], 'app_state': visible,
                                           'snapshot': observed['matter_snapshot']})
                matched = visible == ha and visible in ('on', 'off')
                key = (visible, ha)
                stable = stable + 1 if matched and key == previous and time.monotonic() >= quiescence else 0
                previous = key
                if stable >= 2:
                    op['converged_state'] = visible
                    op['app_on_observed'] = any(o['app_state'] == 'on' or o['snapshot']['ha_state'] == 'on'
                                                for o in op['observations'])
                    op['status'] = 'PASS' if op['app_on_observed'] else 'INCONCLUSIVE_APP_ON_NOT_OBSERVED'
                    break
                time.sleep(2)
            else:
                op['status'] = 'FAIL_NOT_CONVERGED_WITHIN_30S'
        race_statuses = [op['status'] for op in suite['interleaving']]
        race_result = ('FAIL' if any(s.startswith('FAIL') for s in race_statuses) else
                       'PASS' if all(s == 'PASS' for s in race_statuses) else 'INCONCLUSIVE')
        suite['checks'].append({'name': 'SL-05', 'status': race_result})
        request('http://127.0.0.1:18123/api/services/light/turn_off',
                {'entity_id': 'light.matter_lab'}, token=token)
        stable_ha('off')
        time.sleep(3)
        _, _, final, _, visible = panel()
        suite['final_capture'] = final['capture']
        suite['final_snapshot'] = final['matter_snapshot']
        if visible != 'off':
            raise RuntimeError('ExtendedFinalAppNotOff')
        suite['status'] = ('FAIL' if any(c['status'] == 'FAIL' for c in suite['checks']) else
                           'PASS' if all(c['status'] == 'PASS' for c in suite['checks']) else 'INCONCLUSIVE')
    except Exception as exc:
        suite['status'] = 'FAIL_OR_REVIEW_REQUIRED'
        suite['error_type'] = type(exc).__name__
        suite['error'] = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
