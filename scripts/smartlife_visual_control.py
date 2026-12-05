"""Operate the reviewed visible power glyph; retain UI states for visual review.

No image difference is treated as an on/off label. This path deliberately cannot
satisfy the native semantic-state full-path acceptance until its images are reviewed.
"""
from pathlib import Path
import hashlib
import time
from matter_stack import snapshot, request, ROOT
from smartlife_visual import locate_power
from smartlife_panel_state import reviewed_state

APP = 'com.tuya.smartlife'


def identified_panel(root, labels, step, name):
    state = step['matter_snapshot']
    return (name in labels and step['packages'] == [APP]
            and state.get('fabric_count') == 1 and state.get('commissioned') is True
            and bool(step.get('screen_image'))
            and sum(n.get('resource-id') == APP + ':id/miniapp_container' for n in root.iter('node')) == 1
            and not any('EditText' in n.get('class', '') for n in root.iter('node')))


def run(report, result, frame, adb):
    evidence = {'source': 'actual_smartlife_visible_power_glyph', 'operations': [],
                'ui_state_interpretation': 'requires_visual_review', 'ha_writes_during_app_phase': 0}
    result['visual_control'] = evidence
    result['status'] = 'visual_control_in_progress'
    name = result['device_name']

    def observe():
        root, labels, step = frame()
        if not identified_panel(root, labels, step, name):
            raise RuntimeError('VisualControlPanelIdentityNotConfirmed')
        path = Path('artifacts/smartlife-guest') / step['screen_image']
        raw = path.read_bytes()
        step['image_sha256'] = hashlib.sha256(raw).hexdigest()
        step['reviewed_panel'] = reviewed_state(raw)
        return root, labels, step, locate_power(raw)

    def stable_ha(expected, observations=None):
        deadline = time.monotonic() + 30
        count = 0
        if observations is None:
            observations = []
        while time.monotonic() < deadline:
            state = snapshot()
            observations.append(state)
            count = count + 1 if state.get('ha_state') == expected else 0
            if count >= 2:
                return observations
            time.sleep(1)
        raise RuntimeError('VisualControlHATransitionNotObserved:' + expected)

    # Ten causal commands, one tap per fresh glyph; HA remains read-only.
    for command_index, expected in enumerate(('on', 'off') * 5, 1):
        root, labels, before, button = observe()
        opposite = 'off' if expected == 'on' else 'on'
        if (before['matter_snapshot']['ha_state'] != opposite or button is None
                or before['reviewed_panel']['state'] != opposite):
            result['status'] = 'visual_power_or_ha_precondition_requires_review'
            return
        op = {'direction': 'app_to_ha', 'command_index': command_index, 'expected': expected, 'before_capture': before['capture'],
              'before_snapshot': before['matter_snapshot'], 'power_locator': button,
              'ha_api_write': False, 'before_panel_state': before['reviewed_panel']}
        evidence['operations'].append(op)
        left, top, right, bottom = button['bounds']
        before['action'] = 'tap_visually_reviewed_power_glyph'
        before['tap_point'] = [(left + right) // 2, (top + bottom) // 2]
        op['tap_at'] = time.time()
        adb('shell', 'input', 'tap', str(before['tap_point'][0]), str(before['tap_point'][1]))
        op['tap_returned_at'] = time.time()
        op['ha_observations'] = []
        try:
            stable_ha(expected, op['ha_observations'])
        except RuntimeError:
            op['ha_transition'] = 'FAIL_TIMEOUT_30S'
            # Observe once after the failed command, without another tap or HA
            # write. Preserve unknown UI/error metadata if the fresh panel fails.
            try:
                _, _, timed_out, _ = observe()
                op['timeout_capture'] = timed_out['capture']
                op['timeout_snapshot'] = timed_out['matter_snapshot']
                op['timeout_panel_state'] = timed_out['reviewed_panel']
            except Exception as capture_error:
                op['timeout_capture_error_type'] = type(capture_error).__name__
                if report.get('steps'):
                    op['last_capture'] = report['steps'][-1]['capture']
            report['ha_control'] = 'FAIL'
            result['status'] = 'app_command_ha_transition_timeout'
            return
        time.sleep(3)
        _, _, after, _ = observe()
        op['after_capture'] = after['capture']
        op['after_snapshot'] = after['matter_snapshot']
        op['after_panel_state'] = after['reviewed_panel']
        if (after['matter_snapshot']['ha_state'] != expected
                or after['reviewed_panel']['state'] != expected):
            raise RuntimeError('VisualControlHAChangedBeforeImage')
        op['ha_transition'] = 'PASS'
        op['app_visual_state'] = 'requires_review'
    evidence['app_commands_completed'] = 10
    evidence['SL-02'] = 'PASS_10_CAUSAL_APP_COMMANDS'
    report['ha_control'] = 'PASS'

    # Reverse direction: only HA writes; no App taps, navigation, or refreshes.
    token = (ROOT / 'ha-token').read_text().strip()
    for expected in ('on', 'off'):
        _, _, before, _ = observe()
        opposite = 'off' if expected == 'on' else 'on'
        if before['matter_snapshot']['ha_state'] != opposite:
            raise RuntimeError('VisualReverseHAPreconditionFailed')
        op = {'direction': 'ha_to_app', 'expected': expected, 'before_capture': before['capture'],
              'before_snapshot': before['matter_snapshot'], 'app_inputs': 0, 'observed_captures': []}
        evidence['operations'].append(op)
        request('http://127.0.0.1:18123/api/services/light/turn_' + expected,
                {'entity_id': 'light.matter_lab'}, token=token)
        op['ha_observations'] = stable_ha(expected)
        time.sleep(5)
        for _ in range(2):
            _, _, observed, _ = observe()
            if (observed['matter_snapshot']['ha_state'] != expected
                    or observed['reviewed_panel']['state'] != expected):
                raise RuntimeError('VisualReverseHAChangedBeforeImage')
            op['observed_captures'].append({'capture': observed['capture'],
                                           'snapshot': observed['matter_snapshot'],
                                           'image_sha256': observed['image_sha256'],
                                           'reviewed_panel': observed['reviewed_panel']})
            time.sleep(2)
        op['app_visual_state'] = 'requires_review'
    report['reverse_sync'] = 'visual_evidence_requires_review'
    result['status'] = 'visual_sequences_recorded_requires_review'
    from smartlife_extended import run as run_extended
    run_extended(report, result, observe, frame, adb, stable_ha)
