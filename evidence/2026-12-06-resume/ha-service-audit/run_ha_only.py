"""Owned one-HA fixture, no Hub/Matter/App. Never print credential/error bodies."""
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
import urllib.request

BASE = Path('/data/pi-agent/home/work/smartlife-github-lab-20261205')
ROOT = Path(__file__).resolve().parent
REPO = BASE / 'repo'
PYTHON = '/data/pi-agent/home/work/matter-e2e-20261205/ha-runtime/bin/python'
PORT = 21123
manifest = {'owner': 'service-audit-20261206', 'directories': [str(ROOT)], 'processes': [],
            'ha_port': PORT, 'hub_started': False, 'matter_started': False, 'app_started': False}
children = []


def write(name, data):
    target = ROOT / name
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.chmod(0o600)
    temporary.replace(target)


def identity(pid):
    p = Path('/proc') / str(pid)
    try:
        stat = (p / 'stat').read_text().split(') ', 1)[1].split()
        return {'start_ticks': stat[19], 'argv': (p / 'cmdline').read_bytes().split(b'\0')[:-1]}
    except FileNotFoundError:
        return None


def start(name, argv, env):
    log = open(ROOT / 'private' / (name + '.log'), 'wb')
    proc = subprocess.Popen(argv, env=env, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    ident = identity(proc.pid)
    if ident is None:
        raise RuntimeError('ProcessExitedBeforeManifest')
    record = {'name': name, 'pid': proc.pid, 'start_ticks': ident['start_ticks'], 'argv': argv, 'status': 'running'}
    children.append((proc, log, record, ident))
    manifest['processes'].append(record)
    write('manifest.json', manifest)
    return proc


def stop(child):
    proc, log, record, original = child
    if proc.poll() is None:
        now = identity(proc.pid)
        if now != original:
            raise RuntimeError('OwnedPidIdentityMismatch')
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(12)
        except subprocess.TimeoutExpired:
            if identity(proc.pid) != original:
                raise RuntimeError('OwnedPidIdentityMismatch')
            proc.kill()
            proc.wait(5)
    log.close()
    record.update(status='stopped', exit_code=proc.returncode, gone=identity(proc.pid) is None)
    write('manifest.json', manifest)


def http(token, endpoint, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(f'http://127.0.0.1:{PORT}/api/{endpoint}', body,
        {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.load(response)


def wait_for(fn, limit=20):
    until = time.monotonic() + limit
    while time.monotonic() < until:
        try:
            result = fn()
            if result:
                return result
        except (OSError, ValueError):
            pass
        time.sleep(0.1)
    raise TimeoutError('BoundedWaitFailed')


def main():
    (ROOT / 'private').mkdir(mode=0o700, exist_ok=False)
    gate = subprocess.run(['/usr/bin/python3', '/data/pi-agent/home/maintenance/pi1-storage-guard/check-space.py', '--expected-gib', '0.25'], capture_output=True, text=True, timeout=10)
    (ROOT / 'capacity-check.txt').write_text(gate.stdout)
    if gate.returncode:
        raise RuntimeError('CapacityGateRejected')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', PORT))
    original_catalogue = REPO / 'fixtures/entity-types.json'
    profiles = json.loads(original_catalogue.read_text())['profiles']
    selected = next(p for p in profiles if p['id'] == 'fan')
    write('catalogue.json', {'profiles': [selected]})
    report = {'scope': 'HA-only native fixture validates passive WS event audit, no Hub/Matter/App',
        'status': 'STARTED', 'ha_version': '2026.9.1', 'node_version': '22.23.5',
        'entity_id': selected['entity_id'], 'ha_commands': [], 'started_at': time.time()}
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', SMARTLIFE_LAB_ROOT=str(ROOT / 'private'),
        SMARTLIFE_ENTITY_CATALOGUE=str(ROOT / 'catalogue.json'), SMARTLIFE_HA_PORT=str(PORT))
    try:
        start('ha', [PYTHON, '-u', str(REPO / 'scripts/entity_lab_ha.py')], env)
        token_path = ROOT / 'private/ha-token'
        wait_for(lambda: token_path.exists())
        token = token_path.read_text().strip()
        wait_for(lambda: http(token, 'states/fan.lab_speed').get('state') == 'off')
        audit = start('audit', ['/usr/bin/node', str(REPO / 'scripts/entity_service_audit.mjs'),
            '--catalogue', str(original_catalogue), '--profile', 'fan', '--token-file', str(token_path),
            '--port', str(PORT), '--output', str(ROOT / 'events.jsonl'), '--ready', str(ROOT / 'ready.json'),
            '--duration', '30'], env)
        ready = wait_for(lambda: json.loads((ROOT / 'ready.json').read_text()).get('ready'))
        report['ready_before_services'] = ready
        for service, data, expected in [('turn_on', {'percentage': 75}, 'on'), ('turn_off', {}, 'off')]:
            command = {'domain': 'fan', 'service': service, 'service_data': data, 'at': time.time()}
            http(token, 'services/fan/' + service, {'entity_id': 'fan.lab_speed', **data})
            state = wait_for(lambda: (s if (s := http(token, 'states/fan.lab_speed'))['state'] == expected else None))
            command['ha_state_after'] = {'state': state['state'], 'percentage': state['attributes'].get('percentage')}
            report['ha_commands'].append(command)
            time.sleep(0.3)
        wait_for(lambda: len([x for x in (ROOT / 'events.jsonl').read_text().splitlines() if json.loads(x).get('event_type') == 'state_changed']) >= 2, 5)
        stop(children[-1])
        assert audit.returncode == 0
        lines = [json.loads(x) for x in (ROOT / 'events.jsonl').read_text().splitlines()]
        calls = [x for x in lines if x.get('event_type') == 'call_service']
        states = [x for x in lines if x.get('event_type') == 'state_changed']
        report['call_service_events'] = len(calls)
        report['state_changed_events'] = len(states)
        report['call_service_observed'] = len(calls) == 2
        report['context_matches'] = [{
            'service': c['service'], 'context_id': c['context'].get('id'),
            'matching_new_states': [s['new_state']['state'] for s in states if s['context'].get('id') == c['context'].get('id')]
        } for c in calls]
        report['status'] = 'EVENTS_OBSERVED' if len(calls) == len(states) == 2 else 'EVENT_SIGNAL_INCOMPLETE'
        report['limits'] = ['call_service is invocation, not execution-success proof', 'Context correlation is not proof of App or Matter origin', 'No new Smart Life, Hub, Matter or physical-device execution']
        assert token not in (ROOT / 'events.jsonl').read_text()
        assert token not in (ROOT / 'ready.json').read_text()
    except Exception as error:
        report['status'] = 'FAILED'
        report['error'] = type(error).__name__
    finally:
        cleanup_errors = []
        for child in reversed(children):
            try:
                stop(child)
            except Exception as error:
                cleanup_errors.append(type(error).__name__)
        remaining = []
        time_wait = []
        for table in ('tcp', 'tcp6', 'udp', 'udp6'):
            for line in Path('/proc/net/' + table).read_text().splitlines()[1:]:
                cells = line.split()
                if int(cells[1].split(':')[1], 16) == PORT:
                    if cells[3] == '06': time_wait.append({'table': table, 'port': PORT})
                    elif cells[3] in ('0A', '07'): remaining.append({'table': table, 'state': cells[3], 'port': PORT})
        cleanup = {'all_owned_pids_gone': all(identity(c[0].pid) is None for c in children),
            'listeners_remaining': remaining, 'tcp_time_wait': time_wait, 'errors': cleanup_errors}
        cleanup['completed'] = cleanup['all_owned_pids_gone'] and not remaining and not cleanup_errors
        manifest['cleanup'] = cleanup
        write('manifest.json', manifest)
        report['cleanup'] = cleanup
        report['finished_at'] = time.time()
        report['source_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [REPO / 'scripts/entity_service_audit.mjs', REPO / 'tests/check_entity_service_audit.mjs', REPO / 'scripts/entity_lab_ha.py', original_catalogue]}
        write('report.json', report)
        print(json.dumps({'status': report['status'], 'call_service_events': report.get('call_service_events'), 'state_changed_events': report.get('state_changed_events'), 'cleanup': cleanup['completed']}))
    return 0 if report['status'] == 'EVENTS_OBSERVED' and cleanup['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
