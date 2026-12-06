"""Bounded fan/humidifier mode diagnostic in existing runtimes; never installs deps.

All service processes and files belong to this QA root. Public results contain no
tokens, pairing codes, fabric keys, or raw logs. Every profile gets a fresh peer.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO = Path('/data/pi-agent/home/work/smartlife-github-lab-20261205/repo')
EXISTING = Path('/data/pi-agent/home/work/matter-e2e-20261205')
DEFAULT_ROOT = Path(__file__).resolve().parent
OWNER = 'mode-diagnostics-20261206'
HA_PORT, HUB_PORT, MATTER_BASE = 21123, 21482, 19540


def request(url, body=None, method=None, token=None, timeout=15):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data = response.read()
        return json.loads(data) if data else None


def atomic_json(path, value, private=False):
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False))
    if private:
        temp.chmod(0o600)
    temp.replace(path)


def process_identity(pid):
    root = Path('/proc') / str(pid)
    stat = (root / 'stat').read_text().split(') ', 1)[1].split()
    return {'start_ticks': stat[19], 'state': stat[0],
            'argv': [part.decode() for part in (root / 'cmdline').read_bytes().split(b'\0') if part]}


class Lab:
    def __init__(self, root):
        self.root = root
        self.private = root / 'private'
        self.manifest_path = root / 'manifest.json'
        self.manifest = json.loads(self.manifest_path.read_text()) if self.manifest_path.exists() else {
            'owner': OWNER, 'directories': [str(root)], 'processes': [], 'capacity_upper_bound_bytes': 268435456}
        if self.manifest.get('owner') != OWNER:
            raise RuntimeError('TaskOwnershipMismatch')
        self.children = {}
        self.save()

    def save(self):
        atomic_json(self.manifest_path, self.manifest, private=True)

    def running(self, name):
        for record in reversed(self.manifest['processes']):
            if record['name'] != name or record['status'] != 'running':
                continue
            try:
                identity = process_identity(record['pid'])
                if identity['state'] == 'Z':
                    record['status'] = 'stopped'; self.save(); continue
                if identity['argv'] != record['argv']:
                    raise RuntimeError('ProcessArgvOwnershipMismatch')
                if record.get('start_ticks') not in (None, identity['start_ticks']):
                    raise RuntimeError('ProcessStartOwnershipMismatch')
                record['start_ticks'] = identity['start_ticks']; self.save()
                return record
            except FileNotFoundError:
                record['status'] = 'stopped'; self.save()
        return None

    def start(self, name, argv, env, logfile):
        if self.running(name):
            return self.running(name)
        with logfile.open('w') as log:
            child = subprocess.Popen(argv, cwd=self.root, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True)
        logfile.chmod(0o600)
        self.children[child.pid] = child
        identity = process_identity(child.pid)
        record = {'name': name, 'pid': child.pid, 'argv': argv,
                  'start_ticks': identity['start_ticks'], 'status': 'running',
                  'log': str(logfile.relative_to(self.root))}
        self.manifest['processes'].append(record); self.save()
        return record

    def stop(self, record):
        if record['status'] != 'running':
            return
        try:
            identity = process_identity(record['pid'])
            if identity['state'] != 'Z':
                if identity['argv'] != record['argv'] or identity['start_ticks'] != record['start_ticks']:
                    raise RuntimeError('RefuseStopNonOwnedProcess')
                os.kill(record['pid'], signal.SIGTERM)
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    try:
                        if process_identity(record['pid'])['state'] == 'Z':
                            break
                    except FileNotFoundError:
                        break
                    time.sleep(0.2)
                else:
                    current = process_identity(record['pid'])
                    if current['argv'] != record['argv'] or current['start_ticks'] != record['start_ticks']:
                        raise RuntimeError('RefuseKillReusedPid')
                    os.kill(record['pid'], signal.SIGKILL)
                    record['force_killed'] = True
            child = self.children.get(record['pid'])
            if child:
                child.wait(timeout=5)
        except FileNotFoundError:
            pass
        record['status'] = 'stopped'; self.save()

    def cleanup(self):
        failures = []
        for record in reversed(self.manifest['processes']):
            try:
                self.stop(record)
            except Exception as error:
                failures.append(type(error).__name__)
        self.manifest['cleanup'] = {'completed': not failures, 'errors': failures, 'at': time.time()}
        self.save()
        return self.manifest['cleanup']


def until(fn, seconds=60):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            result = fn()
            if result:
                return result
        except (OSError, ValueError, urllib.error.URLError):
            pass
        time.sleep(0.5)
    raise TimeoutError('ReadinessTimeout')


def free_port(port, udp=False):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM if udp else socket.SOCK_STREAM) as sock:
        sock.bind(('127.0.0.1', port))


PORTS = {21123, 21482, 19540, 19541, 19542, 19543}


def assert_ports_free():
    for table in ('tcp', 'tcp6', 'udp', 'udp6'):
        for line in (Path('/proc/net') / table).read_text().splitlines()[1:]:
            columns = line.split()
            port = int(columns[1].split(':')[-1], 16)
            if port in PORTS and (table.startswith('udp') or columns[3] == '0A'):
                raise RuntimeError('RequestedPortHasListener')
    for port in PORTS:
        kind = socket.SOCK_STREAM if port in (HA_PORT, HUB_PORT) else socket.SOCK_DGRAM
        for family, address in ((socket.AF_INET, '0.0.0.0'), (socket.AF_INET6, '::')):
            with socket.socket(family, kind) as sock:
                if family == socket.AF_INET6:
                    sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                sock.bind((address, port))


def preserved_inputs():
    base = REPO.parent
    expected = json.loads((DEFAULT_ROOT / 'preserved-input-hashes.json').read_text())
    return {'count': len(expected), 'all_unchanged': all(
        (base / name).is_file() and hashlib.sha256((base / name).read_bytes()).hexdigest() == digest
        for name, digest in expected.items())}


def main():
    os.umask(0o077)
    root = DEFAULT_ROOT
    if (root / 'manifest.json').exists():
        raise RuntimeError('RefuseRepeatExperiment')
    assert_ports_free()
    if not preserved_inputs()['all_unchanged']:
        raise RuntimeError('OriginalInputsChangedBeforeRun')
    subprocess.run([sys.executable, '/data/pi-agent/home/maintenance/pi1-storage-guard/check-space.py',
                    '--expected-gib', '0.25'], check=True)
    lab = Lab(root)
    lab.manifest['ports'] = sorted(PORTS)
    lab.manifest['preflight_all_ports_free_ipv4_ipv6'] = True
    lab.save()
    catalogue = REPO / 'fixtures/entity-types.json'
    profiles = json.loads(catalogue.read_text())['profiles']
    selected = [next(p for p in profiles if p['id'] == name) for name in ('fan', 'humidifier')]
    py = EXISTING / 'ha-runtime/bin/python'
    modules = EXISTING / 'hub-runtime/install/node_modules'
    hub_cli = modules / 'home-assistant-matter-hub/dist/backend/cli.js'
    node = '/usr/bin/node'
    hub_sha = hashlib.sha256(hub_cli.read_bytes()).hexdigest()
    if hub_sha != 'ac9599b1e45272181184a46e5a3a2dc72d8896601d34ceedc2253e8faaacfa82':
        raise RuntimeError('PinnedHubSourceMismatch')
    for name, target in [('node_modules', modules), ('controller.mjs', root / 'fan-mode.mjs')]:
        link = root / name
        if link.exists() or link.is_symlink():
            raise RuntimeError('RefuseExistingRuntimeLink')
        link.symlink_to(target, target_is_directory=name == 'node_modules')
    routes = [line.split() for line in Path('/proc/net/route').read_text().splitlines()[1:]]
    interface = next(row[0] for row in routes if row[1] == '00000000' and int(row[3], 16) & 1)
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1', SMARTLIFE_LAB_ROOT=str(lab.private),
               SMARTLIFE_ENTITY_CATALOGUE=str(catalogue), SMARTLIFE_HA_PORT=str(HA_PORT))
    summary = {'scope': 'independent_fan_mode_diagnostic_not_SmartLife',
               'topology': 'standalone_single_entity', 'profiles': [], 'started_at': time.time(),
               'source': {'ha': '2026.9.1', 'hub': '2.1.0', 'matter_js': '0.18.0', 'hub_cli_sha256': hub_sha},
               'network_changes': False, 'dependencies_installed': False,
               'matter_actuator_commands_sent': 0, 'ha_service_writes': 'bounded_fixture_services_per_profile',
               'ports_preflight_free': True, 'capacity_upper_bound_bytes': 268435456}
    batch = root / 'results'
    batch.mkdir(mode=0o700)
    try:
        lab.start('ha', [str(py), '-u', str(REPO / 'scripts/entity_lab_ha.py')], env, lab.private / 'ha.log')
        token_path = lab.private / 'ha-token'
        until(lambda: token_path.exists())
        token = token_path.read_text().strip()
        states = until(lambda: request(f'http://127.0.0.1:{HA_PORT}/api/states', token=token))
        ids = {state['entity_id'] for state in states}
        if not all(p['entity_id'] in ids for p in profiles):
            raise RuntimeError('CatalogueRegistrationIncomplete')
        summary['registered_catalogue_entities'] = len(profiles)
        initial = {state['entity_id']: state['state'] for state in states}
        summary['initial_selected_ha_states'] = {p['id']: initial[p['entity_id']] for p in selected}
        hub_env = env.copy()
        hub_env.update(HAMH_HOME_ASSISTANT_URL=f'http://127.0.0.1:{HA_PORT}',
                       HAMH_HOME_ASSISTANT_ACCESS_TOKEN=token,
                       HAMH_STORAGE_LOCATION=str(lab.private / 'hub-data'),
                       HAMH_HTTP_PORT=str(HUB_PORT), HAMH_HTTP_IP_WHITELIST='127.0.0.1',
                       HAMH_MDNS_NETWORK_INTERFACE=interface, HAMH_DISABLE_LOG_COLORS='true',
                       APP_VERSION='2.1.0', NODE_OPTIONS='--max-old-space-size=512')
        lab.start('hub', [node, str(hub_cli), 'start'], hub_env, lab.private / 'hub.log')
        base = f'http://127.0.0.1:{HUB_PORT}/api'
        until(lambda: request(base + '/matter') is not None)
        for index, profile in enumerate(selected):
            private_dir = lab.private / profile['id']
            private_dir.mkdir(mode=0o700)
            output = batch / (profile['id'] + '.json')
            result = {'profile': profile['id'], 'status': 'FAIL', 'scope': 'independent_protocol_only'}
            bridge_id = None
            controller_record = None
            try:
                port = MATTER_BASE + index * 2
                free_port(port, True)
                free_port(port + 1, True)
                bridge = request(base + '/matter/bridges', {
                    'name': 'Mode diagnostic ' + profile['id'], 'port': port,
                    'filter': {'include': [{'type': 'pattern', 'value': profile['entity_id']}], 'exclude': []},
                    'featureFlags': {'serverMode': True}})
                bridge_id = bridge['id']
                lab.manifest.setdefault('nodes', []).append({'profile': profile['id'], 'bridge_id': bridge_id,
                                                            'port': port, 'status': 'created'})
                lab.save()
                atomic_json(private_dir / 'bridge-created.json', bridge, private=True)
                def bridge_ready():
                    value = request(base + '/matter/bridges/' + bridge_id)
                    return value if value.get('status') == 'running' and value.get('deviceCount') == 1 and value.get('commissioning', {}).get('manualPairingCode') else None
                bridge = until(bridge_ready, 60)
                atomic_json(private_dir / 'bridge-ready.json', bridge, private=True)
                inp = {'profile': profile, 'private_dir': str(private_dir), 'token_path': str(token_path),
                       'ha_url': f'http://127.0.0.1:{HA_PORT}', 'interface': interface,
                       'controller_port': port + 1, 'manual_code': bridge['commissioning']['manualPairingCode']}
                input_path = private_dir / 'input.json'
                atomic_json(input_path, inp, private=True)
                controller_record = lab.start('controller-' + profile['id'],
                    [node, '--preserve-symlinks-main', str(root / 'controller.mjs'), str(input_path), str(output)],
                    env, private_dir / 'controller.log')
                child = lab.children[controller_record['pid']]
                try:
                    child.wait(timeout=120)
                except subprocess.TimeoutExpired:
                    lab.stop(controller_record)
                    if output.exists():
                        result = json.loads(output.read_text())
                    result.update(status='FAIL', error={'name': 'TimeoutError', 'code': 'PROFILE_WATCHDOG_120S'})
                else:
                    controller_record['status'] = 'stopped'
                    controller_record['exit_code'] = child.returncode
                    lab.save()
                    if output.exists():
                        result = json.loads(output.read_text())
                    else:
                        result['error'] = {'name': 'ControllerLaunchError', 'code': 'NO_RESULT'}
                    if child.returncode != 0:
                        result['status'] = 'FAIL'
                final = request(base + '/matter/bridges/' + bridge_id)
                result['hub_after'] = {'status': final.get('status'), 'device_count': final.get('deviceCount'),
                    'commissioned': final.get('commissioning', {}).get('isCommissioned', False),
                    'fabric_count': len(final.get('commissioning', {}).get('fabrics') or [])}
                if result['hub_after']['fabric_count'] != 1 or not result['hub_after']['commissioned']:
                    result['status'] = 'FAIL'
                    result['hub_commissioning_verification_failed'] = True
            except Exception as error:
                result.update(status='FAIL', error={'name': type(error).__name__, 'code': 'RUNNER_PROFILE_ERROR'})
                (private_dir / 'runner-error.txt').write_text(repr(error))
            finally:
                if controller_record and controller_record['status'] == 'running':
                    lab.stop(controller_record)
                if bridge_id:
                    try:
                        request(base + '/matter/bridges/' + bridge_id, method='DELETE')
                        try:
                            request(base + '/matter/bridges/' + bridge_id)
                        except urllib.error.HTTPError as error:
                            if error.code != 404:
                                raise
                        else:
                            raise RuntimeError('DeletedNodeStillReadable')
                        result['owned_bridge_deleted'] = True
                        result['deleted_node_get_404'] = True
                        lab.manifest['nodes'][-1]['status'] = 'deleted_verified_404'
                        lab.save()
                    except Exception as error:
                        result['owned_bridge_deleted'] = False
                        result['status'] = 'FAIL'
                        result['cleanup_error'] = type(error).__name__
                atomic_json(output, result, private=True)
                summary['profiles'].append({'id': profile['id'], 'status': result['status'],
                    'result': str(output.relative_to(root)), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest()})
                atomic_json(root / 'summary.json', summary, private=True)
                print(json.dumps({'profile': profile['id'], 'status': result['status'],
                    'mode_off_with_ha_on': result.get('mode_off_with_ha_on', False),
                    'samples': len(result.get('samples', [])),
                    'node_deleted_verified': result.get('deleted_node_get_404', False)}), flush=True)
                if bridge_id and not result.get('owned_bridge_deleted'):
                    raise RuntimeError('StopAfterUnverifiedNodeCleanup')
    except Exception as error:
        summary['error'] = {'name': type(error).__name__, 'code': 'RUNNER_ERROR'}
        (lab.private / 'runner-error.txt').write_text(repr(error))
    finally:
        summary['finished_at'] = time.time()
        summary['cleanup'] = lab.cleanup()
        active = []
        time_wait = []
        for table in ('tcp', 'tcp6', 'udp', 'udp6'):
            for line in (Path('/proc/net') / table).read_text().splitlines()[1:]:
                fields = line.split(); port = int(fields[1].split(':')[-1], 16)
                if port not in PORTS: continue
                if table.startswith('udp') or fields[3] == '0A': active.append({'table': table, 'port': port, 'state': fields[3]})
                elif fields[3] == '06': time_wait.append({'table': table, 'port': port})
        summary['cleanup']['task_port_listeners_remaining'] = active
        summary['cleanup']['tcp_time_wait'] = time_wait
        summary['cleanup']['all_owned_processes_gone'] = all(not (Path('/proc') / str(p['pid'])).exists() for p in lab.manifest['processes'])
        if active or not summary['cleanup']['all_owned_processes_gone']:
            summary['cleanup']['completed'] = False
        summary['preserved_inputs'] = preserved_inputs()
        summary['status'] = 'PASS' if len(summary['profiles']) == 2 and all(p['status'] == 'PASS' for p in summary['profiles']) and summary['cleanup']['completed'] and summary['preserved_inputs']['all_unchanged'] else 'FAIL'
        atomic_json(root / 'summary.json', summary, private=True)
        print(json.dumps({'status': summary['status'], 'profiles_completed': len(summary['profiles']),
                          'cleanup': summary['cleanup'], 'preserved_inputs': summary['preserved_inputs']}), flush=True)


if __name__ == '__main__':
    main()

