"""H3: opt-in repetition / App relaunch / hub restart / interleaving for type-control panels.

Default (SMARTLIFE_EXTENDED_SUITE unset or 'false') does nothing, so the
entity-types path is unchanged. Only allow-listed on/off profiles run it, and
only after the basic App power on/off checks reached PASS_HA_TRANSITION.

Why not call smartlife_extended.run directly: that suite (old visual path)
assumes (1) an exact Run30 pixel hash as the App on/off oracle, (2) a
miniapp_container WebView panel, (3) entity light.matter_lab. Type-control
panels (light_onoff/light_dimmable native HomeScene switch, switch Power glyph)
violate all three, so this module keeps the same three experiments but uses
the type-control control locator and records App screens for visual review
instead of claiming an App-visible state it cannot read.
Pure helpers are standard-library only; the runner receives callables.
"""
import os
import time

ENV = 'SMARTLIFE_EXTENDED_SUITE'
ALLOWLIST = ('light_onoff', 'light_ct', 'switch', 'light_dimmable')
# Per run: every case may use up to 600 + EXTRA_PROBE_SECONDS seconds of probe time and the job
# has a 180-minute timeout (emulator boot, APK and cleanup included), so more than two is unsafe.
MAX_PROFILES = 2
REPETITIONS = 10            # on/off taps, i.e. 5 full cycles
INTERLEAVE_TRIALS = ('app_then_ha', 'ha_then_app') * 3
# Upper bounds used to extend the android_probe timeout only when enabled.
EXTRA_PROBE_SECONDS = 1200
REQUIRED_BASIC = ('app_power_on', 'app_power_off')


def enabled():
    value = (os.environ.get(ENV, '') or 'false').lower()
    if value not in ('true', 'false'):
        raise ValueError('UnknownExtendedSuiteValue')
    return value == 'true'


def validate_scope(profiles, topology):
    """Return True when enabled and in scope; raise before any lab work otherwise."""
    if not enabled():
        return False
    ids = [p.get('id') for p in profiles]
    if topology != 'standalone':
        raise ValueError('ExtendedSuiteRequiresStandalone')
    if not ids or len(ids) > MAX_PROFILES:
        raise ValueError('ExtendedSuiteRequiresOneToTwoProfiles')
    if any(i not in ALLOWLIST for i in ids):
        raise ValueError('ExtendedSuiteProfileNotAllowListed')
    return True


def probe_timeout(base):
    return base + EXTRA_PROBE_SECONDS if enabled() else base


def basic_passed(checks):
    status = {c.get('name'): c.get('status') for c in checks}
    return all(status.get(n) == 'PASS_HA_TRANSITION' for n in REQUIRED_BASIC)


def eligibility(profile, functional):
    """('run'|'skip', reason) for one case after its basic type-control flow."""
    if not enabled():
        return 'skip', 'disabled'
    if profile.get('id') not in ALLOWLIST:
        return 'skip', 'profile_not_allow_listed'
    if not basic_passed(functional.get('checks', [])):
        return 'skip', 'basic_power_control_not_passed'
    return 'run', 'eligible'


def classify(suite):
    """Overall extended status; App-visible state is never inferred."""
    checks = suite.get('checks', [])
    if suite.get('error_type'):
        return 'FAIL_OR_REVIEW_REQUIRED'
    if any(c['status'].startswith('FAIL') for c in checks):
        return 'FAIL'
    if checks and all(c['status'] in ('PASS_HA_TRANSITIONS_APP_VISUAL_REVIEW_REQUIRED',
                                      'CONVERGED_HA_APP_VISUAL_REVIEW_REQUIRED') for c in checks):
        return 'HA_SIDE_PASS_REQUIRES_VISUAL_REVIEW'
    return 'INCONCLUSIVE'


