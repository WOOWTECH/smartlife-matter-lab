"""Identity checks and bounded cleanup for the optional task-owned HA observer."""
from pathlib import Path
import json
import os
import signal
import time


def audit_argv(repo, work, output, key):
    return ['node', str(repo / 'scripts/entity_service_audit.mjs'),
            '--catalogue', str(repo / 'fixtures/entity-types.json'), '--profile', key,
            '--token-file', str(work / 'runtime/matter/ha-token'), '--port', '18123',
            '--output', str(output / 'ha-service-events.jsonl'),
            '--ready', str(output / 'ha-service-audit.json'), '--duration', '660']


def process_identity(pid):
    root = Path('/proc') / str(pid)
    try:
        stat = (root / 'stat').read_text().rsplit(')', 1)[1].split()
        return {'start_ticks': stat[19],
                'argv': [v.decode() for v in (root / 'cmdline').read_bytes().split(b'\0') if v],
                'cwd': str((root / 'cwd').resolve(strict=True))}
    except FileNotFoundError:
        if not root.exists():
            return None
        raise RuntimeError('AuditIdentityUnreadable')


def owned_record(work, run, key):
    file = work / 'runtime/batch-processes.json'
    if not file.exists():
        return None
    m = json.loads(file.read_text())
    entries = [x for x in m.get('processes', []) if x.get('script') == 'entity_service_audit.mjs']
    if not entries:
        return None
    output = (work / 'artifacts').resolve()
    repo = (work / 'scripts').resolve().parent
    if (len(entries) != 1 or m.get('owner_run') != run or m.get('profile') != key
            or m.get('working_directory') != str(work) or m.get('artifact_directory') != str(output)):
        raise RuntimeError('AuditManifestOwnershipMismatch')
    entry = entries[0]
    if (type(entry.get('pid')) is not int or entry['pid'] <= 1
            or not str(entry.get('start_ticks', '')).isdigit()
            or entry.get('argv') != audit_argv(repo, work, output, key)
            or entry.get('cwd') != str(work)):
        raise RuntimeError('AuditProcessOwnershipMismatch')
    return entry


def identity_matches(entry):
    current = process_identity(entry['pid'])
    if current is None:
        return False
    if any(current[k] != entry[k] for k in ('start_ticks', 'argv', 'cwd')):
        raise RuntimeError('AuditProcessIdentityChanged')
    return True


def require_ready(work, run, key, entity):
    entry = owned_record(work, run, key)
    if entry is None or not identity_matches(entry):
        raise RuntimeError('HaServiceAuditLostBeforeApp')
    meta = json.loads((work / 'artifacts/ha-service-audit.json').read_text())
    if (meta.get('pid') != entry['pid'] or meta.get('profile') != key
            or meta.get('entity_id') != entity or meta.get('port') != 18123
            or not all(meta.get(k) is True for k in ('connected', 'authenticated', 'subscribed', 'ready'))
            or meta.get('closed') is not False or meta.get('failed') is not False
            or set(meta.get('subscriptions', [])) != {'call_service', 'state_changed'}):
        raise RuntimeError('HaServiceAuditLostBeforeApp')
    return {'ready': True, 'pid': entry['pid'], 'profile': key,
            'subscriptions': meta['subscriptions'], 'identity_verified': True}


def cleanup_owned_audit(work, run, key):
    result = {'required': False, 'process_exit_observed': False, 'force_killed': False, 'errors': []}
    try:
        entry = owned_record(work, run, key)
        if entry is None:
            result.update(process_exit_observed=True)
            return result
        result['required'] = True
        for sig, seconds in ((signal.SIGTERM, 4), (signal.SIGKILL, 2)):
            if not identity_matches(entry):
                break
            try:
                os.kill(entry['pid'], sig)
                result['force_killed'] = sig == signal.SIGKILL
            except ProcessLookupError:
                pass
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline and identity_matches(entry):
                time.sleep(0.1)
        result['process_exit_observed'] = not identity_matches(entry)
    except Exception as error:
        result['errors'].append({'error_type': type(error).__name__})
    return result
