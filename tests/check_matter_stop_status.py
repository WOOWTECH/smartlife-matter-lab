"""Offline regression for actual post-stop status and exact container ownership.

Runs matter_stack.stop with mocked subprocess calls; never invokes Docker.
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location('matter_stack_stop_under_test', SCRIPTS / 'matter_stack.py')
stack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stack)

RUN = '20261206'
NAME = 'woow-smartlife-hub-' + RUN
CONTAINER_ID = 'a' * 64


def inspected(*, owner=RUN, identity=CONTAINER_ID, running=False, exit_code=0):
    return {'Id': identity, 'Config': {'Labels': {'woow.smartlife.run': owner},
                                     'Env': ['PRIVATE_CANARY=not-for-public-output']},
            'State': {'Running': running, 'ExitCode': exit_code}}


class StopStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'runtime'
        self.out = Path(self.temp.name) / 'artifacts'
        self.root.mkdir(); self.out.mkdir()
        (self.root / 'processes.json').write_text(json.dumps({'run': RUN, 'containers': [NAME]}))
        (self.out / 'matter-stack.json').write_text('{}')
        self.calls = []
        self.inspect_count = 0
        self.before = inspected(running=True)
        self.after = inspected()
        self.post_inspect_fails = False

    def docker(self, argv, **kwargs):
        self.calls.append(argv)
        self.assertEqual(argv[0], 'docker', 'No real process may escape the mock')
        if argv[1] == 'inspect':
            self.inspect_count += 1
            if self.inspect_count == 1:
                self.assertEqual(argv[2], NAME)
                return subprocess.CompletedProcess(argv, 0, json.dumps([self.before]), '')
            self.assertEqual(argv[2], CONTAINER_ID)
            if self.post_inspect_fails:
                return subprocess.CompletedProcess(argv, 1, '', 'mock inspect unavailable')
            return subprocess.CompletedProcess(argv, 0, json.dumps([self.after]), '')
        if argv[1] == 'logs':
            return subprocess.CompletedProcess(argv, 0, '', '')
        if argv[1] == 'stop':
            self.assertEqual(argv[:4], ['docker', 'stop', '--time', '20'])
            self.assertIn(argv[4], (NAME, CONTAINER_ID))
            return subprocess.CompletedProcess(argv, 0, CONTAINER_ID, '')
        if argv[1] == 'rm':
            self.assertIn(argv[2], (NAME, CONTAINER_ID))
            return subprocess.CompletedProcess(argv, 0, CONTAINER_ID, '')
        self.fail('Unexpected Docker operation')

    def execute(self):
        with patch.object(stack, 'ROOT', self.root), patch.object(stack, 'OUT', self.out), \
                patch.object(stack, 'RUN', RUN), patch.object(stack, 'snapshot', return_value={}), \
                patch.object(stack.subprocess, 'run', side_effect=self.docker):
            stack.stop()

    def diagnostic(self):
        p = self.out / 'matter-container-status.json'
        text = p.read_text()
        self.assertNotIn('PRIVATE_CANARY', text)
        self.assertNotIn('not-for-public-output', text)
        return json.loads(text)[0]

    def assert_not_removed_or_completed(self):
        self.assertFalse(any(c[1] == 'rm' for c in self.calls))
        self.assertFalse((self.out / 'matter-cleanup.json').exists())

    def test_real_exit137_replaces_stale_running_exit0(self):
        self.after = inspected(exit_code=137)
        self.execute()
        d = self.diagnostic()
        self.assertEqual(d['exit_code'], 137)
        self.assertEqual(d['exit_code_before_cleanup'], 0)
        self.assertIs(d['running_before_cleanup'], True)
        self.assertIs(d['running_after_stop'], False)
        self.assertIs(d['owner_verified_after_stop'], True)
        self.assertIs(d['container_id_verified_after_stop'], True)
        self.assertEqual(json.loads((self.out / 'matter-cleanup.json').read_text())['status'], 'stopped')

    def test_normal_exit0_is_measured_after_stop(self):
        self.execute()
        self.assertEqual(self.diagnostic()['exit_code'], 0)
        operations = [c[1] for c in self.calls]
        self.assertEqual(operations, ['inspect', 'logs', 'stop', 'inspect', 'rm'])
        self.assertEqual(next(c for c in self.calls if c[1] == 'stop')[-1], CONTAINER_ID)
        self.assertEqual(next(c for c in self.calls if c[1] == 'rm')[-1], CONTAINER_ID)

    def test_post_stop_owner_mismatch_blocks_remove(self):
        self.after = inspected(owner='foreign')
        with self.assertRaises(RuntimeError): self.execute()
        self.assert_not_removed_or_completed()
        self.assertIs(self.diagnostic()['owner_verified_after_stop'], False)

    def test_post_stop_container_replacement_blocks_remove(self):
        self.after = inspected(identity='b' * 64)
        with self.assertRaises(RuntimeError): self.execute()
        self.assert_not_removed_or_completed()
        self.assertIs(self.diagnostic()['container_id_verified_after_stop'], False)

    def test_still_running_blocks_remove(self):
        self.after = inspected(running=True)
        with self.assertRaises(RuntimeError): self.execute()
        self.assert_not_removed_or_completed()
        self.assertIs(self.diagnostic()['running_after_stop'], True)

    def test_unreadable_post_stop_state_is_not_success(self):
        self.post_inspect_fails = True
        with self.assertRaises(RuntimeError): self.execute()
        self.assert_not_removed_or_completed()
        self.assertIsNone(self.diagnostic()['exit_code'])

    def test_wrong_initial_owner_never_stopped(self):
        self.before = inspected(owner='foreign', running=True)
        with self.assertRaises((RuntimeError, AssertionError)): self.execute()
        self.assertFalse(any(c[1] in ('stop', 'rm') for c in self.calls))

    def test_non_integer_exit_code_blocks_remove(self):
        self.after = inspected(exit_code=True)
        with self.assertRaises(RuntimeError): self.execute()
        self.assert_not_removed_or_completed()
        self.assertIsNone(self.diagnostic()['exit_code'])


if __name__ == '__main__':
    unittest.main()
