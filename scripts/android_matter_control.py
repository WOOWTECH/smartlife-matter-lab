"""Same guest/node independent commissioning; frozen App evidence is authoritative."""
from pathlib import Path
import ipaddress
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from matter_stack import snapshot

OUT=Path('artifacts')
PRIVATE=Path('runtime/android-controller')
REPORT=OUT/'android-matter-control.json'
SOURCE='independent_android_matterjs_controller'


def adb(*args, timeout=90):
    return subprocess.run(['adb', *args], capture_output=True, text=True, timeout=timeout)


def packet_count(path):
    if not path.exists():
        return None
    return sum(bool(re.search(r'\.(?:15540|5540)(?:\s+>|:)', line)) for line in path.read_text().splitlines())


def run():
    report={'commissioning_source':SOURCE, 'status':'starting', 'attempts':[],
            'smartlife_success_claimed':False, 'started_at':time.time()}
    # Marker is created before any mutation: acceptance must never use post-control fabrics.
    def save():
        REPORT.write_text(json.dumps(report,indent=2))
    save()
    guestroot=None
    try:
        assert os.environ.get('SMARTLIFE_MATTER_PAIRING')=='true'
        assert os.environ.get('SMARTLIFE_CAMERA_CONTROL')!='true'
        app=snapshot()
        (OUT/'matter-app-final.json').write_text(json.dumps(app,indent=2))
        if (OUT/'matter-udp.txt').exists():
            shutil.copyfile(OUT/'matter-udp.txt', OUT/'matter-app-udp.txt')
        report['app_phase_matter_packets']=packet_count(OUT/'matter-app-udp.txt')
        report['app_phase_fabric_count']=app['fabric_count']
        if app['fabric_count']!=0:
            report['status']='skipped_existing_fabric_requires_review'
            return
        stopped=adb('shell','am','force-stop','com.tuya.smartlife')
        if stopped.returncode:
            raise RuntimeError('AppStopFailed')
        from android_node_runtime import safe_report
        from android_controller_runtime import get_runtime
        runtime=get_runtime()
        report['runtime']=safe_report(runtime)
        if not runtime.get('ok'):
            report['status']='android_node_runtime_unavailable'
            return
        guestroot=runtime['privateguestroot']
        prefix=runtime['adb_argv_prefix']
        PRIVATE.mkdir(parents=True,exist_ok=True)
        node_modules=PRIVATE/'node_modules'
        assert (node_modules/'@matter/main/package.json').exists()
        services=json.loads((OUT/'matter-network-host.json').read_text())['services']
        candidates=[(name,value) for name,value in services.items() if value.get('port')==15540 and value.get('public_discovery_txt',{}).get('CM')=='1']
        assert len(candidates)==1
        name,service=candidates[0]
        addresses=[value for value in service['addresses'] if not ipaddress.ip_address(value).is_link_local]
        assert addresses
        pairing=json.loads(Path('runtime/matter/pairing.json').read_text())
        secret=PRIVATE/'input.json'
        secret.write_text(json.dumps({'manual_code':pairing['manual_code'],'addresses':addresses,
          'device_identifier':name,'discriminator':int(service['public_discovery_txt']['D']),
          'vendor_product':service['public_discovery_txt'].get('VP'),
          'ha_token':Path('runtime/matter/ha-token').read_text().strip()}))
        secret.chmod(0o600)
        for local,remote in ((node_modules,guestroot+'/node_modules'),
                             (Path('scripts/android_commissioner.mjs'),guestroot+'/controller.mjs'),
                             (Path('scripts/diagnostic_errors.mjs'),guestroot+'/diagnostic_errors.mjs'),
                             (secret,guestroot+'/input.json')):
            pushed=adb('push',str(local),remote,timeout=180)
            if pushed.returncode:raise RuntimeError('ControllerPushFailed')
        if adb('shell','chmod','600',guestroot+'/input.json').returncode:
            raise RuntimeError('InputPermissionsFailed')
        for mode in ('mdns','known_address'):
            # Do not create a second fabric after a partially completed first attempt.
            before=snapshot()
            if before['fabric_count']!=0:
                report['status']='partial_commissioning_requires_review'
                break
            log=PRIVATE/('controller-'+mode+'.log')
            report['status']='running_'+mode;save()
            with log.open('wb') as stream:
                # Prefix is trusted fixed loader invocation from prepare(); setup code is file-only.
                argv=[*prefix,guestroot+'/controller.mjs',mode]
                invocation=' '.join(shlex.quote(x) for x in argv[2:])
                command='echo $$ > '+shlex.quote(guestroot+'/controller.pid')+'; exec '+invocation
                try:
                    proc=subprocess.run([*argv[:2],command],stdout=stream,stderr=subprocess.STDOUT,timeout=170)
                    code=proc.returncode
                except subprocess.TimeoutExpired:
                    code=None
                    # Exact task PID only, validated numeric; no pkill or broad package/process cleanup.
                    pid=adb('shell','cat',guestroot+'/controller.pid').stdout.strip()
                    if re.fullmatch(r'[1-9][0-9]*',pid):
                        command_line=adb('shell','cat','/proc/'+pid+'/cmdline').stdout
                        if guestroot+'/controller.mjs' in command_line:
                            adb('shell','kill','-TERM',pid)
            result=adb('shell','cat',guestroot+'/result-'+mode+'.json')
            try:
                attempt=json.loads(result.stdout)
                assert attempt['commissioning_source']==SOURCE and attempt['mode']==mode
            except (ValueError,KeyError,AssertionError):
                attempt={'mode':mode,'status':'no_controller_report','commissioning_completed':False}
            attempt['process_exit_code']=code
            attempt['node_after']=snapshot()
            # Only explicit diagnostics; raw library messages/keys never become artifacts.
            raw=log.read_text(errors='replace')
            attempt['private_log_signals']={key:bool(re.search(pattern,raw,re.I)) for key,pattern in {
              'module_missing':r'ERR_MODULE_NOT_FOUND|Cannot find package',
              'permission_denied':r'EACCES|EPERM|Permission denied',
              'network_unreachable':r'ENETUNREACH|EHOSTUNREACH',
              'discovery_timeout':r'No device could be commissioned|DeviceNotDiscovered|discovery.*timed out',
              'pase_mentioned':r'\bPASE\b', 'add_noc_mentioned':r'AddNOC|Add NOC',
              'operational_discovery_timeout':r'operational.*(?:timeout|timed out|discover)',
            }.items()}
            report['attempts'].append(attempt);save()
            if attempt.get('commissioning_completed'):
                report['status']='completed_control' if attempt.get('status')=='passed' else 'commissioned_controls_incomplete'
                break
        else:
            report['status']='control_failed'
    except Exception as exc:
        report['status']='control_setup_failed'
        report['error_type']=type(exc).__name__
    finally:
        if guestroot:
            # Private controller and credentials expire with this emulator. Delete only our input.
            report['private_input_removed']=adb('shell','rm','-f',guestroot+'/input.json').returncode==0
        report['finished_at']=time.time()
        report['all_phase_matter_packets']=packet_count(OUT/'matter-udp.txt')
        save()
        print(json.dumps({'independent_android_control':report['status'],'smartlife_success_claimed':False}))

if __name__=='__main__':run()
