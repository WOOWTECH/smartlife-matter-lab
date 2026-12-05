"""Collector guard tests only: fake frames are never vendor App evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from io import BytesIO
import json
import os
import sys
import xml.etree.ElementTree as ET
from PIL import Image

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'scripts'))
import smartlife_type_control as subject
from run_entity_app_batch import choose_profiles

assert len(choose_profiles('all'))==26 and choose_profiles('all')[0]['id']=='light_ct'
for bad in ['unknown','light_ct,light_ct','../light_ct']:
    try:choose_profiles(bad)
    except ValueError:pass
    else:raise AssertionError('Untrusted profile selection accepted')


def case(*,lost=False,foreign=False,missing=False,sensor=False,humidifier=False,reverse_already=False,dimmable=False):
    initial=Path.cwd();clock=[0.0];trace=[];frames=[]
    state={'state':'21.5' if sensor else 'off'}
    attributes={'humidity':40} if humidifier else {}
    profile={'id':'temperature' if sensor else 'light_onoff',
             'entity_id':'sensor.lab_temperature' if sensor else 'light.lab_onoff',
             'kind':'sensor' if sensor else 'light_onoff','values':[23.5,18.5]}
    if humidifier:
        profile.update(id='humidifier',entity_id='humidifier.lab_humidifier',kind='humidifier')
    if dimmable:
        profile.update(id='light_dimmable',entity_id='light.lab_dimmable',kind='light_dimmable')
    if reverse_already:
        assert sensor
        profile['values']=[21.5,18.5]
    def snap():
        return {'at':clock[0],'fabric_count':1,'commissioned':True,'bridge_status':'running',
                'ha_state':state['state'],'ha_attributes':dict(attributes),'entity_id':profile['entity_id']}
    def request(url,body,token):
        assert len([x for x in trace if x=='tap'])>=2 or sensor,'HA wrote before App on/off'
        trace.append(('ha_write',url,body.copy(),state['state']))
        if url.endswith('/set_humidity'):
            attributes['humidity']=body['humidity']
        else:
            state['state']=str(body['value']) if sensor else ('off' if url.endswith('/turn_off') else 'on')
        return []
    def adb(*args):
        assert args[:3]==('shell','input','tap'),args
        trace.append('tap')
        if not lost:
            if humidifier and args[-1]=='700':attributes['humidity']+=5
            else:state['state']='on' if state['state']=='off' else 'off'
    def sleep(seconds):clock[0]+=seconds
    with TemporaryDirectory(prefix='entity-app-guards-') as temp:
        root=Path(temp);os.chdir(root)
        try:
            (root/'private').mkdir();(root/'private/ha-token').write_text('unit-fixture-token')
            out=root/'artifacts/smartlife-guest';out.mkdir(parents=True)
            blank=BytesIO();Image.new('RGB',(1080,2400),'black').save(blank,format='PNG');raw=blank.getvalue()
            def frame():
                index=len(frames);identity=f'{index:02d}'
                tree=ET.fromstring('<hierarchy><node package="com.tuya.smartlife" text="Fixture"/></hierarchy>')
                if not missing:
                    ET.SubElement(tree,'node',{'package':'com.tuya.smartlife','text':'Power',
                        'enabled':'true','visible-to-user':'true','clickable':'true','bounds':'[400,1800][600,2000]'})
                    if humidifier:
                        ET.SubElement(tree,'node',{'package':'com.tuya.smartlife','text':'+',
                            'enabled':'true','visible-to-user':'true','clickable':'true','bounds':'[400,600][600,800]'})
                (out/(identity+'.png')).write_bytes(raw)
                step={'capture':identity,'packages':['com.android.settings' if foreign else 'com.tuya.smartlife'],
                      'hierarchy_capture':{'focus_package':'com.tuya.smartlife','focus_stable':True},
                      'screen_image':identity+'.png','matter_snapshot':snap()}
                frames.append(step)
                return tree,['Fixture'],step
            subject.ROOT=root/'private';subject.snapshot=snap;subject.request=request
            subject.selected=lambda:profile
            subject.time=SimpleNamespace(time=lambda:clock[0],monotonic=lambda:clock[0],sleep=sleep)
            report={};result={'device_name':'Fixture'}
            subject.run(report,result,frame,adb)
            data=json.loads((root/'artifacts/entity-functional.json').read_text())
        finally:os.chdir(initial)
    return report,data,trace,frames


report,data,trace,frames=case(lost=True)
assert trace==['tap'],'Failed App command retried or HA wrote'
assert data['checks'][0]['status']=='FAIL_TIMEOUT_30S'
assert len(data['checks'][0]['ha_observations'])==30
assert data['checks'][0]['after_capture']==frames[-1]['capture']
assert report['ha_control']=='FAIL'

for flags in [{'foreign':True},{'missing':True}]:
    _,data,trace,_=case(**flags)
    assert not trace and data['status']!='PASS'

report,data,trace,_=case()
assert trace[:2]==['tap','tap'] and len(trace)==4
assert data['status']=='FUNCTIONAL_EVIDENCE_REQUIRES_VISUAL_REVIEW'
assert report['ha_control']!='PASS'

_,data,trace,_=case(sensor=True,missing=True)
assert len(trace)==2 and all(t[1].endswith('/matter_lab/set_fixture') for t in trace)
assert all(len(c['captures'])==2 for c in data['checks'])
assert all([p['seconds_after_ha_stable'] for p in c['captures']]==[10,30] for c in data['checks'])
assert data['status']=='SENSOR_UPDATES_RECORDED_REQUIRES_VISUAL_REVIEW'
_,data,trace,_=case(sensor=True,missing=True,reverse_already=True)
assert trace==[] and len(data['checks'])==1,'Reverse no-op continued or wrote to HA'
assert data['checks'][0]['status']=='NOT_TESTED_REVERSE_PRECONDITION_ALREADY_MATCHES'
assert data['checks'][0]['captures']==[],'Reverse no-op produced completion captures'
_,data,trace,_=case(humidifier=True)
writes=[t for t in trace if isinstance(t,tuple)]
assert [t[1].rsplit('/',1)[-1] for t in writes]==['turn_on','set_humidity','turn_off'],writes
assert writes[0][3]=='off' and writes[-1][3]=='on','Reverse power test did not change state'
_,data,trace,_=case(dimmable=True)
assert trace[:2]==['tap','tap'] and len(trace)==4
assert [c['status'] for c in data['checks'][:3]]==[
    'PASS_HA_TRANSITION','NOT_TESTED_CONTROL_NOT_IDENTIFIED','PASS_HA_TRANSITION']
assert data['status']=='PARTIAL_CONTROLS_REQUIRE_REVIEW'
assert all(not c.get('ha_api_write') for c in data['checks'] if c.get('direction')!='ha_to_app')
print('PASS: profile allowlist, command timeout/no retry/no HA write, fresh failure frame, foreground and missing-control rejection, phase ordering, sensor-only updates')
