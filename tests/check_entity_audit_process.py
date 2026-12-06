"""Reject stale/foreign observers at launch and during fallback cleanup."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import json
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import entity_audit_process as subject
import run_entity_app_batch as batch_runner


class AuditOwnership(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix='entity-audit-ownership-')
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        (self.repo / 'scripts').mkdir()
        self.work = self.repo / 'runtime/fan'
        (self.work / 'runtime').mkdir(parents=True)
        (self.work / 'scripts').symlink_to(self.repo / 'scripts')
        self.output = self.repo / 'artifacts/fan'
        self.output.mkdir(parents=True)
        (self.work / 'artifacts').symlink_to(self.output)
        self.entry = {'script':'entity_service_audit.mjs','pid':987654321,
                      'start_ticks':'1234','cwd':str(self.work),
                      'argv':subject.audit_argv(self.repo,self.work,self.output,'fan')}
        self.manifest = {'owner_run':'123','profile':'fan','working_directory':str(self.work),
                         'artifact_directory':str(self.output),'processes':[self.entry]}
        self.meta = {'pid':self.entry['pid'],'profile':'fan','entity_id':'fan.lab_speed','port':18123,
                     'connected':True,'authenticated':True,'subscribed':True,'ready':True,
                     'closed':False,'failed':False,'subscriptions':['call_service','state_changed']}
        self.save()

    def save(self):
        (self.work / 'runtime/batch-processes.json').write_text(json.dumps(self.manifest))
        (self.output / 'ha-service-audit.json').write_text(json.dumps(self.meta))

    def identity(self):
        return {k:self.entry[k] for k in ('start_ticks','argv','cwd')}

    def test_live_identity_and_both_subscriptions_required_at_launch(self):
        with patch.object(subject,'process_identity',return_value=self.identity()):
            self.assertTrue(subject.require_ready(self.work,'123','fan','fan.lab_speed')['identity_verified'])
            for key,value in [('ready',False),('failed',True),('pid',1),('subscriptions',['state_changed'])]:
                with self.subTest(key=key):
                    original=self.meta[key];self.meta[key]=value;self.save()
                    with self.assertRaises(RuntimeError):subject.require_ready(self.work,'123','fan','fan.lab_speed')
                    self.meta[key]=original

    def test_gone_or_reused_pid_rejected_at_launch(self):
        for value in (None,{**self.identity(),'start_ticks':'9999'}):
            with self.subTest(value=value),patch.object(subject,'process_identity',return_value=value):
                with self.assertRaises(RuntimeError):subject.require_ready(self.work,'123','fan','fan.lab_speed')

    def test_foreign_owner_or_identity_never_signalled(self):
        changes=[('owner_run','999'),('profile','lock'),('working_directory','/tmp/foreign')]
        for key,value in changes:
            with self.subTest(key=key),patch.object(subject.os,'kill') as kill:
                original=self.manifest[key];self.manifest[key]=value;self.save()
                r=subject.cleanup_owned_audit(self.work,'123','fan')
                self.assertFalse(r['process_exit_observed']);self.assertTrue(r['errors']);kill.assert_not_called()
                self.manifest[key]=original;self.save()
        for key,value in [('start_ticks','9999'),('argv',['node','foreign']),('cwd','/tmp/foreign')]:
            with self.subTest(key=key),patch.object(subject,'process_identity',return_value={**self.identity(),key:value}),patch.object(subject.os,'kill') as kill:
                r=subject.cleanup_owned_audit(self.work,'123','fan')
                self.assertFalse(r['process_exit_observed']);self.assertTrue(r['errors']);kill.assert_not_called()

    def test_owned_process_signalled_and_absence_observed(self):
        identity=self.identity()
        with patch.object(subject,'process_identity',side_effect=[identity,None,None,None]),patch.object(subject.os,'kill') as kill:
            r=subject.cleanup_owned_audit(self.work,'123','fan')
            self.assertTrue(r['process_exit_observed']);self.assertFalse(r['force_killed']);self.assertFalse(r['errors'])
            kill.assert_called_once_with(self.entry['pid'],subject.signal.SIGTERM)

    def test_already_absent_never_signalled(self):
        with patch.object(subject,'process_identity',return_value=None),patch.object(subject.os,'kill') as kill:
            self.assertTrue(subject.cleanup_owned_audit(self.work,'123','fan')['process_exit_observed'])
            kill.assert_not_called()

    def test_real_proc_identity_is_exact(self):
        identity=subject.process_identity(os.getpid())
        self.assertTrue(identity['start_ticks'].isdigit())
        self.assertEqual(identity['cwd'],str(Path.cwd().resolve()))
        self.assertTrue(identity['argv'])

    def test_empty_startup_cmdline_does_not_poison_expected_manifest_identity(self):
        with patch.object(subject,'process_identity',return_value={
                'start_ticks':'1234','argv':[],'cwd':str(self.work)}):
            entry=subject.new_record(self.entry['pid'],self.repo,self.work,self.output,'fan')
        self.assertEqual(entry['argv'],subject.audit_argv(self.repo,self.work,self.output,'fan'))
        self.assertEqual(entry['start_ticks'],'1234')
        self.manifest['processes']=[entry];self.save()
        with patch.object(subject,'process_identity',return_value=self.identity()):
            self.assertTrue(subject.require_ready(self.work,'123','fan','fan.lab_speed')['ready'])

    def test_identity_diagnostic_persists_comparisons_not_untrusted_argv(self):
        canary='UNTRUSTED_PRIVATE_ARG_VALUE'
        self.entry['argv']=[canary];self.save()
        with patch.object(subject,'process_identity',return_value=self.identity()):
            result=subject.diagnostics(self.work,'123','fan')
        self.assertFalse(result['ownership_valid'])
        self.assertFalse(result['entry_checks']['argv'])
        self.assertTrue(result['argv_mismatch_positions'])
        self.assertNotIn(canary,json.dumps(result))

    def test_final_cleanup_cannot_skip_unverified_audit_when_stack_already_stopped(self):
        # Exercise the fallback's early-skip boundary, not only the PID helper.
        work=self.repo / 'runtime/entity-app-batch/fan'
        (work / 'runtime/matter').mkdir(parents=True)
        (work / 'artifacts').mkdir()
        (work / 'runtime/matter/processes.json').write_text('{}')
        (work / 'artifacts/matter-cleanup.json').write_text('{"status":"stopped"}')
        with patch.object(batch_runner.Path,'cwd',return_value=self.repo), \
             patch.object(batch_runner,'catalogue',return_value=[{'id':'fan'}]), \
             patch.object(batch_runner,'cleanup_owned_audit',return_value={
                 'required':True,'process_exit_observed':False,'force_killed':False,
                 'errors':[{'error_type':'RuntimeError'}]}), \
             patch.object(batch_runner.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as run, \
             patch.dict(os.environ,{'GITHUB_ACTIONS':'true','GITHUB_RUN_ID':'123'}), \
             patch.object(sys,'argv',['batch','--cleanup-only']):
            self.assertEqual(batch_runner.main(),2)
            self.assertEqual(run.call_count,0)  # Already verified resources stay immutable.
        report=json.loads((self.repo / 'artifacts/entity-types/final-cleanup.json').read_text())
        self.assertFalse(report['all_verified'])
        self.assertFalse(report['profiles'][0]['ha_service_audit']['process_exit_observed'])


if __name__ == '__main__':
    main()
