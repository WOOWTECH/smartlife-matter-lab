"""Replay de-identified real UI dumps: Offline Device is not a login form; stop without input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sys
import types
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import smartlife_control as control
import smartlife_type_control as subject

def labels_of(root):
    # Same visible-label extraction as smartlife_guest.capture (text/content-desc).
    return list(dict.fromkeys((n.get('text') or n.get('content-desc') or '').strip()
                              for n in root.iter('node') if (n.get('text') or n.get('content-desc') or '').strip()))

cases = {'cover-bridge-offline-14.xml': ('cover', 'Wi-Fi Window Covering Motor'),
         'motion-bridge-offline-13.xml': ('binary_sensor', 'Occupancy Sensor')}
for name, (kind, device) in cases.items():
    root = ET.parse(HERE / 'fixtures/ui' / name).getroot()
    labels = labels_of(root)
    assert any('password of the router' in s for s in labels), name
    assert not any('EditText' in n.get('class', '') or n.get('password') == 'true' for n in root.iter('node'))
    assert not control.account_form(root, labels), name
    assert control.terminal_panel_failure(labels) == 'device_offline', name
    meta = {'focus_package': control.APP, 'focus_stable': True}
    assert control.safe_panel_failure_picture(root, labels, [control.APP], meta), name

    # Functional phase: the dialog overlays an identified panel -> explicit stop, no input.
    inputs = []
    subject.selected = lambda: {'id': name, 'kind': kind, 'entity_id': 'x.lab', 'values': [True]}
    def frame():
        return root, labels, {'capture': '14', 'packages': [control.APP], 'hierarchy_capture': meta,
                              'screen_image': None, 'matter_snapshot': {}}
    def adb(*args, **kwargs):
        inputs.append(args)
    with TemporaryDirectory(prefix='offline-replay-') as temp:
        original = Path.cwd()
        try:
            os.chdir(temp)
            Path('artifacts').mkdir()
            report, result = {}, {'device_name': device}
            subject.ROOT = Path(temp); Path(temp, 'ha-token').write_text('offline-placeholder')
            subject.run(report, result, frame, adb)
            data = json.loads(Path('artifacts/entity-functional.json').read_text())
        finally:
            os.chdir(original)
    assert inputs == [], inputs
    assert result['status'] == 'device_offline' and data['status'] == 'device_offline'
    assert data['error'] == 'VisibleDevicePanelFailure' and data['panel_failure']['app_inputs'] == 0
    assert data['checks'] == []

# A genuine credential field must still be classified as an account form.
root = ET.parse(HERE / 'fixtures/ui/cover-bridge-offline-14.xml').getroot()
ET.SubElement(root, 'node', {'package': control.APP, 'class': 'android.widget.EditText', 'password': 'true'})
assert control.account_form(root, labels_of(root))
assert not control.safe_panel_failure_picture(root, labels_of(root), [control.APP],
                                              {'focus_package': control.APP, 'focus_stable': True})
print('PASS offline dialog replay: cover14/motion13 -> device_offline, zero inputs; real credential field still a form')
