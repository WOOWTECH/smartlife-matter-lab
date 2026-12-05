"""Run the catalogue against existing local HA/Matter runtimes; never installs deps.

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

REPO = Path(__file__).resolve().parents[1]
EXISTING = Path('/data/pi-agent/home/work/matter-e2e-20261205')
DEFAULT_ROOT = REPO.parent / 'qa/entity-protocol-20261205'
OWNER = 'entity-protocol-20261205'
HA_PORT, HUB_PORT, MATTER_BASE = 19123, 19482, 16540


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
            'owner': OWNER, 'directories': [str(root)], 'processes': [], 'capacity_upper_bound_bytes': 536870912}
        if self.manifest.get('owner') != OWNER:
            raise RuntimeError('TaskOwnershipMismatch')
        self.children = {}
        self.save()

    def save(self):
        atomic_json(self.manifest_path, self.manifest)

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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    parser.add_argument('--profiles', help='Comma-separated catalogue IDs; default all')
    parser.add_argument('--keep-services', action='store_true', help='Keep owned HA/Hub for further profiles')
    parser.add_argument('--cleanup-only', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    if args.cleanup_only:
        lab = Lab(root); print(json.dumps(lab.cleanup())); return
    # Required immediately before each new batch of at most 0.5 GiB of QA data.
    subprocess.run([sys.executable, '/data/pi-agent/home/maintenance/pi1-storage-guard/check-space.py',
                    '--expected-gib', '0.5'], check=True)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    (root / 'private').mkdir(exist_ok=True, mode=0o700)
    lab = Lab(root)
    catalogue = REPO / 'fixtures/entity-types.json'
    profiles = json.loads(catalogue.read_text())['profiles']
    selected = set(args.profiles.split(',')) if args.profiles else {p['id'] for p in profiles}
    if selected - {p['id'] for p in profiles}:
        raise ValueError('UnknownProfile')
    py = EXISTING / 'ha-runtime/bin/python'
    modules = EXISTING / 'hub-runtime/install/node_modules'
    hub_cli = modules / 'home-assistant-matter-hub/dist/backend/cli.js'
    node = '/usr/bin/node'
    for source in ('entity_lab_ha.py', 'run_entity_protocol_matrix.py'):
        ast.parse((REPO / 'scripts' / source).read_text())
    subprocess.run([node, '--check', str(REPO / 'scripts/entity_protocol_matrix.mjs')], check=True)
    for name, target in [('node_modules', modules), ('controller.mjs', REPO / 'scripts/entity_protocol_matrix.mjs')]:
        link = root / name
        if link.is_symlink():
            if link.resolve() != target.resolve():
                raise RuntimeError('UnexpectedSymlinkTarget')
        elif link.exists():
            raise RuntimeError('RefuseReplaceExistingPath')
        else:
            link.symlink_to(target, target_is_directory=name == 'node_modules')
    # /proc avoids requiring an extra iproute executable in this existing runtime.
    routes = [line.split() for line in Path('/proc/net/route').read_text().splitlines()[1:]]
    interface = next(row[0] for row in routes if row[1] == '00000000' and int(row[3], 16) & 1)
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1', SMARTLIFE_LAB_ROOT=str(lab.private),
               SMARTLIFE_ENTITY_CATALOGUE=str(catalogue), SMARTLIFE_HA_PORT=str(HA_PORT))
    summary = {'scope': 'independent_protocol_only_not_SmartLife', 'profiles': [], 'started_at': time.time(),
               'source': {'ha': '2026.9.1', 'hub': '2.1.0', 'matter_js': '0.18.0',
                          'hub_cli_sha256': hashlib.sha256(hub_cli.read_bytes()).hexdigest()},
               'network_changes': False, 'dependencies_installed': False}
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    batch = root / 'runs' / stamp; batch.mkdir(parents=True)
    try:
        if not lab.running('ha'):
            free_port(HA_PORT)
            lab.start('ha', [str(py), '-u', str(REPO / 'scripts/entity_lab_ha.py')], env, lab.private / 'ha.log')
        token_path = lab.private / 'ha-token'
        until(lambda: token_path.exists())
        token = token_path.read_text().strip()
        states = until(lambda: request(f'http://127.0.0.1:{HA_PORT}/api/states', token=token))
        ids = {state['entity_id'] for state in states}
        if not all(p['entity_id'] in ids for p in profiles):
            raise RuntimeError('CatalogueRegistrationIncomplete')
        summary['registered_catalogue_entities'] = len(profiles)
        if not lab.running('hub'):
            free_port(HUB_PORT)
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
        for index, profile in enumerate(profiles):
            if profile['id'] not in selected:
                continue
            profile_dir = batch / profile['id']; profile_dir.mkdir()
            private_dir = lab.private / stamp / profile['id']; private_dir.mkdir(parents=True, mode=0o700)
            output = profile_dir / 'result.json'
            result = {'profile': profile['id'], 'entity_id': profile['entity_id'], 'status': 'FAIL',
                      'scope': 'independent_protocol_only', 'smartlife_app_tested': False}
            bridge_id = None
            controller_record = None
            try:
                port = MATTER_BASE + index * 2
                free_port(port, True); free_port(port + 1, True)
                bridge = request(base + '/matter/bridges', {'name': 'Protocol ' + profile['id'], 'port': port,
                    'filter': {'include': [{'type': 'pattern', 'value': profile['entity_id']}], 'exclude': []},
                    'featureFlags': {'serverMode': True}})
                bridge_id = bridge['id']
                atomic_json(private_dir / 'bridge-created.json', bridge, private=True)
                if profile['kind'] == 'lock':
                    request(base + '/entity-mappings/' + bridge_id + '/' + profile['entity_id'],
                            {'lockWithoutPin': True}, method='PUT')
                    request(base + '/matter/bridges/' + bridge_id + '/actions/restart', {})

                def bridge_ready():
                    value = request(base + '/matter/bridges/' + bridge_id)
                    return value if value.get('status') == 'running' and value.get('deviceCount') == 1 and value.get('commissioning', {}).get('manualPairingCode') else None

                bridge = until(bridge_ready, 60)
                atomic_json(private_dir / 'bridge-ready.json', bridge, private=True)
                inp = {'profile': profile, 'private_dir': str(private_dir), 'token_path': str(token_path),
                       'ha_url': f'http://127.0.0.1:{HA_PORT}', 'interface': interface,
                       'controller_port': port + 1, 'manual_code': bridge['commissioning']['manualPairingCode']}
                input_path = private_dir / 'input.json'; atomic_json(input_path, inp, private=True)
                argv = [node, '--preserve-symlinks-main', str(root / 'controller.mjs'), str(input_path), str(output)]
                controller_record = lab.start('controller-' + profile['id'], argv, env, private_dir / 'controller.log')
                child = lab.children[controller_record['pid']]
                try:
                    child.wait(timeout=300)
                except subprocess.TimeoutExpired:
                    lab.stop(controller_record)
                    if output.exists():
                        result = json.loads(output.read_text())
                    result.update(status='FAIL', error={'name': 'TimeoutError', 'code': 'PROFILE_WATCHDOG_300S'})
                    atomic_json(output, result)
                else:
                    controller_record['status'] = 'stopped'; controller_record['exit_code'] = child.returncode; lab.save()
                    if output.exists():
                        result = json.loads(output.read_text())
                    else:
                        result['error'] = {'name': 'ControllerLaunchError', 'code': 'NO_PUBLIC_RESULT'}
                        atomic_json(output, result)
                final_bridge = request(base + '/matter/bridges/' + bridge_id)
                result['hub_after'] = {'status': final_bridge.get('status'), 'device_count': final_bridge.get('deviceCount'),
                                       'commissioned': final_bridge.get('commissioning', {}).get('isCommissioned', False),
                                       'fabric_count': len(final_bridge.get('commissioning', {}).get('fabrics') or [])}
                if result['hub_after']['fabric_count'] != 1 or not result['hub_after']['commissioned']:
                    result['status'] = 'FAIL'
                    result['hub_commissioning_verification_failed'] = True
                atomic_json(output, result)
            except Exception as error:
                result['error'] = {'name': type(error).__name__, 'code': 'RUNNER_PROFILE_ERROR'}
                atomic_json(output, result)
                (private_dir / 'runner-error.txt').write_text(repr(error))
            finally:
                if controller_record and controller_record['status'] == 'running':
                    lab.stop(controller_record)
                if bridge_id:
                    try:
                        request(base + '/matter/bridges/' + bridge_id, method='DELETE')
                        result['owned_bridge_deleted'] = True
                    except Exception as error:
                        result['owned_bridge_deleted'] = False
                        result['cleanup_error'] = type(error).__name__
                    atomic_json(output, result)
                summary['profiles'].append({'id': profile['id'], 'status': result['status'],
                                            'result': str(output.relative_to(root))})
                atomic_json(batch / 'summary.json', summary)
                print(json.dumps({'profile': profile['id'], 'status': result['status'],
                                  'checks': len(result.get('checks', []))}), flush=True)
    finally:
        summary['finished_at'] = time.time()
        summary['cleanup'] = {'deferred_for_owned_followup': True} if args.keep_services else lab.cleanup()
        summary['status'] = 'PASS' if summary['profiles'] and all(p['status'] == 'PASS' for p in summary['profiles']) else 'FAIL'
        atomic_json(batch / 'summary.json', summary)
        atomic_json(root / 'latest-summary.json', summary)
        print(json.dumps({'summary': str(batch / 'summary.json'), 'status': summary['status'],
                          'profiles_completed': len(summary['profiles']), 'cleanup': summary['cleanup']}), flush=True)


if __name__ == '__main__':
    main()
