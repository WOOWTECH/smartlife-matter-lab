from pathlib import Path
import os,subprocess,zipfile
sdk=Path(os.environ['ANDROID_HOME']);tools=sorted((sdk/'build-tools').iterdir(),key=lambda p:tuple(int(x) if x.isdigit() else 0 for x in p.name.split('.')))[-1]
jar=sdk/'platforms/android-35/android.jar';work=Path('runtime/probe');work.mkdir(parents=True,exist_ok=True);classes=work/'classes';classes.mkdir(exist_ok=True);dex=work/'dex';dex.mkdir(exist_ok=True)
def run(*args):subprocess.run([str(x) for x in args],check=True)
run('javac','-source','8','-target','8','-classpath',jar,'-d',classes,*Path('probe/src').rglob('*.java'))
run(tools/'d8','--min-api','26','--lib',jar,'--output',dex,*classes.rglob('*.class'))
run(tools/'aapt','package','-f','-M','probe/AndroidManifest.xml','-I',jar,'-F',work/'unsigned.apk')
with zipfile.ZipFile(work/'unsigned.apk','a') as z:z.write(dex/'classes.dex','classes.dex')
run('keytool','-genkeypair','-noprompt','-keystore',work/'debug.keystore','-storepass','android','-keypass','android','-alias','lab','-keyalg','RSA','-validity','2','-dname','CN=WOOW disposable transport probe')
run(tools/'apksigner','sign','--ks',work/'debug.keystore','--ks-pass','pass:android','--out',work/'probe.apk',work/'unsigned.apk')
