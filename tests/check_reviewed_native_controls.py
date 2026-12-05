"""Collector selectors and wait guards only; synthetic XML is not App proof."""
from pathlib import Path
import copy
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from smartlife_control import identified_panel_loading
from smartlife_type_control import reviewed_native_control

APP = 'com.tuya.smartlife'
def node(parent, text='', **attrs):
    return ET.SubElement(parent, 'node', {'package': APP, 'enabled': 'true',
        'visible-to-user': 'true', 'clickable': 'false', 'text': text, **attrs})

root = ET.Element('hierarchy')
switch = node(root, **{'content-desc': 'HomeScene_SwitchView_Switch',
    'class': 'android.view.ViewGroup', 'bounds': '[367,894][713,1614]'})
node(switch, 'Switch')
for kind in ('light_onoff', 'light_dimmable'):
    assert reviewed_native_control(root, kind, 'power')['point'] == [540, 1254]
assert reviewed_native_control(root, 'light_onoff', 'brightness') is None
assert reviewed_native_control(root, 'switch', 'power') is None
root.append(copy.deepcopy(switch))
assert reviewed_native_control(root, 'light_onoff', 'power') is None
root.remove(root[-1])
switch.set('bounds', '[0,0][1080,2400]')
assert reviewed_native_control(root, 'light_onoff', 'power') is None

root = ET.Element('hierarchy')
for label in ('Fan Mode', 'Off', 'Low', 'Middle', 'High', 'Automatic', 'Speed Setting', 'Current Speed'):
    node(root, label, bounds='[393,704][681,796]')
assert reviewed_native_control(root, 'fan', 'power', ('On',))['label'] == 'Low'
assert reviewed_native_control(root, 'fan', 'speed')['label'] == 'Middle'
assert reviewed_native_control(root, 'fan', 'power', ('Off',))['label'] == 'Off'
root.append(copy.deepcopy(root[2]))
assert reviewed_native_control(root, 'fan', 'power', ('On',)) is None
root.remove(root[-1])
root.remove(root[0])
assert reviewed_native_control(root, 'fan', 'power', ('On',)) is None
for n in root:
    n.set('package', 'other.app')
assert reviewed_native_control(root, 'fan', 'power', ('Off',)) is None

root = ET.Element('hierarchy')
assert identified_panel_loading(root, [])
assert not identified_panel_loading(root, ['Unknown'])
node(root, **{'resource-id': APP + ':id/panel_status_layout'})
assert identified_panel_loading(root, ['Unknown'])
root[0].set('package', 'other.app')
assert not identified_panel_loading(root, ['Unknown'])
print('PASS: reviewed rocker/fan targets, duplicate/geometry/layout/package rejection, native loading recognition; collector-only evidence')
