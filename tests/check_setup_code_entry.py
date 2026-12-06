"""Setup-code entry must not navigate away when the IME is not yet shown."""
from pathlib import Path
from unittest.mock import patch
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import smartlife_guest as subject

# Sanitized identities/bounds from actual run47614242814 capture09. No real PIN.
FORM = '''<hierarchy><node package="com.tuya.smartlife">
<node text="Enter Setup Code of Matter Device" package="com.tuya.smartlife"/>
<node resource-id="com.tuya.smartlife:id/et_input" class="android.widget.EditText"
 package="com.tuya.smartlife" text="{value}" enabled="true" visible-to-user="true" bounds="[84,667][996,779]"/>
<node resource-id="com.tuya.smartlife:id/btn_next" class="android.widget.Button"
 package="com.tuya.smartlife" text="Next" enabled="{enabled}" visible-to-user="true" bounds="[84,861][996,987]"/>
</node></hierarchy>'''


class SetupCodeEntry(unittest.TestCase):
    def test_disabled_next_waits_readonly_without_retyping(self):
        calls = []
        frames = iter([ET.fromstring(FORM.format(value='12345678901', enabled='false')),
                       ET.fromstring(FORM.format(value='12345678901', enabled='true'))])
        with patch.object(subject, 'adb', lambda *a, **k: calls.append(a)), \
             patch.object(subject, 'fresh_hierarchy', lambda: (next(frames), {})), \
             patch.object(subject.time, 'sleep', lambda _: None):
            self.assertTrue(subject.submit_generated_setup_code(
                ET.fromstring(FORM.format(value='', enabled='false')), '12345678901'))
        self.assertEqual(sum(c[:3] == ('shell', 'input', 'text') for c in calls), 1)
        self.assertEqual(sum(c == ('shell', 'input', 'tap', '540', '924') for c in calls), 1)

    def test_foreign_field_refused_before_input(self):
        root = ET.fromstring(FORM.format(value='', enabled='false').replace('com.tuya.smartlife', 'other.app'))
        with patch.object(subject, 'adb') as adb:
            with self.assertRaisesRegex(RuntimeError, 'SetupCodeFieldUnavailable'):
                subject.submit_generated_setup_code(root, '12345678901')
            adb.assert_not_called()

    def test_no_ime_back_navigation_and_one_submission(self):
        calls = []
        left_form = False
        def adb(*args, **kwargs):
            nonlocal left_form
            calls.append(args)
            if args == ('shell', 'input', 'keyevent', '4'):
                left_form = True  # Android Back with no IME navigates off form.
        def fresh():
            root = ET.fromstring('<hierarchy><node text="Scan"/></hierarchy>' if left_form
                                 else FORM.format(value='12345678901', enabled='true'))
            return root, {}
        with patch.object(subject, 'adb', adb), patch.object(subject, 'fresh_hierarchy', fresh), \
             patch.object(subject.time, 'sleep', lambda _: None):
            self.assertTrue(subject.submit_generated_setup_code(
                ET.fromstring(FORM.format(value='', enabled='false')), '12345678901'))
        self.assertNotIn(('shell', 'input', 'keyevent', '4'), calls)
        self.assertEqual(sum(c[:3] == ('shell', 'input', 'text') for c in calls), 1)
        self.assertEqual(calls[-1], ('shell', 'input', 'tap', '540', '924'))

    def test_mismatch_and_missing_field_never_submit(self):
        for xml in (FORM.format(value='00000000000', enabled='true'),
                    '<hierarchy><node package="com.tuya.smartlife" text="Scan"/></hierarchy>'):
            calls = []
            with self.subTest(xml=xml), patch.object(subject, 'adb', lambda *a, **k: calls.append(a)), \
                 patch.object(subject, 'fresh_hierarchy', lambda: (ET.fromstring(xml), {})), \
                 patch.object(subject.time, 'sleep', lambda _: None):
                with self.assertRaises(RuntimeError) as raised:
                    subject.submit_generated_setup_code(
                        ET.fromstring(FORM.format(value='', enabled='false')), '12345678901')
                self.assertNotIn('12345678901', str(raised.exception))
                self.assertNotIn(('shell', 'input', 'tap', '540', '924'), calls)


if __name__ == '__main__':
    unittest.main()
