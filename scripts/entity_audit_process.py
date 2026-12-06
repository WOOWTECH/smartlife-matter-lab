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


def new_record(pid, repo, work, output, key):
    # /proc/cmdline may briefly be empty immediately after exec. Bind the
    # intended command now, then require its live exact identity after ACKs.
    identity = process_identity(pid)
    if identity is None:
        raise RuntimeError('AuditExitedBeforeManifest')
    return {'pid':pid,'script':'entity_service_audit.mjs','status':'running',
            'start_ticks':identity['start_ticks'],'argv':audit_argv(repo,work,output,key),
            'cwd':str(work)}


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


def diagnostics(work, run, key):
    """Persist comparisons only; never arbitrary argv, paths or token content."""
    report = {'profile':key,'at':time.time()}
    try:
        m=json.loads((work/'runtime/batch-processes.json').read_text())
        entries=[x for x in m.get('processes',[]) if x.get('script')=='entity_service_audit.mjs']
        report['manifest_checks']={'owner_run':m.get('owner_run')==run,'profile':m.get('profile')==key,
            'working_directory':m.get('working_directory')==str(work),
            'artifact_directory':m.get('artifact_directory')==str((work/'artifacts').resolve()),
            'one_audit_entry':len(entries)==1}
        if len(entries)!=1:return report
        entry=entries[0]
        expected=audit_argv((work/'scripts').resolve().parent,work,(work/'artifacts').resolve(),key)
        got=entry.get('argv')
        report['entry_checks']={'argv':got==expected,'cwd':entry.get('cwd')==str(work),
            'start_ticks':str(entry.get('start_ticks','')).isdigit(),
            'pid':type(entry.get('pid')) is int and entry['pid']>1}
        if isinstance(got,list):
            report['argv_length']=len(got)
            report['argv_mismatch_positions']=[i for i in range(min(64,max(len(got),len(expected))))
                if (got[i] if i<len(got) else None)!=(expected[i] if i<len(expected) else None)]
        if report['entry_checks']['pid']:
            live=process_identity(entry['pid'])
            report['process_alive']=live is not None
            if live is not None:
                report['live_checks']={k:live[k]==entry.get(k) for k in ('start_ticks','argv','cwd')}
        try:
            owned_record(work,run,key)
            report['ownership_valid']=True
        except RuntimeError as error:
            report['ownership_valid']=False
            if str(error) in ('AuditManifestOwnershipMismatch','AuditProcessOwnershipMismatch'):
                report['ownership_error']=str(error)
    except Exception as error:
        report['diagnostic_error_type']=type(error).__name__
    return report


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
