"""System "isn't responding" dialogs are answered before any flow looks at the frame.

Wait for every app; Close app only for the lab's own Pixel Launcher, which is not under
test and raises the dialog again after every input while it is hung.
"""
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
LAUNCHER = "Pixel Launcher isn't responding"
WAIT_TAP = ('shell', 'input', 'tap', '540', '1363')
CLOSE_TAP = ('shell', 'input', 'tap', '540', '1237')
GOT_IT_TAP = ('shell', 'input', 'tap', '926', '635')
AGREE_TAP = ('shell', 'input', 'tap', '540', '2063')
IMMERSIVE = '''<hierarchy><node package="android" text="" bounds="[0,0][1080,2400]">
<node package="android" text="Viewing full screen" enabled="true" visible-to-user="true" bounds="[63,336][1017,421]"/>
<node package="android" text="Got it" resource-id="android:id/ok" class="android.widget.Button"
 enabled="true" visible-to-user="true" bounds="[835,572][1017,698]"/></node></hierarchy>'''
PRIVACY = '''<hierarchy><node package="com.tuya.smartlife" text="" bounds="[0,0][1080,2400]">
<node package="com.tuya.smartlife" text="User Agreement and Privacy Policy" enabled="true"
 visible-to-user="true" bounds="[63,336][1017,421]"/></node></hierarchy>'''
PRIVACY_AGREE = PRIVACY.replace('</node></hierarchy>', '''<node package="com.tuya.smartlife" text="Agree"
 class="android.widget.Button" enabled="true" visible-to-user="true" bounds="[100,2000][980,2126]"/></node></hierarchy>''')
FOCUS = {'focus_package': 'android', 'focus_stable': True}


def anr_titled(title):
    return ANR_XML.replace(LAUNCHER, title)


def labels_of(root):
    return list(dict.fromkeys(n.get('text') or n.get('content-desc') for n in root.iter('node')
                              if n.get('text') or n.get('content-desc')))


def by_id(root, ident):
    return [n for n in root.iter('node') if n.get('resource-id') == ident]


class Lab:
    """Fake emulator: a queue of hierarchy frames (the last one repeats) and recorded inputs."""

    def __init__(self, frames):
        self.queue = list(frames)
        self.calls = []

    def fresh(self):
        xml = self.queue.pop(0) if len(self.queue) > 1 else self.queue[0]
        return ET.fromstring(xml), dict(FOCUS)

    def adb(self, *args, **kwargs):
        self.calls.append(args)
        return b'' if kwargs.get('binary') else ''

    @property
    def taps(self):
        return [c for c in self.calls if c[:3] == ('shell', 'input', 'tap')]

    def patches(self):
        return (patch.object(subject, 'fresh_hierarchy', self.fresh), patch.object(subject, 'adb', self.adb),
                patch.object(subject.time, 'sleep', lambda _: None))


def in_temp_dir(test):
    def wrapper(self):
        with TemporaryDirectory(prefix='anr-test-') as temp:
            original = Path.cwd()
            try:
                os.chdir(temp)
                return test(self)
            finally:
                os.chdir(original)
    return wrapper


def run_guest(frames):
    lab = Lab(frames)
    one, two, three = lab.patches()
    with one, two, three:
        report = subject.run()
    written = json.loads(Path('artifacts/smartlife-guest/report.json').read_text())
    return lab, report, written


class WaitTarget(unittest.TestCase):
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
                self.assertIsNone(subject.system_anr_target(root))
        # A crash dialog has no Wait button; a same-label app button is not the system dialog.
        crash = ET.fromstring('<hierarchy><node package="android" resource-id="android:id/aerr_close" text="Close app"'
                              ' enabled="true" visible-to-user="true" bounds="[70,1174][1010,1300]"/></hierarchy>')
        app_wait = ET.fromstring('<hierarchy><node package="com.tuya.smartlife" text="Wait" enabled="true"'
                                 ' visible-to-user="true" bounds="[0,0][100,100]"/></hierarchy>')
        for root in (crash, app_wait, ET.fromstring(PRIVACY_AGREE), ET.fromstring(IMMERSIVE)):
            self.assertIsNone(subject.system_anr_wait_target(root))
            self.assertIsNone(subject.system_anr_target(root))


class ButtonChoice(unittest.TestCase):
    def test_only_the_lab_launcher_is_closed(self):
        node, bounds, title = subject.system_anr_target(ANR)
        self.assertEqual((node.get('resource-id'), node.get('text'), title), ('android:id/aerr_close', 'Close app', LAUNCHER))
        self.assertEqual(bounds, [70, 1174, 1010, 1300])

    def test_everything_else_waits(self):
        for title in ("Smart Life isn't responding", "System UI isn't responding", LAUNCHER + '.',
                      LAUNCHER.lower(), 'Pixel Launcher', ''):
            with self.subTest(title):
                node, bounds, found = subject.system_anr_target(ET.fromstring(anr_titled(title)))
                self.assertEqual((node.get('resource-id'), node.get('text')), ('android:id/aerr_wait', 'Wait'))
                self.assertEqual(bounds, [70, 1300, 1010, 1426])
                self.assertEqual(found, title)
        # Missing or duplicated title: unknown owner, so Wait.
        for change in (lambda r: by_id(r, 'android:id/alertTitle')[0].set('resource-id', ''),
                       lambda r: ET.SubElement(r, 'node', dict(by_id(r, 'android:id/alertTitle')[0].attrib))):
            root = ET.fromstring(ANR_XML)
            change(root)
            self.assertEqual(subject.system_anr_target(root)[0].get('resource-id'), 'android:id/aerr_wait')

    def test_launcher_falls_back_to_wait_when_close_is_not_a_clean_single_button(self):
        cases = {
            'close disabled': lambda r: by_id(r, 'android:id/aerr_close')[0].set('enabled', 'false'),
            'close not visible': lambda r: by_id(r, 'android:id/aerr_close')[0].set('visible-to-user', 'false'),
            'close label changed': lambda r: by_id(r, 'android:id/aerr_close')[0].set('text', 'Close'),
            'close empty bounds': lambda r: by_id(r, 'android:id/aerr_close')[0].set('bounds', '[0,0][0,0]'),
            'close missing bounds': lambda r: by_id(r, 'android:id/aerr_close')[0].attrib.pop('bounds'),
        }
        for name, change in cases.items():
            with self.subTest(name):
                root = ET.fromstring(ANR_XML)
                change(root)
                node, bounds, title = subject.system_anr_target(root)
                self.assertEqual(node.get('resource-id'), 'android:id/aerr_wait')
                self.assertEqual(title, LAUNCHER)


