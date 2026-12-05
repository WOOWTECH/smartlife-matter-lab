from pathlib import Path
import os,subprocess,json,time,re,sys
OUT=Path('artifacts');OUT.mkdir(exist_ok=True);report={'status':'running','smart_life_app':'not_installed','smart_life_login':'not_run','smart_life_matter_pairing':'not_run','ha_control':'not_run','reverse_sync':'not_run'}
def adb(*args,check=True,binary=False):
 r=subprocess.run(['adb',*args],capture_output=True,text=not binary,timeout=180)
 if check and r.returncode:raise RuntimeError('adb '+args[0]+': '+str(r.stdout)[-1200:]+str(r.stderr)[-1200:])
 return r.stdout
try:
 adb('wait-for-device');report['android']={k:adb('shell','getprop',k).strip() for k in ['ro.build.version.release','ro.build.version.sdk','ro.product.cpu.abilist','ro.dalvik.vm.native.bridge']}
 report['network_inventory']=adb('shell','ip','-6','addr',check=False)
 report['google_play_installed']='com.android.vending' in adb('shell','pm','list','packages','com.android.vending')
 adb('install','-r','runtime/probe/probe.apk');adb('shell','am','start','-n','io.woowtech.matterlab.probe/.MainActivity')
 started=time.monotonic();latest={}
 while time.monotonic()-started<90:
  try:latest=json.loads(adb('shell','run-as','io.woowtech.matterlab.probe','cat','files/probe.json',check=False))
  except (ValueError,RuntimeError):pass
  if latest.get('completed'):break
  time.sleep(2)
 report['network_probe']=latest;report['probe_wall_seconds']=round(time.monotonic()-started,2)
 if not latest.get('completed'):
  report['probe_failure']='Network probe did not signal completion within 90 seconds'
  (OUT/'probe-android-runtime.log').write_text(adb('logcat','-d','-s','AndroidRuntime:*',check=False))
 (OUT/'network-probe.png').write_bytes(adb('exec-out','screencap','-p',binary=True))
 report['transport_status']='host_tcp_and_mdns_observed' if latest.get('host_tcp') and latest.get('mdns_resolved') and latest.get('resolved_service_tcp') else 'network_gap_observed'
 apk=Path('runtime/smartlife.apk')
 if apk.exists():
  sdk=Path(os.environ['ANDROID_HOME']);tools=sorted((sdk/'build-tools').iterdir(),key=lambda p:tuple(int(x) if x.isdigit() else 0 for x in p.name.split('.')))[-1]
  sig=subprocess.run([str(tools/'apksigner'),'verify','--print-certs',str(apk)],capture_output=True,text=True,check=True).stdout
  actual=re.search(r'Signer #1 certificate SHA-256 digest: ([0-9a-f]+)',sig).group(1)
  assert actual==os.environ['SMARTLIFE_CERT_SHA256'].lower().replace(':',''),'Signer certificate mismatch'
  badging=subprocess.run([str(tools/'aapt'),'dump','badging',str(apk)],capture_output=True,text=True,check=True).stdout
  assert "package: name='com.tuya.smartlife'" in badging,'Not the international Smart Life package'
  report['apk_certificate_sha256']=actual;report['apk_badging']=badging.splitlines()[:6]
  adb('install','-r',str(apk));report['smart_life_app']='installed'
  adb('shell','monkey','-p','com.tuya.smartlife','-c','android.intent.category.LAUNCHER','1');time.sleep(15)
  adb('shell','uiautomator','dump','/sdcard/lab-window.xml');adb('pull','/sdcard/lab-window.xml',str(OUT/'smartlife-ui.xml'))
  if 'com.tuya.smartlife' not in (OUT/'smartlife-ui.xml').read_text():raise RuntimeError('Smart Life UI was not visible after launch')
  report['smart_life_app']='launched_ui_visible';(OUT/'smartlife.png').write_bytes(adb('exec-out','screencap','-p',binary=True))
  from smartlife_guest import run as run_guest
  guest=run_guest()
  report['smart_life_guest']={k:v for k,v in guest.items() if k!='steps'}
 else:
  adb('shell','am','start','-a','android.intent.action.VIEW','-d','market://details?id=com.tuya.smartlife');time.sleep(6)
  (OUT/'play-store.png').write_bytes(adb('exec-out','screencap','-p',binary=True))
  adb('shell','uiautomator','dump','/sdcard/lab-window.xml');adb('pull','/sdcard/lab-window.xml',str(OUT/'play-store-ui.xml'))
  report['smart_life_app']='requires_google_play_sign_in_or_verified_apk'
 report['status']='failed' if report.get('probe_failure') else 'android_environment_verified';
 if report.get('probe_failure'):sys.exitcode=1
 report['acceptance']='NOT_ACCEPTED: Smart Life pairing and controls have not been exercised'
except Exception as e:report['status']='failed';report['error']=str(e);sys.exitcode=1
finally:
 (OUT/'android-report.json').write_text(json.dumps(report,indent=2))
 print(json.dumps({k:report.get(k) for k in ['status','transport_status','smart_life_app','smart_life_matter_pairing','error']},indent=2))
 with open(os.environ.get('GITHUB_STEP_SUMMARY',str(OUT/'summary.md')),'a') as f:
  f.write('# Android / Smart Life lab evidence\n\n```json\n'+json.dumps(report,indent=2)+'\n```\n')
sys.exit(getattr(sys,'exitcode',0))
