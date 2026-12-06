"""Sequential real-App cases in one disposable emulator; never fabricate a pass."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import pwd
import re
import shutil
import signal
import subprocess
import sys
import time
from entity_profiles import catalogue, topology
from lock_variant import validate_variant
from climate_variant import validate_variant as validate_climate_variant
from light_variant import validate_variant as validate_light_variant
import extended_suite
import mapping_experiment
from instrument_matter_subscriptions import validate_trace_scope
from reverse_window import selected_offsets
from smartlife_control import bridge_child_discovery_enabled
from android_dns_relay import cleanup_verified as relay_cleanup_verified
from entity_audit_process import audit_argv, new_record, identity_matches, cleanup_owned_audit, diagnostics as audit_diagnostics


def adb(*args, timeout=30):
    return subprocess.run(['adb', *args], capture_output=True, text=True, timeout=timeout)


def choose_profiles(value):
    items = catalogue()
    if value and value != 'all':
        ids = value.split(',')
        if len(set(ids)) != len(ids) or not all(any(p['id'] == key for p in items) for key in ids):
            raise ValueError('UnknownOrDuplicateProfile')
        return [next(p for p in items if p['id'] == key) for key in ids]
    # Prove manual-code + live DNS relay with the already-known light first.
    return sorted(items, key=lambda item: item['id'] != 'light_ct')


def run_case(repo, profile, batch):
    key = profile['id']
    work = repo / 'runtime/entity-app-batch' / key
    output = repo / 'artifacts/entity-types' / key
    work.mkdir(parents=True, exist_ok=False)
    output.mkdir(parents=True, exist_ok=False)
    for name, target in [('scripts', repo / 'scripts'), ('fixtures', repo / 'fixtures'),
                         ('artifacts', output)]:
        (work / name).symlink_to(target, target_is_directory=True)
    (work / 'runtime/probe').mkdir(parents=True)
    (work / 'runtime/android-controller').mkdir()
    (work / 'runtime/smartlife.apk').symlink_to(repo / 'runtime/smartlife.apk')
    (work / 'runtime/probe/probe.apk').symlink_to(repo / 'runtime/probe/probe.apk')
    shutil.copyfile(repo / 'artifacts/apk-verification.json', output / 'apk-verification.json')
    env = {**os.environ, 'SMARTLIFE_ENTITY_PROFILE': key, 'SMARTLIFE_ENTITY_BATCH': 'true',
           'SMARTLIFE_PAIRING_METHOD': 'manual_guest_dns_relay',
           'SMARTLIFE_ANDROID_RUNTIME_CACHE': str(repo / 'runtime/shared-android-runtime.json'),
           'GITHUB_STEP_SUMMARY': str(work / 'runtime/private-summary.md')}
    result = {'profile': profile, 'topology': topology(), 'status': 'starting', 'started_at': time.time(),
              'real_app': 'com.tuya.smartlife', 'independent_controller_used': False}
    if profile['kind']=='lock':
        result['fixture_lock_variant']=validate_variant([profile],topology())
    if profile['kind']=='climate':
        result['fixture_climate_variant']=validate_climate_variant([profile],topology())
    if validate_light_variant([profile],topology())!='baseline':
        result['fixture_light_variant']=validate_light_variant([profile],topology())
    mapping_name=mapping_experiment.current()
    if mapping_name!='none':
        # A downgrade is a separate variant: never report it as the original profile.
        result['mapping_experiment']=mapping_experiment.describe(mapping_name,profile)
        result['variant_not_original_profile']=True
    batch['cases'].append(result)
    processes, handles = [], []
    audit_process = None
    audit_requested = os.environ.get('SMARTLIFE_HA_SERVICE_AUDIT', '').lower() == 'true'
    trace_requested = os.environ.get('SMARTLIFE_SUBSCRIBE_TRACE', '').lower() == 'true'
    result['matter_subscribe_trace']={'requested':trace_requested,
        'scope':'received_numeric_paths_before_validation_not_acceptance_or_delivery_proof'}
    result['ha_service_audit'] = {'requested': audit_requested,
                                'scope': 'selected_entity_passive_events_not_app_origin_or_completion_proof'}
    manifest = {'owner_run': os.environ['GITHUB_RUN_ID'], 'profile': key,
                'working_directory': str(work), 'artifact_directory': str(output),
                'processes': []}
    manifest_path = work / 'runtime/batch-processes.json'

    def save():
        manifest_path.write_text(json.dumps(manifest, indent=2))
        (repo / 'artifacts/entity-types/batch.json').write_text(json.dumps(batch, indent=2))

    def call(script, *args, timeout=90):
        with (work / 'runtime/runner-private.log').open('ab') as log:
            return subprocess.run([sys.executable, str(repo / 'scripts' / script), *args],
                                  cwd=work, env=env, stdout=log, stderr=log, timeout=timeout)

    def start(script, filename):
        handle = (work / 'runtime' / filename).open('wb')
        handles.append(handle)
        proc = subprocess.Popen([sys.executable, str(repo / 'scripts' / script)],
                                cwd=work, env=env, stdout=handle, stderr=handle,
                                start_new_session=True)
        processes.append(proc)
        manifest['processes'].append({'pid': proc.pid, 'script': script, 'status': 'running'})
        save()

    save()
    print(json.dumps({'profile': key, 'stage': 'start'}), flush=True)
    try:
        if adb('shell', 'getprop', 'ro.kernel.qemu').stdout.strip() != '1':
            raise RuntimeError('RequiresDisposableLabEmulator')
        installed = adb('shell', 'pm', 'path', 'com.tuya.smartlife').stdout.strip()
        if installed:
            adb('shell', 'am', 'force-stop', 'com.tuya.smartlife')
            clear = adb('shell', 'pm', 'clear', 'com.tuya.smartlife')
            if clear.returncode or clear.stdout.strip() != 'Success':
                raise RuntimeError('EmptyGuestResetFailed')
        result['guest_isolation'] = 'package_data_cleared' if installed else 'package_not_yet_installed'
        if call('matter_stack.py', 'start', timeout=180).returncode:
            raise RuntimeError('ProfileStackStartupFailed')
        if mapping_name!='none':
            readback=json.loads((output/'mapping-experiment-readback.json').read_text())
            result['mapping_experiment']['readback']=readback.get('readback')
        if audit_requested:
            handle = (work / 'runtime/ha-service-audit-private.log').open('wb')
            handles.append(handle)
            audit_process = subprocess.Popen(audit_argv(repo, work, output, key),
                cwd=work, env=env, stdout=handle, stderr=handle, start_new_session=True)
            processes.append(audit_process)
            audit_entry = new_record(audit_process.pid, repo, work, output, key)
            manifest['processes'].append(audit_entry)
            save()
            deadline = time.monotonic() + 18
            while time.monotonic() < deadline and audit_process.poll() is None:
                try:
                    meta = json.loads((output / 'ha-service-audit.json').read_text())
                    if (meta.get('pid') == audit_process.pid and meta.get('profile') == key
                            and meta.get('entity_id') == profile['entity_id']
                            and meta.get('port') == 18123 and meta.get('ready') is True
                            and all(meta.get(k) is True for k in ('connected', 'authenticated', 'subscribed'))
                            and meta.get('failed') is False
                            and set(meta.get('subscriptions', [])) == {'call_service', 'state_changed'}):
                        (output/'ha-service-identity.json').write_text(json.dumps(
                            {'at_ready':audit_diagnostics(work,os.environ['GITHUB_RUN_ID'],key)},indent=2))
                        try:
                            if not identity_matches(audit_entry):
                                raise RuntimeError('AuditExitedBeforeReady')
                        except RuntimeError:
                            result.update(status='lab_precondition_failed',
                                          lab_precondition_error='HaServiceAuditNotReadyBeforeApp')
                            raise
                        result['ha_service_audit']['ready_before_app'] = True
                        break
                except (OSError, ValueError):
                    pass
                time.sleep(0.1)
            else:
                (output/'ha-service-identity.json').write_text(json.dumps(
                    {'at_ready_failure':audit_diagnostics(work,os.environ['GITHUB_RUN_ID'],key)},indent=2))
                result.update(status='lab_precondition_failed',
                              lab_precondition_error='HaServiceAuditNotReadyBeforeApp')
                raise RuntimeError('HaServiceAuditNotReadyBeforeApp')
        start('matter_network.py', 'matter-network.log')
        start('host_probe.py', 'host-probe.log')
        if shutil.which('tcpdump'):
            packets = (output / 'matter-udp.txt').open('wb')
            diagnostics = (work / 'runtime/matter-tcpdump.log').open('wb')
            handles.extend([packets, diagnostics])
            capture = subprocess.Popen(
                ['sudo', '-n', 'tcpdump', '-Z', pwd.getpwuid(os.getuid()).pw_name,
                 '-tt', '-l', '-n', '-q', '-i', 'any', 'udp port 15540'],
                cwd=work, env=env, stdout=packets, stderr=diagnostics,
                start_new_session=True)
            processes.append(capture)
            manifest['processes'].append({'pid': capture.pid,
                'script': 'tcpdump numeric target UDP headers only', 'status': 'running'})
            save()
        # The existing observer is a persistent process with its own subcommand.
        handle = (work / 'runtime/matter-observer.log').open('wb'); handles.append(handle)
        observer = subprocess.Popen([sys.executable, str(repo / 'scripts/matter_stack.py'), 'observe'],
                                    cwd=work, env=env, stdout=handle, stderr=handle,
                                    start_new_session=True)
        processes.append(observer)
        manifest['processes'].append({'pid': observer.pid, 'script': 'matter_stack.py observe', 'status': 'running'})
        save()
        time.sleep(3)
        # Includes first-launch onboarding, pairing, panel loading and the
        # per-command 30-second observation windows. Outer timeout is a lab
        # timeout, never evidence that this device type is unsupported.
        code = call('android_probe.py', timeout=extended_suite.probe_timeout(600)).returncode
        report_file = output / 'smartlife-guest/report.json'
        if report_file.exists():
            guest = json.loads(report_file.read_text())
            result.update(app_pairing=guest.get('matter_pairing'),
                          pairing_confirmed=guest.get('app_pairing_confirmed', False),
                          app_status=guest.get('status'),
                          functional=guest.get('entity_functional', {}),
                          status='evidence_collected')
            discovery = guest.get('post_fabric', {}).get('bridge_child_discovery')
            if discovery:
                result['bridge_child_discovery'] = discovery
            if extended_suite.enabled():
                ext = guest.get('entity_functional', {})
                result['extended_suite'] = {'decision': ext.get('extended_suite_decision'),
                    'status': ext.get('extended_suite', {}).get('status', 'not_run'),
                    'acceptance': 'separate_from_basic_functional_status'}
            if guest.get('status') == 'vendor_network_unavailable_before_pairing':
                result.update(status='lab_precondition_failed',
                              lab_precondition_error='VisibleVendorNetworkUnavailableBeforePairing')
        else:
            result.update(status='app_report_unavailable', probe_exit_code=code)
            android_report=output/'android-report.json'
            if android_report.exists():
                error=json.loads(android_report.read_text()).get('error','')
                if error in ('LabGenuineDnsRelayNotReadyBeforeApp','LabGenuineDnsRelayLostBeforeApp',
                             'LabDefaultWifiTransportNotObservedBeforeApp', 'HaServiceAuditLostBeforeApp'):
                    result.update(status='lab_precondition_failed',lab_precondition_error=error)
    except subprocess.TimeoutExpired:
        result['status'] = 'case_timeout'
    except Exception as error:
        result.update(status='lab_precondition_failed' if result.get('lab_precondition_error') else 'case_failed', error_type=type(error).__name__,
                      error=str(error) if re.fullmatch('[A-Za-z][A-Za-z0-9]{0,80}', str(error)) else 'SeePrivateRuntime')
    finally:
        # Every cleanup step runs even if an earlier one fails; each outcome is
        # recorded separately and any failure keeps cleanup_verified False.
        steps = result.setdefault('cleanup_steps', [])
        try:
            result['relay_cleanup_exit_code'] = call('android_dns_relay.py', 'stop', timeout=25).returncode
            steps.append({'step': 'relay_stop', 'exit_code': result['relay_cleanup_exit_code']})
        except Exception as error:
            result['relay_cleanup_error'] = type(error).__name__
            steps.append({'step': 'relay_stop', 'error_type': type(error).__name__})
        for proc in reversed(processes):
            try:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL); proc.wait(timeout=5)
                steps.append({'step': 'owned_process_stop', 'pid': proc.pid, 'exit_code': proc.returncode})
            except Exception as error:
                result.setdefault('process_cleanup_errors', []).append(
                    {'pid': proc.pid, 'error_type': type(error).__name__})
                steps.append({'step': 'owned_process_stop', 'pid': proc.pid, 'error_type': type(error).__name__})
            for item in manifest['processes']:
                if item['pid'] == proc.pid:
                    item['status'] = 'stopped' if proc.returncode is not None else 'stop_unverified'
                    item['exit_code'] = proc.returncode
        for handle in handles:
            try:
                handle.close()
            except Exception as error:
                steps.append({'step': 'log_handle_close', 'error_type': type(error).__name__})
        if audit_requested:
            audit = result['ha_service_audit']
            audit['process_stopped'] = audit_process is not None and audit_process.poll() is not None
            audit['exit_code'] = audit_process.returncode if audit_process is not None else None
            try:
                meta = json.loads((output / 'ha-service-audit.json').read_text())
                audit['verified'] = (audit.get('ready_before_app') is True
                    and audit['process_stopped'] and audit['exit_code'] == 0
                    and meta.get('pid') == audit_process.pid and meta.get('profile') == key
                    and meta.get('entity_id') == profile['entity_id'] and meta.get('port') == 18123
                    and all(meta.get(k) is True for k in ('connected', 'authenticated', 'subscribed', 'closed'))
                    and meta.get('ready') is False and meta.get('failed') is False
                    and set(meta.get('subscriptions', [])) == {'call_service', 'state_changed'})
                audit['events'] = meta.get('events', {})
            except (OSError, ValueError):
                audit['verified'] = False
        try:
            call('smartlife_diagnostics.py', timeout=15)
            steps.append({'step': 'diagnostics_capture', 'ok': True})
        except Exception as error:
            result['capture_status_error'] = type(error).__name__
            steps.append({'step': 'diagnostics_capture', 'error_type': type(error).__name__})
        try:
            result['stack_cleanup_exit_code'] = call('matter_stack.py', 'stop', timeout=90).returncode
            steps.append({'step': 'host_stack_stop', 'exit_code': result['stack_cleanup_exit_code']})
        except Exception as error:
            result['stack_cleanup_error'] = type(error).__name__
            steps.append({'step': 'host_stack_stop', 'error_type': type(error).__name__})
        result['finished_at'] = time.time()
        if trace_requested:
            trace_summary=output/'matter-subscribe-trace-summary.json'
            result['matter_subscribe_trace']['summary']=(json.loads(trace_summary.read_text())
                if trace_summary.exists() else {'status':'UNVERIFIED_SUMMARY_MISSING'})
        relay_manifest=work/'runtime/android-controller/dns-relay-process.json'
        relay_report=output/'guest-dns-relay.json'
        try:
            relay_data=json.loads(relay_report.read_text()) if relay_report.exists() else {}
            relay_ok=(not relay_manifest.exists() or
                      relay_cleanup_verified(relay_data,json.loads(relay_manifest.read_text())))
        except Exception as error:
            relay_ok=False
            steps.append({'step': 'relay_verify', 'error_type': type(error).__name__})
        stack_manifest=work/'runtime/matter/processes.json'
        stack_report=output/'matter-cleanup.json'
        try:
            stack_ok=(not stack_manifest.exists() or (stack_report.exists() and
                      json.loads(stack_report.read_text()).get('status')=='stopped'))
        except Exception as error:
            stack_ok=False
            steps.append({'step': 'host_stack_verify', 'error_type': type(error).__name__})
        result['cleanup_verified']=(relay_ok and stack_ok and
                'process_cleanup_errors' not in result and
                result.get('relay_cleanup_exit_code')==0 and
                result.get('stack_cleanup_exit_code')==0 and
                'relay_cleanup_error' not in result and 'stack_cleanup_error' not in result
                and (not audit_requested or result['ha_service_audit'].get('process_stopped') is True))
        result['evidence_sha256'] = {
            str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in output.rglob('*') if path.is_file() and path.suffix in ('.json', '.jsonl', '.png', '.xml', '.txt')}
        manifest['status'] = 'stopped'; save()
        print(json.dumps({'profile': key, 'stage': 'finished', 'status': result['status'],
                          'pairing': result.get('pairing_confirmed'),
                          'functional': result.get('functional', {}).get('status')}), flush=True)
    return result


def cleanup_profile(repo, profile, results):
    """Fallback cleanup for one profile; every pending stop runs and is recorded."""
    work=repo/'runtime/entity-app-batch'/profile['id']
    if not (work/'runtime/matter/processes.json').exists():return
    done=work/'artifacts/matter-cleanup.json'
    relay_manifest=work/'runtime/android-controller/dns-relay-process.json'
    relay_report=work/'artifacts/guest-dns-relay.json'
    parse_errors=[]
    def read_json(path):
        try:return json.loads(path.read_text())
        except Exception as error:
            # Unreadable evidence is treated as unverified, so its stop still runs.
            parse_errors.append({'stage':'read_'+path.name,'error_type':type(error).__name__});return None
    relay_data=(read_json(relay_report) or {}) if relay_report.exists() else {}
    relay_manifest_data=read_json(relay_manifest) if relay_manifest.exists() else None
    relay_done=(not relay_manifest.exists() or (relay_manifest_data is not None and
                relay_cleanup_verified(relay_data,relay_manifest_data)))
    stack_done=done.exists() and (read_json(done) or {}).get('status')=='stopped'
    audit_cleanup=cleanup_owned_audit(work,os.environ['GITHUB_RUN_ID'],profile['id'])
    audit_done=audit_cleanup['process_exit_observed'] and not audit_cleanup['errors']
    if relay_done and stack_done and audit_done:
        if audit_cleanup['required']:
            results.append({'profile':profile['id'],'errors':[],
                'ha_service_audit':audit_cleanup,'relay_verified':True,
                'stack_verified':True,'verified':True})
        return
    env={**os.environ,'SMARTLIFE_ENTITY_PROFILE':profile['id']}
    item={'profile':profile['id'],'errors':list(parse_errors), 'ha_service_audit':audit_cleanup}
    pending=[]
    if not relay_done:pending.append(('android_dns_relay.py',30))
    if not stack_done:pending.append(('matter_stack.py',90))
    # Fallback reports have a separate destination: original per-case
    # evidence and the hashes already recorded in batch.json are immutable.
    fallback=work/'cleanup-context'
    fallback_output=work/'artifacts/final-cleanup-evidence'
    if pending:
        fallback.mkdir(exist_ok=True);fallback_output.mkdir(exist_ok=True)
        for name,target in [('runtime',work/'runtime'),('scripts',repo/'scripts'),
                            ('fixtures',repo/'fixtures'),('artifacts',fallback_output.resolve())]:
            link=fallback/name
            if not link.exists():link.symlink_to(target,target_is_directory=True)
    with (work/'runtime/final-cleanup-private.log').open('ab') as log:
        # Stop only unverified resources; still stop host if ADB fails.
        item['steps']=[]
        for script,timeout in pending:
            try:
                done_run=subprocess.run([sys.executable,str(repo/'scripts'/script),'stop'],cwd=fallback,env=env,
                               stdout=log,stderr=log,timeout=timeout,check=True)
                item['steps'].append({'script':script,'exit_code':getattr(done_run,'returncode',None)})
            except Exception as error:
                record={'script':script,'error_type':type(error).__name__}
                if isinstance(error,subprocess.CalledProcessError):record['exit_code']=error.returncode
                item['errors'].append(record);item['steps'].append(dict(record))
    final_relay=fallback_output/'guest-dns-relay.json'
    final_stack=fallback_output/'matter-cleanup.json'
    relay_final=(read_json(final_relay) or {}) if final_relay.exists() else {}
    item['relay_verified']=(relay_done or (final_relay.exists() and relay_manifest_data is not None and
            relay_cleanup_verified(relay_final,relay_manifest_data)))
    item['stack_verified']=(stack_done or (final_stack.exists() and
            (read_json(final_stack) or {}).get('status')=='stopped'))
    item['errors']+=[e for e in parse_errors if e not in item['errors']]
    item['fallback_evidence_sha256']={str(p.relative_to(work/'artifacts')):
            hashlib.sha256(p.read_bytes()).hexdigest() for p in fallback_output.rglob('*') if p.is_file()}
    item['verified']=item['relay_verified'] and item['stack_verified'] and audit_done and not item['errors']
    results.append(item)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--profiles', default=os.environ.get('SMARTLIFE_ENTITY_PROFILES', 'all'))
    parser.add_argument('--cleanup-only', action='store_true')
    args = parser.parse_args()
    if os.environ.get('GITHUB_ACTIONS') != 'true' or not os.environ.get('GITHUB_RUN_ID', '').isdigit():
        raise RuntimeError('BatchRequiresOwnedGithubRunner')
    repo = Path.cwd().resolve()
    if args.cleanup_only:
        cleanup_results = []
        for profile in catalogue():
            try:
                cleanup_profile(repo, profile, cleanup_results)
            except Exception as error:
                # One malformed manifest must not skip cleanup of later profiles.
                cleanup_results.append({'profile':profile['id'],'verified':False,
                    'errors':[{'stage':'cleanup_profile','error_type':type(error).__name__}]})
        target=repo/'artifacts/entity-types/final-cleanup.json'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps({'profiles':cleanup_results,
                'all_verified':all(x['verified'] for x in cleanup_results)},indent=2))
        return 0 if all(x['verified'] for x in cleanup_results) else 2
    def interrupted(signum, frame):
        raise KeyboardInterrupt('OwnedBatchInterrupted')
    signal.signal(signal.SIGTERM, interrupted)
    items = choose_profiles(args.profiles)
    selected_lock_variant=validate_variant(items,topology())
    selected_climate_variant=validate_climate_variant(items,topology())
    selected_light_variant=validate_light_variant(items,topology())
    validate_trace_scope(items,topology())
    selected_extended=extended_suite.validate_scope(items,topology())
    reverse_offsets=selected_offsets()  # invalid input fails before any lab resource starts
    selected_mapping=mapping_experiment.validate(items,topology())
    if bridge_child_discovery_enabled() and topology()!='bridge':
        raise ValueError('BridgeChildDiscoveryRequiresBridge')
    batch = {'source': 'actual_smartlife_guest_app', 'profiles_requested': [p['id'] for p in items],
             'topology': topology(),
             'lock_fixture_variant':selected_lock_variant,
             'climate_fixture_variant':selected_climate_variant,
             **({'light_fixture_variant':selected_light_variant} if selected_light_variant!='baseline' else {}),
             **({'extended_suite':{'requested':True,'allowlist':list(extended_suite.ALLOWLIST)}} if selected_extended else {}),
             'reverse_sample_offsets':list(reverse_offsets),
             **({'mapping_experiment':{'name':selected_mapping,'variant_not_original_profile':True,
                 'scope':'hub_matterDeviceType_downgrade_workaround_not_original_type_support',
                 'profiles':[mapping_experiment.describe(selected_mapping,p) for p in items]}}
                if selected_mapping!='none' else {}),
             'cases': [], 'status': 'running', 'physical_devices': 'not_tested',
             'independent_controller_substitution': False}
    (repo / 'artifacts/entity-types').mkdir(parents=True, exist_ok=True)
    for profile in items:
        case=run_case(repo, profile, batch)
        if not case['cleanup_verified']:
            batch['status']='BLOCKED_PREVIOUS_PROFILE_CLEANUP'
            (repo/'artifacts/entity-types/batch.json').write_text(json.dumps(batch,indent=2))
            return 2
        if case.get('status')=='lab_precondition_failed':
            batch['status']='BLOCKED_COMMON_LAB_PRECONDITION'
            (repo/'artifacts/entity-types/batch.json').write_text(json.dumps(batch,indent=2))
            return 2
    batch['status'] = 'completed_all_attempts_requires_evidence_review'
    (repo / 'artifacts/entity-types/batch.json').write_text(json.dumps(batch, indent=2))
    summary = Path(os.environ.get('GITHUB_STEP_SUMMARY', str(repo / 'artifacts/entity-types/summary.md')))
    with summary.open('a') as file:
        file.write('## Real Smart Life entity cases\n\n| Profile | Pairing | App evidence |\n|---|---|---|\n')
        for case in batch['cases']:
            label = case['profile']['id'] + (f" (variant mapping_experiment={case['mapping_experiment']['name']}, not original profile)" if 'mapping_experiment' in case else '')
            file.write(f"| {label} | {case.get('pairing_confirmed', False)} | {case.get('functional', {}).get('status', case['status'])} |\n")
    # Collecting artifacts is not an integration success signal.
    return 0 if all(c.get('functional', {}).get('status') == 'PASS'
                    and (not c['ha_service_audit']['requested'] or c['ha_service_audit'].get('verified') is True)
                    and (not c['matter_subscribe_trace']['requested'] or
                         c['matter_subscribe_trace'].get('summary',{}).get('status')=='COMPLETE_SANITIZED_TRACE')
                    for c in batch['cases']) else 1


if __name__ == '__main__':
    raise SystemExit(main())
