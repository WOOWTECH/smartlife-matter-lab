from pathlib import Path
import os,subprocess,json,time,re,sys
OUT=Path('artifacts');OUT.mkdir(exist_ok=True);report={'status':'running','smart_life_app':'not_installed','smart_life_login':'not_run','smart_life_matter_pairing':'not_run','ha_control':'not_run','reverse_sync':'not_run'}
BATCH=os.environ.get('SMARTLIFE_ENTITY_BATCH')=='true'
def adb(*args,check=True,binary=False,timeout=180):
 r=subprocess.run(['adb',*args],capture_output=True,text=not binary,timeout=timeout)
 if check and r.returncode:raise RuntimeError('adb '+args[0]+': '+str(r.stdout)[-1200:]+str(r.stderr)[-1200:])
 return r.stdout
def matter_discovery(stage, service_type='_matterc._udp.'):
 adb('shell','am','force-stop','io.woowtech.matterlab.probe')
 adb('shell','run-as','io.woowtech.matterlab.probe','rm','-f','files/matter-probe.json')
 adb('shell','am','start','-n','io.woowtech.matterlab.probe/.MatterProbe','--es','service_type',service_type)
 result={}; deadline=time.monotonic()+60
 while time.monotonic()<deadline:
  try:result=json.loads(adb('shell','run-as','io.woowtech.matterlab.probe','cat','files/matter-probe.json',check=False))
  except ValueError:pass
  if result.get('completed'):break
  time.sleep(2)
 result['stage']=stage
 (OUT/('matter-discovery-'+stage+'.json')).write_text(json.dumps(result,indent=2))
 host=OUT/'matter-network-host.json'
 if host.exists():(OUT/('matter-host-'+stage+'.json')).write_text(host.read_text())
 return result