def run(profile, device_name, observe, power_target, adb, snapshot, ha_call, restart_hub,
        relaunch_identify, sleep=time.sleep, clock=time.monotonic):
    """Run the three experiments. All App inputs are taps on the located power control.

    observe() -> (root, labels, step, image) on the identified panel (raises otherwise)
    power_target(root, labels, image) -> {'point': [x, y], ...} or None
    ha_call(service, body) issues HA writes ONLY in the reverse/interleaving phase.
    """
    suite = {'source': 'actual_smartlife_ui_type_control', 'profile': profile['id'],
             'checks': [], 'repetition': [], 'persistence': [], 'interleaving': [],
             'app_state_oracle': 'none_screens_saved_for_visual_review',
             'ha_api_write_during_app_commands': False, 'status': 'running'}
    domain = profile['entity_id'].split('.')[0]

    def wait_ha(expected, observations, seconds=30):
        deadline = clock() + seconds
        stable = 0
        while clock() < deadline:
            state = snapshot()
            observations.append(state)
            stable = stable + 1 if state.get('ha_state') == expected else 0
            if stable >= 2:
                return True
            sleep(1)
        return False

    def tap_cycle(phase, count):
        ops = []
        for index in range(count):
            root, labels, before, image = observe()
            current = before['matter_snapshot']['ha_state']
            if current not in ('on', 'off'):
                raise RuntimeError('ExtendedUnknownHaState')
            expected = 'off' if current == 'on' else 'on'
            target = power_target(root, labels, image)
            op = {'phase': phase, 'index': index + 1, 'expected': expected,
                  'before_capture': before['capture'], 'ha_api_write': False,
                  'ha_observations': []}
            ops.append(op)
            if target is None:
                op['status'] = 'FAIL_CONTROL_NOT_IDENTIFIED'
                break
            op['target'] = target
            adb('shell', 'input', 'tap', *map(str, target['point']))
            ok = wait_ha(expected, op['ha_observations'])
            sleep(2)
            _, _, after, _ = observe()
            op.update(after_capture=after['capture'], app_visual_state='requires_review',
                      status='PASS_HA_TRANSITION' if ok else 'FAIL_TIMEOUT_30S')
            if not ok:
                break
        return ops

    def summarize(name, ops, count):
        good = sum(o['status'] == 'PASS_HA_TRANSITION' for o in ops)
        status = ('PASS_HA_TRANSITIONS_APP_VISUAL_REVIEW_REQUIRED' if good == count
                  else 'FAIL_%d_OF_%d' % (good, count))
        suite['checks'].append({'name': name, 'status': status, 'passed': good, 'required': count})

    try:
        # 1. Ten causal App commands.
        suite['repetition'] = tap_cycle('repetition', REPETITIONS)
        summarize('repeat_10', suite['repetition'], REPETITIONS)
        # 2a. App process relaunch, data kept; panel re-identified by caller logic.
        if adb('shell', 'getprop', 'ro.kernel.qemu').strip() != '1':
            raise RuntimeError('ExtendedSuiteRequiresDisposableEmulator')
        entry = {'kind': 'app_relaunch', 'data_cleared': False, 'pairing_actions': 0}
        suite['persistence'].append(entry)
        entry.update(relaunch_identify())
        entry['operations'] = tap_cycle('after_app_relaunch', 2)
        summarize('after_app_relaunch', entry['operations'], 2)
        # 2b. Owned hub restart keeping its data.
        entry = {'kind': 'hub_restart_keep_data'}
        suite['persistence'].append(entry)
        entry['restart'] = restart_hub()
        sleep(5)
        entry['operations'] = tap_cycle('after_hub_restart', 2)
        summarize('after_hub_restart', entry['operations'], 2)
        # 3. Interleaving: App intent on vs HA intent off, 0.15 s apart; convergence only.
        for trial, order in enumerate(INTERLEAVE_TRIALS, 1):
            if snapshot().get('ha_state') != 'off':
                ha_call(domain + '.turn_off', {'entity_id': profile['entity_id']})
                wait_ha('off', [])
                sleep(3)
            root, labels, before, image = observe()
            target = power_target(root, labels, image)
            op = {'trial': trial, 'order': order, 'before_capture': before['capture'],
                  'app_intent': 'on', 'ha_intent': 'off', 'spacing_seconds': 0.15,
                  'winner_requirement': 'none_convergence_only', 'observations': []}
            suite['interleaving'].append(op)
            if target is None or before['matter_snapshot']['ha_state'] != 'off':
                op['status'] = 'FAIL_BASELINE_NOT_OFF_OR_CONTROL_MISSING'
                continue

            def app_on():
                op['app_tap_at'] = time.time()
                adb('shell', 'input', 'tap', *map(str, target['point']))

            def ha_off():
                op['ha_command_at'] = time.time()
                ha_call(domain + '.turn_off', {'entity_id': profile['entity_id']})
            first, second = (app_on, ha_off) if order == 'app_then_ha' else (ha_off, app_on)
            first()
            sleep(0.15)
            second()
            deadline = clock() + 30
            stable, previous = 0, None
            while clock() < deadline:
                _, _, observed, _ = observe()
                ha = observed['matter_snapshot']['ha_state']
                op['observations'].append({'capture': observed['capture'], 'ha_state': ha})
                stable = stable + 1 if ha in ('on', 'off') and ha == previous else 0
                previous = ha
                if stable >= 2:
                    op['converged_ha_state'] = ha
                    op['app_visual_state'] = 'requires_review'
                    op['status'] = 'CONVERGED_HA_APP_VISUAL_REVIEW_REQUIRED'
                    break
                sleep(2)
            else:
                op['status'] = 'FAIL_HA_NOT_STABLE_WITHIN_30S'
        bad = [o for o in suite['interleaving'] if o['status'].startswith('FAIL')]
        suite['checks'].append({'name': 'interleaving_6', 'status':
                                'FAIL_%d_OF_6' % len(bad) if bad else 'CONVERGED_HA_APP_VISUAL_REVIEW_REQUIRED'})
    except Exception as exc:
        suite['error_type'] = type(exc).__name__
        suite['error'] = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    suite['status'] = classify(suite)
    return suite
