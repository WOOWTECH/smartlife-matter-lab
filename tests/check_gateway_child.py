"""Known single-card navigation only; mocks are not vendor functionality proof."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import copy
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import smartlife_control as subject
import smartlife_type_control as type_control

APP=subject.APP
def node(parent,text='',**attrs):
    return ET.SubElement(parent,'node',{'package':APP,'text':text,'enabled':'true',
        'visible-to-user':'true','clickable':'false',**attrs})
def gateway():
    root=ET.Element('hierarchy',fixture='gateway')
    node(root,**{'resource-id':APP+':id/miniapp_container'})
    for title in ('Home','Gateway','Online device: 0 item'):
        node(root,title)
    card=node(root,**{'class':'android.view.View','bounds':'[42,619][525,1008]'})
    node(card,'Wi-Fi Window Covering Motor',**{'class':'android.widget.TextView','bounds':'[42,861][525,950]'})
    return root

root=gateway()
assert subject.gateway_child_card(root,'cover')['point']==[283,905]
assert subject.gateway_child_card(root,'climate') is None
assert subject.gateway_child_card(root,'switch') is None
root.append(copy.deepcopy(root[-1]))
assert subject.gateway_child_card(root,'cover') is None
root=gateway();root[-1][-1].set('bounds','[0,0][1080,2400]')
assert subject.gateway_child_card(root,'cover') is None
root=gateway();root[-1].set('package','other.app')
assert subject.gateway_child_card(root,'cover') is None

def run(mode,arrives):
    clock=[0.0];trace=[];frames=[]
    done=ET.Element('hierarchy',fixture='completion')
    for label in ('Matter Gateway Fallback','Added successfully'):
        node(done,label)
    button=node(done,'Done',**{'resource-id':APP+':id/btnDone','bounds':'[0,0][100,100]'})
    child=ET.Element('hierarchy',fixture='child')
    node(child,'Wi-Fi Window Covering Motor')
    report={'steps':[]}
    def capture(index,secrets,**kwargs):
        assert kwargs=={'screenshot':False}
        root=done if not frames else (child if arrives and 'child_tap' in trace else gateway())
        frames.append(root)
        return root,[n.get('text') for n in root.iter('node') if n.get('text')]
    capture.last_method={'focus_package':APP,'focus_stable':True}
    def adb(*args,**kwargs):
        if args==('exec-out','screencap','-p'):
            return b'collector-test-placeholder'
        assert args==('shell','input','tap','283','905')
        trace.append('child_tap')
    def type_run(report,result,*args):
        assert result['device_name']=='Wi-Fi Window Covering Motor'
        trace.append('type_phase');result['status']='TEST_ONLY_CHILD_DESTINATION_REACHED'
    original_dir=Path.cwd();old_env={k:os.environ.get(k) for k in ('SMARTLIFE_ENTITY_PROFILE','SMARTLIFE_ENTITY_TOPOLOGY')}
    old_complete=subject.completed_device;old_time=subject.time;old_type=type_control.run
    with TemporaryDirectory(prefix='gateway-child-') as tmp:
        try:
            os.chdir(tmp);Path('artifacts/smartlife-guest').mkdir(parents=True)
            os.environ.update(SMARTLIFE_ENTITY_PROFILE='cover',SMARTLIFE_ENTITY_TOPOLOGY=mode)
            subject.completed_device=lambda root,state:'Matter Gateway Fallback' if root.get('fixture')=='completion' else None
            subject.snapshot=lambda:{'fabric_count':1,'commissioned':True}
            subject.time=SimpleNamespace(monotonic=lambda:clock[0],sleep=lambda seconds:clock.__setitem__(0,clock[0]+seconds))
            type_control.run=type_run
            subject.run(report,0,[],capture,lambda root,names:(button,[0,0,100,100]) if root.get('fixture')=='completion' else None,
                        lambda target:trace.append('Done'),adb)
        finally:
            os.chdir(original_dir);subject.completed_device=old_complete;subject.time=old_time;type_control.run=old_type
            for key,value in old_env.items():
                if value is None:os.environ.pop(key,None)
                else:os.environ[key]=value
    return trace,report

trace,report=run('bridge',True)
assert trace==['Done','child_tap','type_phase']
assert report['post_fabric']['gateway_child_navigation']['status']=='NAVIGATION_ONLY'
trace,report=run('bridge',False)
assert trace==['Done','child_tap'],'Failed navigation was repeated or acted on an unknown panel'
trace,report=run('standalone',False)
assert trace==['Done'],'Standalone unexpectedly navigated a bridge child'
print('PASS bridge-only single reviewed child, no repeat, identified destination required, layout/identity rejection')
