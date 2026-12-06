"""ADB failure must not skip owned host cleanup or become a false PASS."""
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

for failure in ('exit', 'timeout', 'unverified', 'missing_reverse_evidence'):
    with TemporaryDirectory(prefix='cleanup-fallback-') as temp:
        repo = Path(temp)
        work = repo / 'runtime/entity-app-batch/leak'
        for folder in ('runtime/matter', 'runtime/android-controller', 'artifacts'):
            (work / folder).mkdir(parents=True, exist_ok=True)
        (work / 'runtime/matter/processes.json').write_text('{}')
        (work / 'runtime/android-controller/dns-relay-process.json').write_text('{}')
        (work / 'artifacts/guest-dns-relay.json').write_text('{"cleanup_status":"unverified"}')
        if failure == 'missing_reverse_evidence':
            (work / 'artifacts/guest-dns-relay.json').write_text('{"process_exit_observed":true}')
        original_relay=(work / 'artifacts/guest-dns-relay.json').read_bytes()
        original = {'cases': [{'cleanup_verified': False}]}
        (repo / 'artifacts/entity-types').mkdir(parents=True)
        raw = repo / 'artifacts/entity-types/batch.json'
        raw.write_text(json.dumps(original))
        called = []
        def fake_run(argv, **kwargs):
            script = Path(argv[1]).name
            called.append(script)
            if script == 'android_dns_relay.py':
                if failure == 'exit':
                    raise subprocess.CalledProcessError(1, argv)
                if failure == 'timeout':
                    raise subprocess.TimeoutExpired(argv, 30)
            if script == 'matter_stack.py':
                (Path(kwargs['cwd']) / 'artifacts/matter-cleanup.json').write_text('{"status":"stopped"}')
            return SimpleNamespace(returncode=0)
        with patch.object(subject.Path, 'cwd', return_value=repo), \
             patch.object(subject, 'catalogue', return_value=[{'id': 'leak'}]), \
             patch.object(subject.subprocess, 'run', side_effect=fake_run), \
             patch.object(sys, 'argv', ['batch', '--cleanup-only']), \
             patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'GITHUB_RUN_ID': '123'}):
            assert subject.main() == 2
        assert called == ['android_dns_relay.py', 'matter_stack.py']
        result = json.loads((repo / 'artifacts/entity-types/final-cleanup.json').read_text())
        assert result['all_verified'] is False
        assert result['profiles'][0]['stack_verified'] is True
        assert result['profiles'][0]['relay_verified'] is False
        assert json.loads(raw.read_text()) == original
        assert (work / 'artifacts/guest-dns-relay.json').read_bytes()==original_relay
        assert result['profiles'][0]['fallback_evidence_sha256']

print('PASS cleanup fallback: relay exit/timeout/unverified still stop host stack; failure and original batch preserved')
