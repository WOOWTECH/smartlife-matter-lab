"""Actual disposable Android process/forward cleanup; never an App/Matter PASS."""
from pathlib import Path
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from android_node_runtime import prepare, node_argv, safe_report, GUEST_ROOT


def main():
    if os.environ.get('GITHUB_ACTIONS')!='true' or not os.environ.get('GITHUB_RUN_ID','').isdigit():
        raise RuntimeError('RequiresOwnedGithubRunner')
    repo=Path.cwd().resolve();out=repo/'artifacts/cleanup-diagnostic'
    out.mkdir(parents=True,exist_ok=False)
    serial='';runtime=None;owned=[]
    summary={'scope':'ACTUAL_ANDROID_PROCESS_FIXTURE_NOT_SMARTLIFE_OR_MATTER',
             'run':os.environ['GITHUB_RUN_ID'],'physical_devices':False,
             'app_installed':False,'vendor_login':False,'cases':[],'status':'running'}
    def save():
        (out/'summary.json').write_text(json.dumps(summary,indent=2))
    def adb(*args,device=None,timeout=12):
        return subprocess.run(['adb',*(['-s',device or serial] if device or serial else []),*args],
                              capture_output=True,text=True,timeout=timeout)
    def must(result):
        if result.returncode:raise RuntimeError('OwnedAdbCommandFailed')
        return result.stdout
    def stop(work,case):
        env={**os.environ,'SMARTLIFE_ENTITY_PROFILE':case}
        result=subprocess.run([sys.executable,str(repo/'scripts/android_dns_relay.py'),'stop'],
                              cwd=work,env=env,capture_output=True,text=True,timeout=25)
        report=json.loads((work/'artifacts/guest-dns-relay.json').read_text())
        return result.returncode,report
    def independent_absence(pid):
        command=f"if [ -d /proc/{pid} ]; then printf 'PRESENT'; else printf 'ABSENT'; fi"
        return must(adb('shell',command))=='ABSENT'
    def independent_reverse_absence():
        return not any('tcp:18887' in line.split() for line in must(adb('reverse','--list')).splitlines())
    save()
    try:
        devices=must(adb('devices')).splitlines()[1:]
        devices=[x.split() for x in devices if x.strip()]
        if len(devices)!=1 or len(devices[0])<2 or devices[0][1]!='device':
            raise RuntimeError('ExactlyOneDisposableEmulatorRequired')
        serial=devices[0][0]
        if not re.fullmatch('emulator-[0-9]+',serial):raise RuntimeError('PhysicalDeviceForbidden')
        if must(adb('shell','getprop','ro.kernel.qemu')).strip()!='1':raise RuntimeError('PhysicalDeviceForbidden')
        runtime=prepare(adb_prefix=['adb','-s',serial])
        summary['node_runtime']=safe_report(runtime)
        if not runtime.get('ok'):raise RuntimeError('GuestNodeRuntimeUnavailable')
        script=GUEST_ROOT+'/android_dns_relay.mjs'
        report_path=GUEST_ROOT+'/dns-relay-report.json'
        must(adb('push',str(repo/'fixtures/cleanup-process-fixture.mjs'),script))
        for case,mode in [('normal_term','term'),('forced_kill','ignore-term'),('unavailable_serial','term')]:
            record={'case':case,'status':'running'};summary['cases'].append(record);save()
            work=repo/'runtime/cleanup-diagnostic'/case
            (work/'runtime/android-controller').mkdir(parents=True,exist_ok=False)
            (work/'artifacts').mkdir()
            if not independent_reverse_absence():raise RuntimeError('ExistingForwardNotOwned')
            must(adb('reverse','--no-rebind','tcp:18887','tcp:18888'))
            argv=node_argv(runtime,script,mode,report_path)
            # node_argv quotes the complete fixed remote invocation once.
            remote='/system/bin/nohup '+argv[-1]+' >'+shlex.quote(GUEST_ROOT+'/cleanup-fixture.log')+' 2>&1 </dev/null & echo $!'
            pid_text=must(adb('shell',remote)).strip()
            if not re.fullmatch('[1-9][0-9]*',pid_text):raise RuntimeError('FixturePidNotObserved')
            pid=int(pid_text)
            manifest={'owner_run':os.environ['GITHUB_RUN_ID'],'case':case,'pid':pid,
                      'serial':serial,'guest_script':script,'launch_attempted':True,
                      'reverse_created':True,'adb_reverse':{'remote':'tcp:18887','local':'tcp:18888'}}
            manifest_path=work/'runtime/android-controller/dns-relay-process.json'
            manifest_path.write_text(json.dumps(manifest));manifest_path.chmod(0o600)
            owned.append({'work':work,'case':case,'manifest':manifest,'pid':pid})
            (work/'artifacts/guest-dns-relay.json').write_text(json.dumps({'status':'active','scope':summary['scope']}))
            deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                response=adb('shell','cat',report_path)
                try:data=json.loads(response.stdout)
                except ValueError:data={}
                if response.returncode==0 and data.get('pid')==pid and data.get('status')=='active':break
                time.sleep(.2)
            else:raise RuntimeError('LiveFixtureNotReady')
            record['live_pid_observed']=pid
            target=out/case;target.mkdir()
            if case=='unavailable_serial':
                missing='emulator-65532'
                if any(x[0]==missing for x in devices):raise RuntimeError('FaultSerialMustBeAbsent')
                manifest_path.write_text(json.dumps({**manifest,'serial':missing}))
                rc,fault=stop(work,case)
                (target/'fault-unavailable.json').write_text(json.dumps(fault,indent=2))
                assert rc!=0 and fault['cleanup_status']=='unverified'
                assert fault['process_exit_observed'] is False and fault['adb_reverse_removed_verified'] is False
                assert not independent_absence(pid), 'The original process must still exist during fault injection'
                record['fault_injection']='manifest serial set to a positively unattached emulator, then restored'
                record['fault_exit_code']=rc
                manifest_path.write_text(json.dumps(manifest))
            rc,report=stop(work,case)
            (target/'cleanup-result.json').write_text(json.dumps(report,indent=2))
            assert rc==0 and report['cleanup_status']=='verified'
            assert report['process_exit_observed'] is True and report['adb_reverse_removed_verified'] is True
            assert report['force_killed'] is (case=='forced_kill')
            absent=independent_absence(pid);forward_absent=independent_reverse_absence()
            assert absent and forward_absent
            record.update(status='PASS',cleanup_verified=True,independent_proc_absent=absent,
                          independent_reverse_absent=forward_absent,force_killed=report['force_killed'])
            save()
        summary['status']='PASS_ANDROID_CLEANUP_CONTRACT_ONLY'
    except Exception as error:
        summary.update(status='FAIL_DIAGNOSTIC',error_type=type(error).__name__)
        if re.fullmatch('[A-Za-z][A-Za-z0-9]{0,90}',str(error)):summary['error']=str(error)
    finally:
        recovery=[]
        for item in owned:
            try:
                work=item['work'];manifest_path=work/'runtime/android-controller/dns-relay-process.json'
                manifest_path.write_text(json.dumps(item['manifest']))
                absent=independent_absence(item['pid'])
                if not absent or not independent_reverse_absence():
                    rc,report=stop(work,item['case'])
                    (out/(item['case']+'-final-recovery.json')).write_text(json.dumps(report,indent=2))
                recovery.append({'case':item['case'],'proc_absent':independent_absence(item['pid']),
                                 'reverse_absent':independent_reverse_absence()})
            except Exception as error:recovery.append({'case':item['case'],'verified':False,'error_type':type(error).__name__})
        summary['final_owned_resource_checks']=recovery
        summary['all_owned_resources_verified_absent']=(len(owned)==3 and all(
            x.get('proc_absent') is True and x.get('reverse_absent') is True for x in recovery))
        if not summary['all_owned_resources_verified_absent']:summary['status']='FAIL_CLEANUP_UNVERIFIED'
        save()
        files={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest()
               for p in out.rglob('*') if p.is_file() and p.name!='SHA256SUMS.json'}
        (out/'SHA256SUMS.json').write_text(json.dumps(files,indent=2))
    print(json.dumps({'status':summary['status'],'scope':summary['scope']}))
    return 0 if summary['status']=='PASS_ANDROID_CLEANUP_CONTRACT_ONLY' else 1


if __name__=='__main__':raise SystemExit(main())