class Dismissal(unittest.TestCase):
    @in_temp_dir
    def test_launcher_dialog_is_closed_and_the_app_frame_returned(self):
        lab = Lab([ANR_XML, PRIVACY])
        Path('artifacts/smartlife-guest').mkdir(parents=True)
        one, two, three = lab.patches()
        with one, two, three:
            root, labels = subject.capture(5)
        self.assertEqual(lab.taps, [CLOSE_TAP])
        self.assertIn('User Agreement and Privacy Policy', labels)
        self.assertEqual(subject.capture.last_method['system_anr_dismissed'],
                         [{'dialog': LAUNCHER, 'button': 'Close app'}])
        self.assertTrue(subject.capture.last_method['focus_stable'])
        files = sorted(p.name for p in Path('artifacts/smartlife-guest').iterdir())
        self.assertEqual(files, ['05-anr1.xml', '05.png', '05.xml'])
        self.assertIn('Close app', Path('artifacts/smartlife-guest/05-anr1.xml').read_text())

    @in_temp_dir
    def test_other_apps_get_wait_and_mixed_dialogs_are_answered_in_order(self):
        lab = Lab([ANR_XML, anr_titled("Smart Life isn't responding"), PRIVACY])
        Path('artifacts/smartlife-guest').mkdir(parents=True)
        one, two, three = lab.patches()
        with one, two, three:
            subject.capture(7)
        self.assertEqual(lab.taps, [CLOSE_TAP, WAIT_TAP])
        self.assertEqual(subject.capture.last_method['system_anr_dismissed'],
                         [{'dialog': LAUNCHER, 'button': 'Close app'},
                          {'dialog': "Smart Life isn't responding", 'button': 'Wait'}])

    @in_temp_dir
    def test_persistent_dialog_is_answered_a_bounded_number_of_times(self):
        lab = Lab([ANR_XML])
        Path('artifacts/smartlife-guest').mkdir(parents=True)
        one, two, three = lab.patches()
        with one, two, three:
            root, labels = subject.capture(2)
        self.assertEqual(lab.taps, [CLOSE_TAP] * subject.MAX_ANR_DISMISSALS)
        self.assertIn("Pixel Launcher isn't responding", labels)
        self.assertEqual(len(subject.capture.last_method['system_anr_dismissed']), subject.MAX_ANR_DISMISSALS)

    @in_temp_dir
    def test_no_dialog_means_no_input_and_no_extra_metadata_or_files(self):
        lab = Lab([PRIVACY_AGREE])
        Path('artifacts/smartlife-guest').mkdir(parents=True)
        one, two, three = lab.patches()
        with one, two, three:
            subject.capture(3)
        self.assertEqual(lab.taps, [])
        self.assertEqual(subject.capture.last_method, FOCUS)
        self.assertEqual(sorted(p.name for p in Path('artifacts/smartlife-guest').iterdir()), ['03.png', '03.xml'])


class GuestLoop(unittest.TestCase):
    @in_temp_dir
    def test_prompt_then_launcher_dialog_then_the_app_is_reached(self):
        lab, report, written = run_guest([IMMERSIVE, ANR_XML, PRIVACY_AGREE, PRIVACY])
        self.assertEqual(lab.taps, [GOT_IT_TAP, CLOSE_TAP, AGREE_TAP])
        self.assertTrue(report['app_ui_observed'])
        self.assertEqual(report['system_anr_dismissals'], 1)
        self.assertEqual(written['system_anr_dismissals'], 1)
        step = report['steps'][1]
        self.assertEqual(step['target'], 'Agree')
        self.assertEqual(step['hierarchy_capture']['system_anr_dismissed'][0]['button'], 'Close app')
        self.assertTrue(Path('artifacts/smartlife-guest/01-anr1.xml').exists())

    @in_temp_dir
    def test_a_dialog_that_never_goes_away_ends_the_walk_without_unbounded_input(self):
        lab, report, _ = run_guest([ANR_XML])
        self.assertEqual(set(lab.taps), {CLOSE_TAP})
        self.assertLessEqual(len(lab.taps), 3 * subject.MAX_ANR_DISMISSALS)
        self.assertEqual(report['status'], 'ui_checkpoint_requires_review')
        self.assertFalse(report.get('app_ui_observed'))

    @in_temp_dir
    def test_without_a_dialog_the_loop_is_unchanged(self):
        lab, report, _ = run_guest([PRIVACY_AGREE, PRIVACY])
        self.assertEqual(lab.taps, [AGREE_TAP])
        self.assertNotIn('system_anr_dismissals', report)
        self.assertNotIn('system_anr_dismissed', json.dumps(report['steps']))
        self.assertEqual([p.name for p in Path('artifacts/smartlife-guest').glob('*anr*')], [])


if __name__ == '__main__':
    unittest.main()
