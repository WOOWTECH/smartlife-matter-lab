"""An Android "isn't responding" dialog is answered with Wait only, never Close app."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import smartlife_guest as subject

# Actual system dialog captured by a hosted runner (run 47651959519). It holds only
# framework ids, the system button labels and the launcher's display name.
ANR = ET.parse(HERE / 'fixtures/ui/system-anr-dialog-launcher.xml').getroot()
ANR_XML = ET.tostring(ANR, encoding='unicode')
WAIT_TAP = ('shell', 'input', 'tap', '540', '1363')
CLOSE_TAP = ('shell', 'input', 'tap', '540', '1237')
GOT_IT_TAP = ('shell', 'input', 'tap', '926', '635')
IMMERSIVE = '''<hierarchy><node package="android" text="" bounds="[0,0][1080,2400]">
<node package="android" text="Viewing full screen" enabled="true" visible-to-user="true" bounds="[63,336][1017,421]"/>
<node package="android" text="Got it" resource-id="android:id/ok" class="android.widget.Button"
 enabled="true" visible-to-user="true" bounds="[835,572][1017,698]"/></node></hierarchy>'''
PRIVACY = '''<hierarchy><node package="com.tuya.smartlife" text="" bounds="[0,0][1080,2400]">
<node package="com.tuya.smartlife" text="User Agreement and Privacy Policy" enabled="true"
 visible-to-user="true" bounds="[63,336][1017,421]"/></node></hierarchy>'''
PRIVACY_AGREE = PRIVACY.replace('</node></hierarchy>', '''<node package="com.tuya.smartlife" text="Agree"
 class="android.widget.Button" enabled="true" visible-to-user="true" bounds="[100,2000][980,2126]"/></node></hierarchy>''')


def labels_of(root):
    return list(dict.fromkeys(n.get('text') or n.get('content-desc') for n in root.iter('node')
                              if n.get('text') or n.get('content-desc')))


def by_id(root, ident):
    return [n for n in root.iter('node') if n.get('resource-id') == ident]


def replay_guest(frames):
    """Run the real guest loop on canned frames (the last one repeats) and return its inputs."""
    calls = []
    queue = list(frames)

    def fake_capture(index, secret_values=(), screenshot=True):
        root = ET.fromstring(queue.pop(0) if len(queue) > 1 else queue[0])
        return root, labels_of(root)
    fake_capture.last_method = {}

    with TemporaryDirectory(prefix='anr-replay-') as temp:
        original = Path.cwd()
        try:
            os.chdir(temp)
            with patch.object(subject, 'adb', lambda *a, **k: calls.append(a) or ''), \
                 patch.object(subject, 'capture', fake_capture), \
                 patch.object(subject.time, 'sleep', lambda _: None):
                report = subject.run()
            written = json.loads(Path('artifacts/smartlife-guest/report.json').read_text())
        finally:
            os.chdir(original)
    return [c for c in calls if c[:3] == ('shell', 'input', 'tap')], report, written


class SystemAnrDialog(unittest.TestCase):
    def test_real_dialog_selects_wait_only(self):
        node, bounds = subject.system_anr_wait_target(ANR)
        self.assertEqual((node.get('resource-id'), node.get('text')), ('android:id/aerr_wait', 'Wait'))
        self.assertEqual(bounds, [70, 1300, 1010, 1426])
        # The reviewed-label chooser alone never finds anything on this dialog.
        self.assertIsNone(subject.choose(ANR, ['Agree', 'Agree and Continue', 'Accept', 'While using the app',
                                               'Only this time', 'Allow', 'Continue', 'Got it', 'OK']))

    def test_every_other_shape_selects_nothing(self):
        cases = {
            'foreign package in hierarchy': lambda r: ET.SubElement(r, 'node', {'package': 'com.tuya.smartlife', 'text': 'Agree'}),
            'wait disabled': lambda r: by_id(r, 'android:id/aerr_wait')[0].set('enabled', 'false'),
            'wait not visible': lambda r: by_id(r, 'android:id/aerr_wait')[0].set('visible-to-user', 'false'),
            'wait label changed': lambda r: by_id(r, 'android:id/aerr_wait')[0].set('text', 'Wait now'),
            'wait other id': lambda r: by_id(r, 'android:id/aerr_wait')[0].set('resource-id', 'android:id/other'),
            'close missing': lambda r: by_id(r, 'android:id/aerr_close')[0].set('resource-id', ''),
            'two wait buttons': lambda r: ET.SubElement(r, 'node', dict(by_id(r, 'android:id/aerr_wait')[0].attrib)),
            'empty bounds': lambda r: by_id(r, 'android:id/aerr_wait')[0].set('bounds', '[0,0][0,0]'),
            'missing bounds': lambda r: by_id(r, 'android:id/aerr_wait')[0].attrib.pop('bounds'),
        }
        for name, change in cases.items():
            with self.subTest(name):
                root = ET.fromstring(ANR_XML)
                change(root)
                self.assertIsNone(subject.system_anr_wait_target(root))
        # A crash dialog has no Wait button; a same-label app button is not the system dialog.
        crash = ET.fromstring('<hierarchy><node package="android" resource-id="android:id/aerr_close" text="Close app"'
                              ' enabled="true" visible-to-user="true" bounds="[70,1174][1010,1300]"/></hierarchy>')
        app_wait = ET.fromstring('<hierarchy><node package="com.tuya.smartlife" text="Wait" enabled="true"'
                                 ' visible-to-user="true" bounds="[0,0][100,100]"/></hierarchy>')
        for root in (crash, app_wait, ET.fromstring(PRIVACY_AGREE), ET.fromstring(IMMERSIVE)):
            self.assertIsNone(subject.system_anr_wait_target(root))

    def test_loop_dismisses_prompt_waits_once_and_reaches_the_app(self):
        taps, report, written = replay_guest([IMMERSIVE, ANR_XML, PRIVACY])
        self.assertEqual(taps, [GOT_IT_TAP, WAIT_TAP])
        self.assertNotIn(CLOSE_TAP, taps)
        self.assertTrue(report['app_ui_observed'])
        self.assertEqual(report['system_anr_wait_taps'], 1)
        self.assertEqual(written['system_anr_wait_taps'], 1)
        steps = [(s['capture'], s.get('target'), s.get('system_dialog')) for s in report['steps'][:3]]
        self.assertEqual(steps, [('00', 'Got it', None), ('01', 'Wait', 'anr_wait'), ('02', None, None)])

    def test_stuck_dialog_stops_after_bounded_waits_and_never_closes_the_app(self):
        taps, report, _ = replay_guest([ANR_XML])
        self.assertEqual(taps, [WAIT_TAP] * 3)
        self.assertEqual(report['status'], 'repeated_visible_control_requires_review')
        self.assertEqual(report['system_anr_wait_taps'], 3)
        self.assertFalse(report.get('app_ui_observed'))

    def test_without_the_dialog_the_loop_is_unchanged(self):
        taps, report, _ = replay_guest([PRIVACY_AGREE, PRIVACY])
        self.assertEqual(taps, [('shell', 'input', 'tap', '540', '2063')])
        self.assertNotIn('system_anr_wait_taps', report)
        self.assertNotIn('system_dialog', json.dumps(report['steps']))


if __name__ == '__main__':
    unittest.main()
