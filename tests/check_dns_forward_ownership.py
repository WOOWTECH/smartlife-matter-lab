"""Own only the exact emulator/case forward created by this run. No real adb."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import android_dns_relay as subject

for created,target,expected in [(True,'tcp:18888',True),(False,'tcp:18888',False),
                                (True,'tcp:19999',False),(True,None,True)]:
    with TemporaryDirectory(prefix='dns-forward-owner-') as temp:
        root=Path(temp);manifest=root/'manifest.json';out=root/'report.json'
        manifest.write_text(json.dumps({'owner_run':'42','case':'light_ct','pid':123,
            'serial':'emulator-5554','guest_script':'/own/android_dns_relay.mjs',
            'reverse_created':created,'adb_reverse':{'remote':'tcp:18887','local':'tcp:18888'}}))
        mapping=[target];calls=[]
        def adb(*args,serial=None,timeout=90):
            assert serial=='emulator-5554'
            calls.append(args)
            text=''
            if args==('get-state',):text='device\n'
            elif args==('reverse','--list'):
                text=('emulator-5554 tcp:18887 '+mapping[0]+'\n') if mapping[0] else ''
            elif args==('reverse','--remove','tcp:18887'):
                assert created and mapping[0]=='tcp:18888';mapping[0]=None
            elif args[:2]==('shell','cat'):
                if args[-1].endswith('dns-relay-report.json'):text=json.dumps({'pid':123,'status':'stopped'})
            elif args[0]=='shell' and 'if [ ! -d /proc/123 ]' in args[1]:
                text='WOOW_ABSENT\n'
            else:raise AssertionError(args)
            return SimpleNamespace(returncode=0,stdout=text,stderr='')
        with patch.dict(os.environ,{'GITHUB_RUN_ID':'42','SMARTLIFE_ENTITY_PROFILE':'light_ct'}), \
             patch.object(subject,'MANIFEST',manifest),patch.object(subject,'OUT',out), \
             patch.object(subject,'adb',adb):
            subject.stop()
        result=json.loads(out.read_text())
        assert result['adb_reverse_removed_verified']==expected,(created,target,result)
        assert result['process_exit_observed'] is True
        assert ('reverse','--remove-all') not in calls
        if not created or target!='tcp:18888':
            assert not any(args[:2]==('reverse','--remove') for args in calls)

with TemporaryDirectory(prefix='dns-forward-collision-') as temp:
    root=Path(temp);manifest=root/'manifest.json';out=root/'report.json';calls=[]
    def adb(*args,serial=None,timeout=90):
        calls.append(args)
        if args==('get-serialno',):return SimpleNamespace(returncode=0,stdout='emulator-5554\n')
        assert serial=='emulator-5554'
        if args==('shell','getprop','ro.kernel.qemu'):return SimpleNamespace(returncode=0,stdout='1\n')
        assert args==('reverse','--no-rebind','tcp:18887','tcp:18888')
        return SimpleNamespace(returncode=1,stdout='')
    with patch.dict(os.environ,{'GITHUB_RUN_ID':'42','GITHUB_ACTIONS':'true',
                               'SMARTLIFE_ENTITY_BATCH':'true','SMARTLIFE_ENTITY_PROFILE':'light_ct'}), \
         patch.object(subject,'MANIFEST',manifest),patch.object(subject,'OUT',out), \
         patch.object(subject,'adb',adb),patch.object(subject,'get_runtime',lambda:{'ok':True}):
        subject.start()
    assert json.loads(out.read_text())['status']=='setup_failed'
    assert json.loads(manifest.read_text())['reverse_created'] is False
    assert not any(args[0]=='push' for args in calls)
print('PASS: exact serial, no-rebind collision refusal, no foreign mapping removal, verified owned cleanup')
