"""Verify the full APK and every reported signer before starting Android."""
from pathlib import Path
import json
import os
import re
import subprocess


def signer_digests(output):
    # New SDK releases include SDK ranges before the signer number.
    values = re.findall(r'certificate SHA-256 digest:\s*([0-9a-fA-F]{64})\b', output)
    if not values:
        raise ValueError('No signer certificate SHA-256 found in apksigner output')
    return {value.lower() for value in values}


def verify():
    apk = Path('runtime/smartlife.apk')
    if not apk.exists():
        return
    out = Path('artifacts')
    out.mkdir(exist_ok=True)
    sdk = Path(os.environ['ANDROID_HOME'])
    tools = sorted((sdk / 'build-tools').iterdir(), key=lambda p:
                   tuple(int(x) if x.isdigit() else 0 for x in p.name.split('.')))[-1]
    result = subprocess.run([str(tools / 'apksigner'), 'verify', '--verbose',
                             '--print-certs', str(apk)], capture_output=True, text=True)
    (out / 'apk-signature-verification.txt').write_text(result.stdout + result.stderr)
    result.check_returncode()
    expected = os.environ['SMARTLIFE_CERT_SHA256'].lower().replace(':', '').strip()
    actual = signer_digests(result.stdout + result.stderr)
    if actual != {expected}:
        raise ValueError('APK signer certificate does not match the pinned publisher certificate')
    badging = subprocess.run([str(tools / 'aapt'), 'dump', 'badging', str(apk)],
                             capture_output=True, text=True, check=True).stdout
    if "package: name='com.tuya.smartlife'" not in badging:
        raise ValueError('Not the international Smart Life package')
    report = {'status': 'signature_and_package_verified',
              'apk_certificate_sha256': expected, 'apk_badging': badging.splitlines()[:6],
              'build_tools': tools.name}
    (out / 'apk-verification.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    verify()
