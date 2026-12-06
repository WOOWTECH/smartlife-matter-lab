"""Actual empty completion-list shape must wait without any input or success."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import smartlife_control as subject

# Minimal sanitized shape observed in run47616390198 capture12, no device card.
EMPTY = '''<hierarchy><node package="com.tuya.smartlife" class="android.widget.FrameLayout">
<node package="com.tuya.smartlife" resource-id="com.tuya.smartlife:id/toolbar_title" text="Add Device"/>
<node package="com.tuya.smartlife" resource-id="com.tuya.smartlife:id/iv_menu_left" content-desc="Close"/>
<node package="com.tuya.smartlife" resource-id="com.tuya.smartlife:id/rvDeviceList"
 class="androidx.recyclerview.widget.RecyclerView" text="" enabled="true" visible-to-user="true"/>
<node package="com.tuya.smartlife" resource-id="com.tuya.smartlife:id/btnDone" class="android.widget.Button"
 text="Done" enabled="false" clickable="true" visible-to-user="true"/>
</node></hierarchy>'''


class CompletionLoading(unittest.TestCase):
    def test_guard_rejects_unsafe_or_unproven_shells(self):
        method = {'focus_package':subject.APP, 'focus_stable':True}
        state = {'fabric_count':1, 'commissioned':True}
        self.assertTrue(subject.empty_completion_list(ET.fromstring(EMPTY), state, method))
        for variant in ('input', 'unknown_child', 'error', 'unstable', 'uncommissioned'):
            root = ET.fromstring(EMPTY)
            m, s = dict(method), dict(state)
            if variant == 'input':
                ET.SubElement(root.find('node'), 'node', {'package':subject.APP, 'class':'android.widget.EditText'})
            elif variant == 'unknown_child':
                listing = next(n for n in root.iter('node') if n.get('resource-id','').endswith('/rvDeviceList'))
                ET.SubElement(listing, 'node', {'package':subject.APP})
            elif variant == 'error':
                ET.SubElement(root.find('node'), 'node', {'package':subject.APP, 'text':'Error 3062'})
            elif variant == 'unstable':
                m['focus_stable'] = False
            else:
                s['commissioned'] = False
            with self.subTest(variant=variant):
                self.assertFalse(subject.empty_completion_list(root, s, m))

    def execute(self, roots, clock=None):
        original = Path.cwd()
        report = {'steps': []}
        calls = []
        counter = 0
        def capture(*args, **kwargs):
            nonlocal counter
            root = roots[min(counter, len(roots)-1)]
            counter += 1
            labels = [n.get('text') or n.get('content-desc') for n in root.iter('node')
                      if n.get('text') or n.get('content-desc')]
            return root, labels
        capture.last_method = {'focus_package': subject.APP, 'focus_stable': True}
        def no_input(*args, **kwargs):
            calls.append(args)
            raise AssertionError('No input is allowed on an empty completion list')
        with TemporaryDirectory(prefix='completion-loading-') as temp:
            os.chdir(temp)
            try:
                Path('artifacts/smartlife-guest').mkdir(parents=True)
                with patch.object(subject, 'snapshot', return_value={'fabric_count':1, 'commissioned':True}), \
                     patch.object(subject.time, 'sleep', lambda _: None):
                    if clock:
                        with patch.object(subject.time, 'monotonic', clock):
                            subject.run(report, 12, [], capture, no_input, no_input, lambda *a, **k: b'collector-test-placeholder')
                    else:
                        subject.run(report, 12, [], capture, no_input, no_input, lambda *a, **k: b'collector-test-placeholder')
            finally:
                os.chdir(original)
        self.assertFalse(calls)
        self.assertFalse(report.get('app_pairing_confirmed'))
        self.assertFalse(report.get('app_completion_ui_observed'))
        return report

    def test_waits_then_stops_on_unknown_instead_of_tapping_done(self):
        unknown = ET.fromstring('<hierarchy><node package="com.tuya.smartlife" text="Unknown panel"/></hierarchy>')
        report = self.execute([ET.fromstring(EMPTY), unknown])
        self.assertEqual(len(report['steps']), 2)
        self.assertEqual(report['steps'][0]['action'], 'observe_empty_completion_list_without_input')
        self.assertEqual(report['post_fabric']['status'], 'unknown_post_fabric_ui_requires_review')

    def test_persistent_empty_list_has_bounded_explicit_result(self):
        ticks = iter(range(0, 1000, 10))
        report = self.execute([ET.fromstring(EMPTY)], lambda: next(ticks))
        self.assertEqual(report['post_fabric']['status'], 'empty_completion_list_not_ready_within_30s')
        self.assertLess(len(report['steps']), 6)

    def test_enabled_done_or_foreign_owner_is_not_this_loading_state(self):
        for xml in (EMPTY.replace('enabled="false"', 'enabled="true"'),
                    EMPTY.replace('com.tuya.smartlife', 'other.app')):
            if 'other.app' in xml:
                with self.assertRaisesRegex(RuntimeError, 'UnexpectedForegroundOrDialog'):
                    self.execute([ET.fromstring(xml)])
            else:
                report = self.execute([ET.fromstring(xml)])
                self.assertEqual(len(report['steps']), 1)
                self.assertNotIn('action', report['steps'][0])


if __name__ == '__main__':
    unittest.main()
