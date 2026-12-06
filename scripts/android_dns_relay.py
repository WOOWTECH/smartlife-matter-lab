"""Start/stop the task-owned guest DNS relay without changing Android policy."""
from pathlib import Path
import json
import os
import re
import shlex
import subprocess
import sys
import time
from android_controller_runtime import get_runtime
from android_node_runtime import safe_report, GUEST_ROOT

OUT=Path('artifacts/guest-dns-relay.json')
MANIFEST=Path('runtime/android-controller/dns-relay-process.json')
REVERSE_REMOTE='tcp:18887'
REVERSE_LOCAL='tcp:18888'

def reverse_targets(listing):
    return [parts[-1] for line in listing.splitlines()
            if len(parts:=line.split())>=3 and parts[-2]==REVERSE_REMOTE]

def cleanup_verified(report, manifest):
    """Positive exit/forward proof must belong to this manifest, never default true."""
    return (manifest.get('owner_run') is not None
            and report.get('cleanup_status')=='verified'
            and report.get('cleanup_owner_run')==manifest['owner_run']
            and report.get('cleanup_case')==manifest.get('case')
            and report.get('process_exit_observed') is True
            and (not manifest.get('adb_reverse')
                 or report.get('adb_reverse_removed_verified') is True))

def adb(*args,timeout=90,serial=None):
    return subprocess.run(['adb',*(['-s',serial] if serial else []),*args],capture_output=True,text=True,timeout=timeout)

def read_report(serial=None):
    try:return json.loads(adb('shell','cat',GUEST_ROOT+'/dns-relay-report.json',serial=serial).stdout)
    except (ValueError,subprocess.TimeoutExpired):return {}

def ready_for_app(report, now=None):
    """Require this launch's fresh genuine commissioning records and a send."""
    guest=report.get('guest',{})
    generated=guest.get('source_generated_at')
    if not isinstance(generated,(int,float)):
        return False
    age=(time.time() if now is None else now)-generated
    return (report.get('status')=='active' and guest.get('status')=='active'
            and isinstance(report.get('launched_pid'),int)
            and guest.get('pid')==report['launched_pid']
            and guest.get('last_round_sent',0)>0 and guest.get('frames_sent',0)>0
            and -1<=age<=8 and 'commissionable' in guest.get('source_kinds',[])
            and bool(guest.get('source_packet_sha256')))

def start():
    report={'requested':True,'status':'preparing'}
    manifest={'owner_run':os.environ.get('GITHUB_RUN_ID','local'),'pid':None,
              'guest_script':GUEST_ROOT+'/android_dns_relay.mjs','reverse_created':False,
              'case':os.environ.get('SMARTLIFE_ENTITY_PROFILE'),'launch_attempted':False}
    serial=None
    def save_manifest():
        MANIFEST.write_text(json.dumps(manifest));MANIFEST.chmod(0o600)
    try:
        runtime=get_runtime();report['runtime']=safe_report(runtime)
        if not runtime.get('ok'):
            report['status']='runtime_unavailable';return
        source_url='http://10.0.2.2:18888/matter-dns/v1.json'
        if os.environ.get('SMARTLIFE_ENTITY_BATCH')=='true':
            selected_serial=adb('get-serialno')
            serial=selected_serial.stdout.strip()
            if selected_serial.returncode or not re.fullmatch('emulator-[0-9]+',serial):
                raise RuntimeError('ExactLabEmulatorSerialRequired')
            if (os.environ.get('GITHUB_ACTIONS')!='true' or
                adb('shell','getprop','ro.kernel.qemu',serial=serial).stdout.strip()!='1'):
                raise RuntimeError('DnsForwardRequiresOwnedLabEmulator')
            manifest['serial']=serial
            manifest['adb_reverse']={'remote':REVERSE_REMOTE,'local':REVERSE_LOCAL}
            save_manifest()
            created=adb('reverse','--no-rebind',REVERSE_REMOTE,REVERSE_LOCAL,serial=serial)
            if created.returncode:raise RuntimeError('LabDnsForwardNotCreated')
            manifest['reverse_created']=True;save_manifest()
            source_url='http://127.0.0.1:18887/matter-dns/v1.json'
            report['source_transport']='owned_adb_reverse_for_dns_source_only'
        report['source_url']=source_url
        for name in ('android_dns_relay.mjs','diagnostic_errors.mjs'):
            if adb('push','scripts/'+name,GUEST_ROOT+'/'+name,serial=serial).returncode:raise RuntimeError('RelayPushFailed')
        argv=[*runtime['adb_argv_prefix'][2:],GUEST_ROOT+'/android_dns_relay.mjs',source_url]
        command='/system/bin/nohup '+shlex.join(argv)+' >'+shlex.quote(GUEST_ROOT+'/dns-relay.log')+' 2>&1 </dev/null & echo $!'
        manifest['launch_attempted']=True;save_manifest()
        launched=adb('shell',command,serial=serial)
        pid=launched.stdout.strip()
        if launched.returncode or not re.fullmatch('[1-9][0-9]*',pid):raise RuntimeError('RelayLaunchFailed')
        report['launched_pid']=int(pid)
        manifest['pid']=int(pid);save_manifest()
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            guest=read_report(serial)
            if guest.get('pid')==int(pid) and guest.get('status') in ('active','failed','stopped'):break
            guest={}
            time.sleep(1)
        report['guest']=guest
        report['status']='active' if guest.get('status')=='active' else 'not_ready'
    except Exception as exc:
        report['status']='setup_failed';report['error_type']=type(exc).__name__
    finally:
        OUT.write_text(json.dumps(report,indent=2))
        print(json.dumps({'guest_dns_relay':report['status']}))

