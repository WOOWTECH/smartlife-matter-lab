"""H4: every fallback cleanup step runs and is recorded; one bad profile never skips the next."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace
import json
import os
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run_entity_app_batch as subject

with TemporaryDirectory(prefix='cleanup-steps-') as temp:
    repo = Path(temp)
    for key, relay_manifest in (('broken', '{not json'), ('leak', '{}')):
        work = repo / 'runtime/entity-app-batch' / key
        for folder in ('runtime/matter', 'runtime/android-controller', 'artifacts'):
            (work / folder).mkdir(parents=True, exist_ok=True)
        (work / 'runtime/matter/processes.json').write_text('{}')
        (work / 'runtime/android-controller/dns-relay-process.json').write_text(relay_manifest)
        (work / 'artifacts/guest-dns-relay.json').write_text('{"cleanup_status":"unverified"}')
    called = []
    def fake_run(argv, **kwargs):
        script = Path(argv[1]).name
        called.append((Path(kwargs['cwd']).parent.name, script))
        if script == 'android_dns_relay.py':
            raise subprocess.CalledProcessError(1, argv)
        (Path(kwargs['cwd']) / 'artifacts/matter-cleanup.json').write_text('{"status":"stopped"}')
        return SimpleNamespace(returncode=0)
    with patch.object(subject.Path, 'cwd', return_value=repo), \
         patch.object(subject, 'catalogue', return_value=[{'id': 'broken'}, {'id': 'leak'}]), \
         patch.object(subject.subprocess, 'run', side_effect=fake_run), \
         patch.object(sys, 'argv', ['batch', '--cleanup-only']), \
         patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'GITHUB_RUN_ID': '123'}):
        assert subject.main() == 2
    result = json.loads((repo / 'artifacts/entity-types/final-cleanup.json').read_text())
    broken, leak = result['profiles']
    assert broken['profile'] == 'broken' and broken['verified'] is False
    # Malformed relay manifest = unverified: both stops still run, failure preserved.
    assert broken['errors'][0] == {'stage': 'read_dns-relay-process.json', 'error_type': 'JSONDecodeError'}
    assert ('broken', 'android_dns_relay.py') in called and ('broken', 'matter_stack.py') in called
    assert broken['relay_verified'] is False and broken['stack_verified'] is True
    # The later profile is still processed: relay failure, then host stop still runs.
    assert ('leak', 'android_dns_relay.py') in called and ('leak', 'matter_stack.py') in called
    assert leak['steps'] == [{'script': 'android_dns_relay.py', 'error_type': 'CalledProcessError', 'exit_code': 1},
                             {'script': 'matter_stack.py', 'exit_code': 0}]
    assert leak['stack_verified'] is True and leak['relay_verified'] is False and leak['verified'] is False
    assert result['all_verified'] is False

print('PASS cleanup steps: per-step results recorded; malformed profile does not skip later cleanup')
