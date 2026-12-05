"""Record official distribution; optionally download an operator-pinned APK."""
from pathlib import Path
import os,urllib.request,urllib.parse,re,json,hashlib,sys
out=Path('artifacts');out.mkdir(exist_ok=True);runtime=Path('runtime');runtime.mkdir(exist_ok=True)
report={'package':'com.tuya.smartlife','official_page':'https://e.tuya.com/smartlife/','apk_status':'not_supplied','smart_life_pairing':'not_run'}
try:
 req=urllib.request.Request(report['official_page'],headers={'User-Agent':'Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/130.0.0.0 Mobile Safari/537.36'})
 with urllib.request.urlopen(req,timeout=30) as r:page=r.read().decode()
 match=re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',page)
 data=json.loads(match.group(1))['props']['pageProps']['pageProps'];url=data['appInfo']['downloadUrl'];report.update(official_download_host=urllib.parse.urlsplit(url).hostname,official_region=data.get('code'),official_distribution='Google Play' if 'play.google.com' in url else 'other official destination')
except Exception as e:report['official_lookup_error']=type(e).__name__
url=os.environ.get('SMARTLIFE_APK_URL','').strip();sha=os.environ.get('SMARTLIFE_APK_SHA256','').lower().strip();cert=os.environ.get('SMARTLIFE_CERT_SHA256','').lower().replace(':','').strip()
try:
 if url:
  if urllib.parse.urlsplit(url).scheme!='https' or not re.fullmatch('[0-9a-f]{64}',sha) or not re.fullmatch('[0-9a-f]{64}',cert):raise ValueError('HTTPS APK URL, SHA256 and certificate SHA256 are all required')
  dest=runtime/'smartlife.apk';digest=hashlib.sha256();size=0
  with urllib.request.urlopen(url,timeout=60) as r, dest.open('wb') as f:
   while chunk:=r.read(1024*1024):
    size+=len(chunk)
    if size>400*1024*1024:raise ValueError('APK exceeds 400 MiB limit')
    digest.update(chunk);f.write(chunk)
  if digest.hexdigest()!=sha:raise ValueError('APK SHA256 mismatch')
  report.update(apk_status='downloaded_hash_verified',apk_sha256=sha,apk_size=size,source_host=urllib.parse.urlsplit(url).hostname,expected_certificate_sha256=cert)
 else:report['next_requirement']='Install from Google Play using operator sign-in, or supply a verified international com.tuya.smartlife APK with hashes.'
except Exception as e:report['apk_status']='failed';report['error']=str(e);sys.exitcode=1
finally:(out/'distribution.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report));sys.exit(getattr(sys,'exitcode',0))
