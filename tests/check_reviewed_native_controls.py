"""Collector selectors and wait guards only; synthetic XML is not App proof."""
from pathlib import Path
import copy
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from smartlife_control import identified_panel_loading, pairing_failure, safe_failure_picture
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
assert reviewed_native_control(root, 'humidifier', 'power', ('On',))['label'] == 'Low'
assert reviewed_native_control(root, 'humidifier', 'power', ('Off',))['label'] == 'Off'
assert reviewed_native_control(root, 'humidifier', 'humidity') is None
assert reviewed_native_control(root, 'humidifier', 'speed') is None
root.append(copy.deepcopy(root[2]))
assert reviewed_native_control(root, 'fan', 'power', ('On',)) is None
root.remove(root[-1])
root.remove(root[0])
assert reviewed_native_control(root, 'fan', 'power', ('On',)) is None
for n in root:
    n.set('package', 'other.app')
assert reviewed_native_control(root, 'fan', 'power', ('Off',)) is None

root = ET.Element('hierarchy')
for label in ('TEST_PRODUCT', 'TopBar_Btn_Title', 'Lock Status'):
    node(root, label)
node(root, 'Lock', **{'class':'android.widget.TextView', 'bounds':'[88,721][535,794]'})
node(root, 'Unlock', **{'class':'android.widget.TextView', 'bounds':'[553,721][1000,794]'})
assert reviewed_native_control(root, 'lock', 'lock')['point'] == [311,757]
assert reviewed_native_control(root, 'lock', 'unlock')['point'] == [776,757]
assert reviewed_native_control(root, 'valve', 'unlock') is None
root.append(copy.deepcopy(root[-1]))
assert reviewed_native_control(root, 'lock', 'unlock') is None
root.remove(root[-1])
root[-1].set('bounds','[0,0][1080,2400]')
assert reviewed_native_control(root, 'lock', 'unlock') is None

root = ET.Element('hierarchy')
for label in ('pages/home/index', 'TEST_PRODUCT', 'Power Off'):
    node(root, label)
glyph=node(root, '\ue63b', **{'class':'android.widget.TextView','bounds':'[504,2168][580,2244]'})
caption=node(root, 'Power', **{'class':'android.widget.TextView','bounds':'[504,2270][580,2304]'})
assert reviewed_native_control(root, 'switch', 'power')['point'] == [542,2206]
assert reviewed_native_control(root, 'fan', 'power') is None
assert reviewed_native_control(root, 'switch', 'humidity') is None
root.append(copy.deepcopy(glyph))
assert reviewed_native_control(root, 'switch', 'power') is None
root.remove(root[-1])
caption.set('bounds','[100,2270][176,2304]')
assert reviewed_native_control(root, 'switch', 'power') is None
caption.set('bounds','[504,2270][580,2304]')
glyph.set('package','other.app')
assert reviewed_native_control(root, 'switch', 'power') is None

root = ET.Element('hierarchy')
assert identified_panel_loading(root, [])
assert not identified_panel_loading(root, ['Unknown'])
node(root, **{'resource-id': APP + ':id/panel_status_layout'})
assert identified_panel_loading(root, ['Unknown'])
root[0].set('package', 'other.app')
assert not identified_panel_loading(root, ['Unknown'])

root=ET.Element('hierarchy')
node(root, 'Failed to add the device')
meta={'focus_package':APP,'focus_stable':True}
assert pairing_failure(['Failed to add the device'])=={'matter_pairing':'failed_app_pairing_reason_unknown'}
assert pairing_failure(['Error 3062'])['app_error_code']=='3062'
assert pairing_failure(['Add Device']) is None
assert safe_failure_picture(root,['Failed to add the device'],[APP],meta)
assert not safe_failure_picture(root,['Failed to add the device'],['other.app'],meta)
assert not safe_failure_picture(root,['Failed to add the device'],[APP],{})
assert not safe_failure_picture(root,['Error 3062','Scan QR'],[APP],meta)
assert not safe_failure_picture(root,['Error 3062','[redacted setup]'],[APP],meta)
node(root, **{'class':'android.widget.EditText'})
assert not safe_failure_picture(root,['Error 3062'],[APP],meta)
print('PASS: reviewed rocker/fan/humidifier/lock/switch targets, duplicate/geometry/layout/package rejection, native loading recognition; collector-only evidence')