def stop():
    if not MANIFEST.exists():return True
    manifest=json.loads(MANIFEST.read_text());assert manifest['owner_run']==os.environ.get('GITHUB_RUN_ID','local')
    if 'case' in manifest:assert manifest['case']==os.environ.get('SMARTLIFE_ENTITY_PROFILE')
    serial=manifest.get('serial')
    if serial:assert re.fullmatch('emulator-[0-9]+',serial)
    pid=str(manifest['pid']) if manifest.get('pid') else None
    if pid:assert re.fullmatch('[1-9][0-9]*',pid)
    script=manifest['guest_script'];assert isinstance(script,str) and script.startswith('/') and '\0' not in script
    report=json.loads(OUT.read_text()) if OUT.exists() else {}
    report.update(cleanup_status='unverified',cleanup_started_at=time.time(),
                  cleanup_owner_run=manifest['owner_run'],cleanup_case=manifest.get('case'),
                  process_exit_observed=False,force_killed=False,guest_final={},
                  adb_reverse_removed_verified=not bool(manifest.get('adb_reverse')),
                  cleanup_errors=[])
    deadline=time.monotonic()+20  # The batch caller has a25-second outer timeout.
    def error(stage,kind,exit_code=None):
        item={'stage':stage,'error_type':kind}
        if exit_code is not None:item['exit_code']=exit_code
        report['cleanup_errors'].append(item)
    def call(stage,*args):
        remaining=deadline-time.monotonic()
        if remaining<=0:
            error(stage,'CleanupDeadlineExceeded');return None
        try:
            result=adb(*args,serial=serial,timeout=min(3,remaining))
        except Exception as exc:
            error(stage,type(exc).__name__);return None
        if result.returncode:
            error(stage,'AdbNonzeroExit',result.returncode);return None
        return result
    def process():
        if not pid:
            return 'absent' if manifest.get('launch_attempted') is False else 'unknown'
        # An explicit shell observation separates absence from failed transport.
        command=(f"if [ ! -d /proc/{pid} ]; then printf 'WOOW_ABSENT\\n'; "
                 f"else printf 'WOOW_PRESENT\\n'; cat /proc/{pid}/cmdline; fi")
        result=call('process_probe','shell',command)
        if result is None:return 'unknown'
        if result.stdout=='WOOW_ABSENT\n':return 'absent'
        if result.stdout.startswith('WOOW_PRESENT\n'):
            argv=result.stdout.split('\n',1)[1].split('\0')
            return 'owned' if script in argv else 'foreign'
        error('process_probe','MalformedProcessObservation');return 'unknown'
    try:
        state=call('device_state','get-state') if serial else None
        available=not serial or (state is not None and state.stdout.strip()=='device')
        if not available:
            if state is not None:error('device_state','OwnedEmulatorUnavailable')
        else:
            observed=process()
            if observed=='owned':
                call('signal_term','shell','kill','-TERM',pid)
                time.sleep(.2)
                for _ in range(8):
                    observed=process()
                    if observed in ('absent','foreign'):break
                    time.sleep(.25)
                if observed=='owned':
                    killed=call('signal_kill','shell','kill','-KILL',pid)
                    report['force_killed']=killed is not None
                    time.sleep(.2)
                    for _ in range(4):
                        observed=process()
                        if observed in ('absent','foreign'):break
                        time.sleep(.25)
            report['process_observation']=observed
            report['process_exit_observed']=observed=='absent'
            if observed=='absent':
                # A disappearing /proc entry can fail between test-d and cat.
                # Keep that error, and resolve only after a later successful,
                # explicit absence observation. Never infer exit from failure.
                for item in report['cleanup_errors']:
                    if item['stage']=='process_probe':
                        item['resolved_by_positive_absence']=True
            if observed!='absent':error('process_exit','OwnedProcessExitNotObserved')
            if pid and time.monotonic()<deadline:
                final=call('final_report','shell','cat',GUEST_ROOT+'/dns-relay-report.json')
                try:final=json.loads(final.stdout) if final is not None else {}
                except ValueError:final={}
                if final.get('pid')==manifest.get('pid'):report['guest_final']=final
            if manifest.get('adb_reverse'):
                assert manifest['adb_reverse']=={'remote':REVERSE_REMOTE,'local':REVERSE_LOCAL}
                listing=call('reverse_list','reverse','--list')
                targets=reverse_targets(listing.stdout) if listing is not None else None
                if targets==[REVERSE_LOCAL] and manifest.get('reverse_created'):
                    call('reverse_remove','reverse','--remove',REVERSE_REMOTE)
                elif targets:
                    error('reverse_ownership','ForwardNotOwnedByThisRun')
                after=call('reverse_verify','reverse','--list')
                report['adb_reverse_removed_verified']=(after is not None and not reverse_targets(after.stdout))
        verified=(report['process_exit_observed'] and report['adb_reverse_removed_verified']
                  and not any(not (item['stage']=='process_probe' and
                                   item.get('resolved_by_positive_absence') is True)
                              for item in report['cleanup_errors']))
        report['cleanup_status']='verified' if verified else 'unverified'
        return verified
    finally:
        report['cleanup_finished_at']=time.time()
        temporary=OUT.with_suffix('.cleanup-tmp')
        temporary.write_text(json.dumps(report,indent=2));temporary.replace(OUT)

if __name__=='__main__':
    if sys.argv[1]=='stop':raise SystemExit(0 if stop() else 2)
    {'start':start}[sys.argv[1]]()