try:
 adb('wait-for-device');report['android']={k:adb('shell','getprop',k).strip() for k in ['ro.build.version.release','ro.build.version.sdk','ro.product.cpu.abilist','ro.dalvik.vm.native.bridge']}
 report['network_inventory']=adb('shell','ip','-6','addr',check=False)
 report['google_play_installed']='com.android.vending' in adb('shell','pm','list','packages','com.android.vending')
 adb('install','-r','runtime/probe/probe.apk')
 from wifi_preflight import enable as enable_lab_wifi
 report['wifi_preflight']=enable_lab_wifi(adb, 'before_network_baseline', require_validated=BATCH)
 if not BATCH:adb('shell','am','start','-n','io.woowtech.matterlab.probe/.MainActivity')
 started=time.monotonic();latest={}
 while not BATCH and time.monotonic()-started<90:
  try:latest=json.loads(adb('shell','run-as','io.woowtech.matterlab.probe','cat','files/probe.json',check=False))
  except (ValueError,RuntimeError):pass
  if latest.get('completed'):break
  time.sleep(2)
 report['network_probe']=latest;report['probe_wall_seconds']=round(time.monotonic()-started,2)
 if not BATCH and not latest.get('completed'):
  report['probe_failure']='Network probe did not signal completion within 90 seconds'
  (OUT/'probe-android-runtime.log').write_text(adb('logcat','-d','-s','AndroidRuntime:*',check=False))
 if not BATCH:(OUT/'network-probe.png').write_bytes(adb('exec-out','screencap','-p',binary=True))
 report['transport_status']=('not_run_in_entity_batch' if BATCH else ('host_tcp_and_mdns_observed' if latest.get('host_tcp') and latest.get('mdns_resolved') and latest.get('resolved_service_tcp') else 'network_gap_observed'))
 apk=Path('runtime/smartlife.apk')
 if apk.exists():
  verification=json.loads((OUT/'apk-verification.json').read_text())
  assert verification['status']=='signature_and_package_verified'
  if os.environ.get('SMARTLIFE_CAMERA_CONTROL')=='true':
   from camera_probe import independent_camera
   independent_camera(adb)
  report['apk_certificate_sha256']=verification['apk_certificate_sha256'];report['apk_badging']=verification['apk_badging']
  if os.environ.get('SMARTLIFE_MATTER_PAIRING','').lower()=='true':
   adb('shell','svc','bluetooth','enable',check=False)
   adb('shell','cmd','location','set-location-enabled','true',check=False)
   report['bluetooth_setting']=adb('shell','settings','get','global','bluetooth_on',check=False).strip()
  adb('install','-r',str(apk));report['smart_life_app']='installed'
  if os.environ.get('SMARTLIFE_MATTER_PAIRING','').lower()=='true':
   required=['android.permission.ACCESS_COARSE_LOCATION','android.permission.ACCESS_FINE_LOCATION','android.permission.BLUETOOTH_SCAN','android.permission.BLUETOOTH_CONNECT','android.permission.BLUETOOTH_ADVERTISE','android.permission.POST_NOTIFICATIONS','android.permission.CAMERA']
   for permission in required:adb('shell','pm','grant','com.tuya.smartlife',permission)
   package_state=adb('shell','dumpsys','package','com.tuya.smartlife')
   report['pregranted_lab_permissions']={permission:bool(re.search(re.escape(permission)+r': granted=true',package_state)) for permission in required}
   if not all(report['pregranted_lab_permissions'].values()):raise RuntimeError('LabPermissionsNotGranted')
   report['location_setting']=adb('shell','cmd','location','is-location-enabled',check=False).strip()
  if os.environ.get('SMARTLIFE_MATTER_PAIRING','').lower()=='true' and not BATCH:
   matter_discovery('udp-control', '_matterlab._udp.')
   matter_discovery('baseline')
   if os.environ.get('SMARTLIFE_MDNS_REFLECTOR','').lower()=='true':
    Path('runtime/matter/enable-reflector').touch()
    time.sleep(2)
    matter_discovery('reflected')
   if os.environ.get('SMARTLIFE_DNS_PROXY','').lower()=='true':
    Path('runtime/matter/enable-dns-proxy').touch()
    deadline=time.monotonic()+30
    while time.monotonic()<deadline:
     host=json.loads((OUT/'matter-network-host.json').read_text())
     if host.get('dns_proxy',{}).get('status') in ('active','error'):break
     time.sleep(1)
    matter_discovery('dns-proxy')
  if os.environ.get('SMARTLIFE_PAIRING_METHOD') in ('qr_guest_dns_relay','manual_guest_dns_relay'):
   from android_dns_relay import start as start_guest_relay, ready_for_app as relay_ready_for_app, read_report as read_guest_relay
   start_guest_relay()
   report['dns_relay_before_app']=json.loads((OUT/'guest-dns-relay.json').read_text())
   if not relay_ready_for_app(report['dns_relay_before_app']):
    raise RuntimeError('LabGenuineDnsRelayNotReadyBeforeApp')
  from wifi_preflight import wait_ready as wait_for_wifi
  report['wifi_before_app']=wait_for_wifi(adb, 'immediately_before_app', require_validated=BATCH)
  if not report['wifi_before_app'].get('ready'):
   if BATCH:
    from android_internet_probe import run as observe_internet
    report['internet_diagnostic']=observe_internet('wifi_before_app_failure')
   raise RuntimeError('LabDefaultWifiTransportNotObservedBeforeApp')
  if os.environ.get('SMARTLIFE_PAIRING_METHOD') in ('qr_guest_dns_relay','manual_guest_dns_relay'):
   report['dns_relay_at_launch']={**report['dns_relay_before_app'],'guest':read_guest_relay()}
   if not relay_ready_for_app(report['dns_relay_at_launch']):
    raise RuntimeError('LabGenuineDnsRelayLostBeforeApp')
  if os.environ.get('SMARTLIFE_HA_SERVICE_AUDIT', '').lower() == 'true':
   from entity_audit_process import require_ready, diagnostics as audit_diagnostics
   from entity_profiles import primary_entity
   identity_file=OUT/'ha-service-identity.json'
   identity=json.loads(identity_file.read_text()) if identity_file.exists() else {}
   identity['at_launch']=audit_diagnostics(Path.cwd().resolve(), os.environ['GITHUB_RUN_ID'], os.environ['SMARTLIFE_ENTITY_PROFILE'])
   identity_file.write_text(json.dumps(identity,indent=2))
   try:
    report['ha_service_audit_at_launch']=require_ready(Path.cwd().resolve(), os.environ['GITHUB_RUN_ID'], os.environ['SMARTLIFE_ENTITY_PROFILE'], primary_entity())
   except Exception:
    raise RuntimeError('HaServiceAuditLostBeforeApp') from None
  adb('shell','monkey','-p','com.tuya.smartlife','-c','android.intent.category.LAUNCHER','1');time.sleep(15)
  from smartlife_guest import fresh_hierarchy, run as run_guest
  import xml.etree.ElementTree as ET
  root, report['initial_ui_capture'] = fresh_hierarchy()
  (OUT/'smartlife-ui.xml').write_text(ET.tostring(root, encoding='unicode'))
  (OUT/'smartlife.png').write_bytes(adb('exec-out','screencap','-p',binary=True))
  guest=run_guest()
  from smartlife_diagnostics import collect
  try:
   collect(adb)
  except Exception as diagnostic_error:
   report['diagnostics_error_type']=type(diagnostic_error).__name__
  report['smart_life_guest']={k:v for k,v in guest.items() if k!='steps'}
  report['smart_life_matter_pairing']=guest.get('matter_pairing','not_run')
  report['ha_control']=guest.get('ha_control','not_run');report['reverse_sync']=guest.get('reverse_sync','not_run')
  if guest.get('app_ui_observed'):report['smart_life_app']='launched_ui_visible'
  else:raise RuntimeError('Smart Life UI was not observed after handling visible system prompts')
 else:
  adb('shell','am','start','-a','android.intent.action.VIEW','-d','market://details?id=com.tuya.smartlife');time.sleep(6)
  (OUT/'play-store.png').write_bytes(adb('exec-out','screencap','-p',binary=True))
  adb('shell','uiautomator','dump','/sdcard/lab-window.xml');adb('pull','/sdcard/lab-window.xml',str(OUT/'play-store-ui.xml'))
  report['smart_life_app']='requires_google_play_sign_in_or_verified_apk'
 report['status']='failed' if report.get('probe_failure') else 'android_environment_verified';
 if report.get('probe_failure'):sys.exitcode=1
 report['acceptance']=report.get('smart_life_guest',{}).get('acceptance','NOT_ACCEPTED: App checks not completed')
except Exception as e:report['status']='failed';report['error']=str(e);sys.exitcode=1
finally:
 (OUT/'android-report.json').write_text(json.dumps(report,indent=2))
 print(json.dumps({k:report.get(k) for k in ['status','transport_status','smart_life_app','smart_life_matter_pairing','error']},indent=2))
 with open(os.environ.get('GITHUB_STEP_SUMMARY',str(OUT/'summary.md')),'a') as f:
  f.write('# Android / Smart Life lab evidence\n\n```json\n'+json.dumps(report,indent=2)+'\n```\n')
sys.exit(getattr(sys,'exitcode',0))
