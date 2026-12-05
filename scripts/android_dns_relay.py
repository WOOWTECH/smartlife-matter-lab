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

def adb(*args,timeout=90):
    return subprocess.run(['adb',*args],capture_output=True,text=True,timeout=timeout)

def read_report():
    try:return json.loads(adb('shell','cat',GUEST_ROOT+'/dns-relay-report.json').stdout)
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
    try:
        runtime=get_runtime();report['runtime']=safe_report(runtime)
        if not runtime.get('ok'):
            report['status']='runtime_unavailable';return
        for name in ('android_dns_relay.mjs','diagnostic_errors.mjs'):
            if adb('push','scripts/'+name,GUEST_ROOT+'/'+name).returncode:raise RuntimeError('RelayPushFailed')
        argv=[*runtime['adb_argv_prefix'][2:],GUEST_ROOT+'/android_dns_relay.mjs']
        command='/system/bin/nohup '+shlex.join(argv)+' >'+shlex.quote(GUEST_ROOT+'/dns-relay.log')+' 2>&1 </dev/null & echo $!'
        launched=adb('shell',command)
        pid=launched.stdout.strip()
        if launched.returncode or not re.fullmatch('[1-9][0-9]*',pid):raise RuntimeError('RelayLaunchFailed')
        report['launched_pid']=int(pid)
        MANIFEST.write_text(json.dumps({'owner_run':os.environ.get('GITHUB_RUN_ID','local'),'pid':int(pid),'guest_script':GUEST_ROOT+'/android_dns_relay.mjs'}));MANIFEST.chmod(0o600)
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            guest=read_report()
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
    pid=str(manifest['pid']);assert re.fullmatch('[1-9][0-9]*',pid)
    def owned():return manifest['guest_script'] in adb('shell','cat','/proc/'+pid+'/cmdline').stdout
    if owned():adb('shell','kill','-TERM',pid)
    for _ in range(10):
        if not owned():break
        time.sleep(.5)
    forced=False
    if owned():adb('shell','kill','-KILL',pid);forced=True
    report=json.loads(OUT.read_text()) if OUT.exists() else {}
    report.update(guest_final=read_report(),process_exit_observed=not owned(),force_killed=forced)
    OUT.write_text(json.dumps(report,indent=2))

if __name__=='__main__':{'start':start,'stop':stop}[sys.argv[1]]()
