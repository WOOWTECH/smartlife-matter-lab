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
              'case':os.environ.get('SMARTLIFE_ENTITY_PROFILE')}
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
    if not MANIFEST.exists():return
    manifest=json.loads(MANIFEST.read_text());assert manifest['owner_run']==os.environ.get('GITHUB_RUN_ID','local')
    if 'case' in manifest:assert manifest['case']==os.environ.get('SMARTLIFE_ENTITY_PROFILE')
    serial=manifest.get('serial')
    if serial:
        assert re.fullmatch('emulator-[0-9]+',serial)
        state=adb('get-state',serial=serial)
        if state.returncode or state.stdout.strip()!='device':raise RuntimeError('OwnedEmulatorUnavailableForCleanup')
    pid=str(manifest['pid']) if manifest.get('pid') else None
    if pid:assert re.fullmatch('[1-9][0-9]*',pid)
    def owned():return bool(pid) and manifest['guest_script'] in adb('shell','cat','/proc/'+pid+'/cmdline',serial=serial).stdout
    if owned():adb('shell','kill','-TERM',pid,serial=serial)
    for _ in range(10):
        if not owned():break
        time.sleep(.5)
    forced=False
    if owned():adb('shell','kill','-KILL',pid,serial=serial);forced=True
    report=json.loads(OUT.read_text()) if OUT.exists() else {}
    final=read_report(serial) if pid else {}
    if final.get('pid')!=manifest.get('pid'):final={}
    report.update(guest_final=final,process_exit_observed=not owned(),force_killed=forced)
    if manifest.get('adb_reverse'):
        assert manifest['adb_reverse']=={'remote':REVERSE_REMOTE,'local':REVERSE_LOCAL}
        listing=adb('reverse','--list',serial=serial)
        targets=reverse_targets(listing.stdout)
        if listing.returncode==0 and targets==[REVERSE_LOCAL] and manifest.get('reverse_created'):
            adb('reverse','--remove',REVERSE_REMOTE,serial=serial)
        after=adb('reverse','--list',serial=serial)
        report['adb_reverse_removed_verified']=(after.returncode==0 and not reverse_targets(after.stdout))
    OUT.write_text(json.dumps(report,indent=2))

if __name__=='__main__':{'start':start,'stop':stop}[sys.argv[1]]()
