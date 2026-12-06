"""An unavailable ADB/proc read is not evidence that the owned process exited."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import android_dns_relay as subject


class CleanupEvidence(unittest.TestCase):
    def test_proc_disappears_during_read_requires_later_positive_absence(self):
        for recover in (True, False):
            with self.subTest(recover=recover), TemporaryDirectory(prefix='dns-proc-race-') as temp:
                manifest, out = Path(temp)/'manifest.json', Path(temp)/'report.json'
                script = subject.GUEST_ROOT+'/android_dns_relay.mjs'
                manifest.write_text(json.dumps({'owner_run':'42', 'case':'fan', 'pid':123,
                    'serial':'emulator-5554', 'guest_script':script, 'adb_reverse':None}))
                probes = 0
                signals = []
                def adb(*args, **kwargs):
                    nonlocal probes
                    if args == ('get-state',):
                        return SimpleNamespace(returncode=0, stdout='device\n')
                    if len(args) == 2 and '/proc/123' in args[1]:
                        probes += 1
                        if probes == 1:
                            return SimpleNamespace(returncode=0, stdout='WOOW_PRESENT\nnode\0'+script+'\0')
                        if probes == 2 or not recover:
                            return SimpleNamespace(returncode=1, stdout='WOOW_PRESENT\n')
                        return SimpleNamespace(returncode=0, stdout='WOOW_ABSENT\n')
                    if args[:2] == ('shell', 'kill'):
                        signals.append(args)
                        return SimpleNamespace(returncode=0, stdout='')
                    if args[:2] == ('shell', 'cat'):
                        return SimpleNamespace(returncode=0, stdout='{"pid":123,"status":"stopped"}')
                    raise AssertionError(args)
                with patch.dict(os.environ, {'GITHUB_RUN_ID':'42', 'SMARTLIFE_ENTITY_PROFILE':'fan'}), \
                     patch.object(subject, 'MANIFEST', manifest), patch.object(subject, 'OUT', out), \
                     patch.object(subject, 'adb', adb), patch.object(subject.time, 'sleep', lambda _: None):
                    verified = subject.stop()
                report = json.loads(out.read_text())
                self.assertIs(verified, recover)
                self.assertIs(report['process_exit_observed'], recover)
                self.assertEqual(signals, [('shell','kill','-TERM','123')])
                errors = [e for e in report['cleanup_errors'] if e['stage']=='process_probe']
                self.assertTrue(errors, 'Transient probe errors must remain in evidence')
                self.assertIs(all(e.get('resolved_by_positive_absence') is True for e in errors), recover)

    def test_proof_requires_current_run_case_and_all_required_fields(self):
        manifest = {'owner_run':'42', 'case':'fan', 'adb_reverse':{'remote':'tcp:18887','local':'tcp:18888'}}
        report = {'cleanup_status':'verified', 'cleanup_owner_run':'42', 'cleanup_case':'fan',
                  'process_exit_observed':True, 'adb_reverse_removed_verified':True}
        self.assertTrue(subject.cleanup_verified(report, manifest))
        for field in report:
            with self.subTest(missing=field):
                changed = dict(report)
                del changed[field]
                self.assertFalse(subject.cleanup_verified(changed, manifest))
        for field, value in [('cleanup_owner_run','another-run'), ('cleanup_case','humidifier')]:
            changed = {**report, field:value}
            self.assertFalse(subject.cleanup_verified(changed, manifest))

    def check_failure(self, timeout=False):
        with TemporaryDirectory(prefix='dns-cleanup-evidence-') as temp:
            root = Path(temp)
            manifest, out = root/'manifest.json', root/'report.json'
            manifest.write_text(json.dumps({'owner_run': '42', 'case': 'fan',
                'pid': 123, 'serial': 'emulator-5554',
                'guest_script': subject.GUEST_ROOT+'/android_dns_relay.mjs',
                'reverse_created': True,
                'adb_reverse': {'remote': 'tcp:18887', 'local': 'tcp:18888'}}))
            out.write_text('{"status":"active","guest":{"pid":123}}')
            calls = []
            def adb(*args, serial=None, **kwargs):
                self.assertEqual(serial, 'emulator-5554')
                calls.append(args)
                if args == ('get-state',):
                    if timeout:
                        raise subprocess.TimeoutExpired(['adb', 'get-state'], 8)
                    return SimpleNamespace(returncode=0, stdout='device\n', stderr='')
                if args == ('reverse', '--list'):
                    return SimpleNamespace(returncode=0, stdout='', stderr='')
                if args[:1] == ('shell',):
                    return SimpleNamespace(returncode=1, stdout='', stderr='device offline')
                raise AssertionError(args)
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '42', 'SMARTLIFE_ENTITY_PROFILE': 'fan'}), \
                 patch.object(subject, 'MANIFEST', manifest), patch.object(subject, 'OUT', out), \
                 patch.object(subject, 'adb', adb), patch.object(subject.time, 'sleep', lambda _: None):
                try:
                    subject.stop()
                except (RuntimeError, subprocess.TimeoutExpired):
                    pass
            report = json.loads(out.read_text())
            self.assertIs(report.get('process_exit_observed'), False,
                'Unreadable ADB state/proc must not become a positive exit observation')
            self.assertEqual(report.get('cleanup_status'), 'unverified')
            self.assertTrue(report.get('cleanup_errors'), 'Failure must leave stage-specific evidence')
            self.assertFalse(any('kill' in args for args in calls), 'Never signal an unidentified PID')

    def test_adb_proc_failure_is_not_process_exit(self):
        self.check_failure()

    def test_adb_timeout_leaves_explicit_unverified_report(self):
        self.check_failure(timeout=True)

    def test_positive_absence_foreign_pid_and_forced_exit(self):
        for scenario in ('absent', 'foreign', 'term', 'kill'):
            with self.subTest(scenario=scenario), TemporaryDirectory(prefix='dns-cleanup-proof-') as temp:
                root = Path(temp)
                manifest, out = root/'manifest.json', root/'report.json'
                script = subject.GUEST_ROOT+'/android_dns_relay.mjs'
                manifest.write_text(json.dumps({'owner_run': '42', 'case': 'fan',
                    'pid': 123, 'serial': 'emulator-5554', 'guest_script': script,
                    'reverse_created': True,
                    'adb_reverse': {'remote': 'tcp:18887', 'local': 'tcp:18888'}}))
                calls = []
                running = scenario != 'absent'
                mapping = True
                def adb(*args, serial=None, **kwargs):
                    nonlocal running, mapping
                    self.assertEqual(serial, 'emulator-5554')
                    calls.append(args)
                    text = ''
                    if args == ('get-state',):
                        text = 'device\n'
                    elif args[:1] == ('shell',) and len(args) == 2 and '/proc/123' in args[1]:
                        text = ('WOOW_PRESENT\nnode\0'+script+('.backup' if scenario=='foreign' else '')+'\0'
                                if running else 'WOOW_ABSENT\n')
                    elif args[:2] == ('shell', 'kill'):
                        self.assertNotEqual(scenario, 'foreign')
                        if args[2] == '-KILL' or scenario == 'term':
                            running = False
                    elif args[:2] == ('shell', 'cat'):
                        text = json.dumps({'pid': 123, 'status': 'active' if running else 'stopped'})
                    elif args == ('reverse', '--list'):
                        text = 'emulator-5554 tcp:18887 tcp:18888\n' if mapping else ''
                    elif args == ('reverse', '--remove', 'tcp:18887'):
                        mapping = False
                    else:
                        raise AssertionError(args)
                    return SimpleNamespace(returncode=0, stdout=text, stderr='')
                with patch.dict(os.environ, {'GITHUB_RUN_ID':'42', 'SMARTLIFE_ENTITY_PROFILE':'fan'}), \
                     patch.object(subject, 'MANIFEST', manifest), patch.object(subject, 'OUT', out), \
                     patch.object(subject, 'adb', adb), patch.object(subject.time, 'sleep', lambda _: None):
                    verified = subject.stop()
                report = json.loads(out.read_text())
                self.assertIs(verified, scenario != 'foreign')
                self.assertIs(report['process_exit_observed'], scenario != 'foreign')
                self.assertIs(report['force_killed'], scenario == 'kill')
                self.assertTrue(report['adb_reverse_removed_verified'])
                if scenario == 'foreign':
                    self.assertFalse(any('kill' in args for args in calls))


if __name__ == '__main__':
    unittest.main()
