"""Task-owned HA and RiDDiX containers. Secrets stay in ignored runtime/."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from entity_profiles import selected as selected_profile, primary_entity, topology
from lock_variant import validate_variant
from climate_variant import validate_variant as validate_climate_variant, readback_mismatches as climate_readback_mismatches
from light_variant import validate_variant as validate_light_variant, readback_mismatches as light_readback_mismatches, expected_matter as light_expected_matter
from instrument_matter_subscriptions import validate_trace_scope, prepare as prepare_subscribe_trace, export_trace
import mapping_experiment

ROOT = Path('runtime/matter').resolve()
OUT = Path('artifacts')
HA_IMAGE = 'ghcr.io/home-assistant/home-assistant:2026.9.1'
HUB_IMAGE = 'ghcr.io/riddix/home-assistant-matter-hub@sha256:1deaeaff8c1c687de41772c2dcb4ba2b92cd12116bfcfa0318c31f5dafed5380'
RUN = os.environ.get('GITHUB_RUN_ID', 'local')


def command(*args):
    result = subprocess.run(list(args), capture_output=True, text=True, timeout=900)
    if result.returncode:
        # No container env or application log is emitted to public job logs.
        raise RuntimeError('Command failed: ' + ' '.join(args[:2]) + '; ' + result.stderr[-600:])
    return result.stdout


def request(url, body=None, token=None):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers=headers)
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.load(response)


def until(callback, seconds=120):
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        try:
            result = callback()
            if result:
                return result
        except Exception as exc:
            last = type(exc).__name__
        time.sleep(2)
    raise RuntimeError('Lab readiness timeout; last error type: ' + str(last))


def enabled():
    return os.environ.get('SMARTLIFE_MATTER_PAIRING', '').lower() == 'true'


def prepare():
    if not enabled():
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(exist_ok=True)
    free = shutil.disk_usage(ROOT).free
    if free < 12 * 1024 ** 3:
        raise RuntimeError('Less than 12 GiB free for container images and subsequent Android runtime')
    images = []
    for image in (HA_IMAGE, HUB_IMAGE):
        print('Pulling isolated lab image: ' + image, flush=True)
        command('docker', 'pull', image)
        detail = json.loads(command('docker', 'image', 'inspect', image))[0]
        images.append({'reference': image, 'id': detail['Id'], 'repo_digests': detail.get('RepoDigests', [])})
    (OUT / 'matter-images.json').write_text(json.dumps({'images': images, 'preflight_free_bytes': free}, indent=2))


def start():
    if not enabled():
        return
    selected_topology = topology()
    profile = selected_profile()
    lock_variant = validate_variant([profile] if profile else [], selected_topology)
    climate_variant = validate_climate_variant([profile] if profile else [], selected_topology)
    light_variant = validate_light_variant([profile] if profile else [], selected_topology)
    trace_enabled = validate_trace_scope([profile] if profile else [], selected_topology)
    mapping_name = mapping_experiment.validate([profile] if profile else [], selected_topology)
    ROOT.mkdir(parents=True, exist_ok=True)
    manifest = {'run': RUN, 'containers': []}
    manifest_path = ROOT / 'processes.json'
    manifest_path.write_text(json.dumps(manifest))
    owner = f'{os.getuid()}:{os.getgid()}'
    trace_mounts=[]
    if trace_enabled:
        source_name='woow-smartlife-trace-source-'+RUN
        manifest['containers'].append(source_name);manifest['subscribe_trace']=True
        manifest_path.write_text(json.dumps(manifest))
        bundle_path='/install/node_modules/home-assistant-matter-hub/dist/backend/cli.js'
        original=command('docker','run','--rm','--name',source_name,
            '--label','woow.smartlife.run='+RUN,'--network','none','--read-only',
            '--entrypoint','cat',HUB_IMAGE,bundle_path).encode()
        import hashlib
        observed={'enabled':True,'owner_run':RUN,'observed_bundle_sha256':hashlib.sha256(original).hexdigest()}
        (OUT/'matter-subscribe-instrumentation.json').write_text(json.dumps(observed,indent=2))
        observed.update(prepare_subscribe_trace(original,ROOT,RUN))
        (OUT/'matter-subscribe-instrumentation.json').write_text(json.dumps(observed,indent=2))
        trace_mounts=['-v',str(ROOT/'hub-traced-cli.js')+':'+bundle_path+':ro',
            '-v',str(ROOT/'matter_subscribe_trace.mjs')+':'+str(Path(bundle_path).with_name('matter_subscribe_trace.mjs'))+':ro']
    name = 'woow-smartlife-ha-' + RUN
    manifest['containers'].append(name)
    manifest_path.write_text(json.dumps(manifest))
    fixture_args = (['-v', str(Path('fixtures').resolve()) + ':/fixtures:ro',
                     '-e', 'SMARTLIFE_ENTITY_CATALOGUE=/fixtures/entity-types.json'] if profile else [])
    if lock_variant=='binary_no_open':
        fixture_args.extend(['-e','SMARTLIFE_LOCK_VARIANT=binary_no_open',
                             '-e','SMARTLIFE_ENTITY_PROFILE=lock'])
    if climate_variant!='baseline':
        fixture_args.extend(['-e','SMARTLIFE_CLIMATE_VARIANT='+climate_variant])
    if light_variant!='baseline':
        fixture_args.extend(['-e','SMARTLIFE_LIGHT_VARIANT='+light_variant])
    command('docker', 'run', '-d', '--name', name, '--label', 'woow.smartlife.run=' + RUN,
            '--network', 'host', '--user', owner, '--workdir', '/lab',
            '-v', str(ROOT) + ':/lab', '-v', str(Path('scripts').resolve()) + ':/scripts:ro',
            *fixture_args,
            '-e', 'SMARTLIFE_LAB_ROOT=/lab', '--entrypoint', 'python3', HA_IMAGE,
            '-u', ('/scripts/entity_lab_binary_lock.py' if lock_variant=='binary_no_open'
                   else '/scripts/entity_lab_ha.py' if profile else '/scripts/start_lab_ha.py'))
    token = until(lambda: (ROOT / 'ha-token').read_text().strip())
    print('::add-mask::' + token)
    initial_state=until(lambda: request('http://127.0.0.1:18123/api/states/' + primary_entity(), token=token))
    if lock_variant=='binary_no_open' and initial_state.get('attributes',{}).get('supported_features')!=0:
        raise RuntimeError('BinaryLockFixtureStillAdvertisesOpen')
    climate_readback = None
    if climate_variant!='baseline':
        climate_readback = climate_readback_mismatches(climate_variant, initial_state)
        (OUT / 'climate-fixture-readback.json').write_text(json.dumps({'variant': climate_variant,
            'mismatches': climate_readback, 'initial_state_attributes': initial_state.get('attributes', {}),
            'initial_state': initial_state.get('state')}, indent=2))
        if climate_readback:
            raise RuntimeError('ClimateFixtureVariantNotApplied')
    light_readback = None
    if light_variant!='baseline':
        light_readback = light_readback_mismatches(light_variant, profile['kind'], initial_state)
        (OUT / 'light-fixture-readback.json').write_text(json.dumps({'variant': light_variant,
            'kind': profile['kind'], 'mismatches': light_readback,
            'expected_matter_inferred_from_hub_source': light_expected_matter(light_variant, profile['kind']),
            'initial_state_attributes': initial_state.get('attributes', {}),
            'initial_state': initial_state.get('state')}, indent=2))
        if light_readback:
            raise RuntimeError('LightFixtureVariantNotApplied')
    route = json.loads(command('ip', '-j', 'route', 'show', 'default'))
    interface = route[0]['dev']
    ula = None
    if os.environ.get('SMARTLIFE_IPV6_ULA', '').lower() == 'true':
        ula = 'fd00:574f:4f57::1/128'
        command('sudo', '-n', 'ip', '-6', 'addr', 'add', ula, 'dev', interface, 'nodad')
        manifest['lab_ipv6'] = {'address': ula, 'interface': interface}
        manifest_path.write_text(json.dumps(manifest))
    if os.environ.get('SMARTLIFE_ROUTABLE_ONLY', '').lower() == 'true':
        if not ula:
            raise RuntimeError('Routable-only lab experiment requires an IPv6 ULA')
        addresses = json.loads(command('ip', '-j', '-6', 'addr', 'show', 'dev', interface))[0]['addr_info']
        removed = []
        manifest['removed_link_local'] = removed
        for address in addresses:
            if address.get('scope') != 'link':
                continue
            cidr = address['local'] + '/' + str(address['prefixlen'])
            removed.append({'address': cidr, 'interface': interface})
            manifest_path.write_text(json.dumps(manifest))
            command('sudo', '-n', 'ip', '-6', 'addr', 'del', cidr, 'dev', interface)
    envfile = ROOT / 'hub.env'
    envfile.write_text('\n'.join([
        'HAMH_HOME_ASSISTANT_URL=http://127.0.0.1:18123',
        'HAMH_HOME_ASSISTANT_ACCESS_TOKEN=' + token,
        'HAMH_STORAGE_LOCATION=/lab/hub-data', 'HAMH_HTTP_PORT=18482',
        'HAMH_HTTP_IP_WHITELIST=127.0.0.1', 'HAMH_MDNS_NETWORK_INTERFACE=' + interface,
        'HAMH_DISABLE_LOG_COLORS=true', 'APP_VERSION=2.1.0',
        'NODE_OPTIONS=--max-old-space-size=512',
        *(['WOOW_MATTER_SUBSCRIBE_TRACE=true','WOOW_MATTER_TRACE_OWNER='+RUN,
           'WOOW_MATTER_TRACE_FILE=/lab/matter-subscribe-paths.jsonl'] if trace_enabled else [])]) + '\n')
    envfile.chmod(0o600)
    name = 'woow-smartlife-hub-' + RUN
    manifest['containers'].append(name)
    manifest_path.write_text(json.dumps(manifest))
    command('docker', 'run', '-d', '--name', name, '--label', 'woow.smartlife.run=' + RUN,
            '--network', 'host', '--user', owner, '-v', str(ROOT) + ':/lab',
            *trace_mounts,
            '--env-file', str(envfile), '--entrypoint', 'node', HUB_IMAGE,
            '/install/node_modules/home-assistant-matter-hub/dist/backend/cli.js', 'start')
    until(lambda: request('http://127.0.0.1:18482/api/matter') is not None)
    bridge = request('http://127.0.0.1:18482/api/matter/bridges', {
        'name': profile['name'] if profile else 'WOOW Lab Light', 'port': 15540,
        'filter': {'include': [{'type': 'pattern', 'value': primary_entity()}], 'exclude': []},
        'featureFlags': {'serverMode': selected_topology == 'standalone', **({'lockWithoutPin': True} if profile and profile['kind']=='lock' else {})}})
    bridge_id = bridge['id']
    def ready():
        value = request('http://127.0.0.1:18482/api/matter/bridges/' + bridge_id)
        reason = str(value.get('statusReason') or '')
        commissioning = value.get('commissioning', {})
        for secret in [token, *[str(commissioning.get(key) or '') for key in
                               ('passcode', 'manualPairingCode', 'qrPairingCode')]]:
            if secret:
                reason = reason.replace(secret, '[redacted]')
        sockets = command('ss', '-H', '-lun')
        listeners = [line for line in sockets.splitlines()
                     if re.search(r':15540\s', line)]
        (OUT / 'matter-startup-check.json').write_text(json.dumps({
            'bridge_status': value.get('status'), 'status_reason': reason[:1000],
            'configured_port': value.get('port'), 'device_count': value.get('deviceCount'),
            'udp_listeners': listeners}, indent=2))
        return value if (value.get('status') == 'running' and listeners
                         and value.get('deviceCount') == 1
                         and commissioning.get('manualPairingCode')) else None
    bridge = until(ready)
    mapping_readback = None
    if mapping_name != 'none':
        # Applied after the bridge exists and before any App step; readback must match.
        row = mapping_experiment.entry(profile)
        mapping_experiment.apply(bridge_id, primary_entity(), row)
        bridge = until(ready)
        last = {}
        def applied():
            last.update(mapping_experiment.readback(bridge_id, row))
            return last['applied']
        try:
            until(applied, 60)
        except RuntimeError:
            pass
        mapping_readback = {**mapping_experiment.describe(mapping_name, profile), 'readback': dict(last)}
        (OUT / 'mapping-experiment-readback.json').write_text(json.dumps(mapping_readback, indent=2))
        if not last.get('applied'):
            raise RuntimeError('MappingExperimentNotApplied')
    if trace_enabled:
        try:
            first=json.loads((ROOT/'matter-subscribe-paths.jsonl').read_text().splitlines()[0])
            assert first['record']=='trace_started' and first['owner_run']==RUN
        except (OSError,ValueError,IndexError,AssertionError,KeyError):
            raise RuntimeError('MatterSubscribeTraceNotInitializedBeforeApp') from None
        observed['startup_trace_observed']=True
        (OUT/'matter-subscribe-instrumentation.json').write_text(json.dumps(observed,indent=2))
    code = bridge['commissioning']['manualPairingCode']
    print('::add-mask::' + code)
    qr = bridge['commissioning']['qrPairingCode']
    print('::add-mask::' + qr)
    private = ROOT / 'pairing.json'
    private.write_text(json.dumps({'bridge_id': bridge_id, 'manual_code': code, 'qr_code': qr}))
    private.chmod(0o600)
    report = {'status': 'ready', 'ha_core': '2026.9.1', 'hub': 'RiDDiX 2.1.0',
              'entity': primary_entity(), 'entity_state': 'see_snapshot' if profile else 'off', 'device_count': 1,
              'server_mode': selected_topology == 'standalone', 'topology': selected_topology,
              'matter_port': 15540, 'interface': interface,
              'lab_ipv6_ula': ula, 'network_change': 'Assign real runner IPv6 ULA before starting Hub' if ula else 'none',
              'routable_addresses_only': bool(manifest.get('removed_link_local')),
              'initial_fabric_count': len(bridge['commissioning'].get('fabrics', [])),
              'attestation': 'Development/test certificates; Smart Life acceptance is unverified.'}
    if profile:
        report['entity_profile'] = profile
        report['fixture_lock_without_pin'] = profile['kind']=='lock'
        if profile['kind']=='lock':
            report['fixture_lock_variant']=lock_variant
            report['fixture_lock_supported_features']=initial_state.get('attributes',{}).get('supported_features')
        if profile['kind']=='climate':
            report['fixture_climate_variant']=climate_variant
            if climate_variant!='baseline':
                report['fixture_climate_readback_verified']=climate_readback=={}
        if light_variant!='baseline':
            report['fixture_light_variant']=light_variant
            report['fixture_light_readback_verified']=light_readback=={}
    if mapping_readback is not None:
        report['mapping_experiment'] = mapping_readback
    (OUT / 'matter-stack.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report), flush=True)


def snapshot():
    private = json.loads((ROOT / 'pairing.json').read_text())
    bridge = request('http://127.0.0.1:18482/api/matter/bridges/' + private['bridge_id'])
    state = request('http://127.0.0.1:18123/api/states/' + primary_entity(), token=(ROOT / 'ha-token').read_text().strip())
    value = {'at': time.time(), 'fabric_count': len(bridge.get('commissioning', {}).get('fabrics', [])),
            'bridge_status': bridge.get('status'),
            'commissioned': bridge.get('commissioning', {}).get('isCommissioned', False),
            'ha_state': state['state'], 'brightness': state.get('attributes', {}).get('brightness'),
            'friendly_name': state.get('attributes', {}).get('friendly_name')}
    if selected_profile():
        value.update(entity_id=primary_entity(), ha_attributes=state.get('attributes', {}))
    return value


def observe():
    if not enabled():
        return
    previous = None
    with (OUT / 'matter-observations.jsonl').open('a', buffering=1) as file:
        while True:
            try:
                item = snapshot()
                state = {k: v for k, v in item.items() if k != 'at'}
                if state != previous:
                    file.write(json.dumps(item) + '\n')
                    previous = state
            except Exception as exc:
                file.write(json.dumps({'error_type': type(exc).__name__}) + '\n')
            time.sleep(1)


def verify():
    value = snapshot()
    if value.get('bridge_status') != 'running':
        raise RuntimeError('Pre-boot Matter node is no longer running')
    print(json.dumps(value))


def stop():
    manifest_path = ROOT / 'processes.json'
    if not manifest_path.exists():
        return
    try:
        (OUT / 'matter-final.json').write_text(json.dumps(snapshot(), indent=2))
    except Exception:
        pass
    manifest = json.loads(manifest_path.read_text())
    diagnostics = []
    for name in reversed(manifest['containers']):
        details = subprocess.run(['docker', 'inspect', name], capture_output=True, text=True)
        if details.returncode:
            continue
        item = json.loads(details.stdout)[0]
        if (item.get('Config', {}).get('Labels') or {}).get('woow.smartlife.run') != RUN:
            raise RuntimeError('ContainerOwnershipMismatchBeforeStop')
        container_id = item.get('Id')
        if not isinstance(container_id, str) or not re.fullmatch(r'[0-9a-f]{64}', container_id):
            raise RuntimeError('ContainerIdentityMissingBeforeStop')
        # Application logs can contain pairing material: keep them in runtime only.
        logs = subprocess.run(['docker', 'logs', name], capture_output=True, text=True)
        (ROOT / (name + '.log')).write_text(logs.stdout + logs.stderr)
        errors = []
        if not (OUT / 'matter-stack.json').exists():
            for line in (logs.stdout + logs.stderr).splitlines():
                if any(word in line for word in ('ModuleNotFoundError:', 'ImportError:', 'TypeError:', 'PermissionError:')):
                    errors.append(line[:500])
        diagnostic = {'container': name, 'running_before_cleanup': item['State']['Running'],
                      'exit_code_before_cleanup': item['State']['ExitCode'],
                      'running_after_stop': None, 'exit_code': None,
                      'owner_verified_after_stop': False,
                      'container_id_verified_after_stop': False,
                      'remove_completed': False, 'startup_errors': errors[-5:]}
        diagnostics.append(diagnostic)
        try:
            # Use the inspected ID so reuse of the name cannot target a replacement.
            command('docker', 'stop', '--time', '20', container_id)
            stopped_items = json.loads(command('docker', 'inspect', container_id))
            if not isinstance(stopped_items, list) or len(stopped_items) != 1:
                raise RuntimeError('ContainerPostStopInspectMalformed')
            stopped = stopped_items[0]
            diagnostic['container_id_verified_after_stop'] = stopped.get('Id') == container_id
            labels = stopped.get('Config', {}).get('Labels') or {}
            diagnostic['owner_verified_after_stop'] = labels.get('woow.smartlife.run') == RUN
            state = stopped.get('State', {})
            running, exit_code = state.get('Running'), state.get('ExitCode')
            diagnostic['running_after_stop'] = running if type(running) is bool else None
            diagnostic['exit_code'] = exit_code if type(exit_code) is int else None
            if (not diagnostic['container_id_verified_after_stop']
                    or not diagnostic['owner_verified_after_stop']
                    or running is not False or type(exit_code) is not int):
                raise RuntimeError('ContainerPostStopOwnershipOrStateUnverified')
            # A nonzero exit remains evidence of abnormal termination, but the
            # verified stopped, owned container can still be removed safely.
            command('docker', 'rm', container_id)
            diagnostic['remove_completed'] = True
        except Exception as error:
            diagnostic['stop_error_type'] = type(error).__name__
            raise
        finally:
            # Preserve measured failure evidence even if cleanup cannot complete.
            (OUT / 'matter-container-status.json').write_text(json.dumps(diagnostics, indent=2))
    for address in manifest.get('removed_link_local', []):
        command('sudo', '-n', 'ip', '-6', 'addr', 'replace', address['address'], 'dev', address['interface'], 'nodad')
        address['restored'] = True
    if manifest.get('lab_ipv6'):
        config = manifest['lab_ipv6']
        command('sudo', '-n', 'ip', '-6', 'addr', 'del', config['address'], 'dev', config['interface'])
        manifest['lab_ipv6']['removed'] = True
    manifest['status'] = 'stopped'
    if manifest.get('subscribe_trace'):
        export_trace(ROOT,OUT,RUN)
    (OUT / 'matter-cleanup.json').write_text(json.dumps(manifest, indent=2))
    (OUT / 'matter-container-status.json').write_text(json.dumps(diagnostics, indent=2))


if __name__ == '__main__':
    {'prepare': prepare, 'start': start, 'verify': verify, 'observe': observe, 'stop': stop}[sys.argv[1]]()
