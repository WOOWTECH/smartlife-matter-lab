"""Keep raw app logs private; publish only fixed diagnostic counters."""
from pathlib import Path
import json
import re


def collect(adb):
    pid = adb('shell', 'pidof', 'com.tuya.smartlife', check=False).strip().split()
    if not pid or not pid[0].isdigit():
        return
    raw_bytes = adb('logcat', '-d', '-v', 'brief', check=False, binary=True)
    raw = raw_bytes.decode('utf-8', errors='replace')
    private = Path('runtime/smartlife-logcat.txt')
    private.write_text(raw)
    private.chmod(0o600)
    patterns = {
        'network_unreachable': r'network is unreachable',
        'no_route_to_host': r'no route to host',
        'pase_mentions': r'\bPASE\b',
        'mdns_mentions': r'\bmDNS\b|\bDnssd\b',
        'attestation_mentions': r'attestation',
        'ble_connection_failure': r'BLE.*(?:fail|timeout)|Bluetooth.*(?:fail|timeout)',
        'error_3007': r'\b3007\b',
        'error_3004': r'\b3004\b',
    }
    report = {'raw_log_uploaded': False, 'decode_replacements': raw.count('\ufffd'),
              'scope': 'Disposable emulator, all processes; counters cannot be attributed to Smart Life alone.',
              'note': 'Counters alone do not establish the cause of pairing failure.',
              'signals': {key: len(re.findall(pattern, raw, re.IGNORECASE))
                          for key, pattern in patterns.items()}}
    # Attribute only lines carrying a currently observed primary App PID.
    # Child processes with other names and earlier restarted PIDs are excluded.
    current_pids = {int(value) for value in pid if value.isdigit()}
    own_lines = []
    for line in raw.splitlines():
        match = re.search(r'\(\s*(\d+)\):', line)
        if match and int(match.group(1)) in current_pids:
            own_lines.append(line)
    own_raw = '\n'.join(own_lines)
    report['current_app_process'] = {
        'scope': 'Current com.tuya.smartlife primary PID(s), parsed from logcat brief; other/restarted processes excluded.',
        'matched_lines': len(own_lines),
        'signals': {key: len(re.findall(pattern, own_raw, re.IGNORECASE))
                    for key, pattern in patterns.items()}}
    Path('artifacts/smartlife-diagnostic-counts.json').write_text(json.dumps(report, indent=2))


def discovery(adb):
    raw = adb('shell', 'dumpsys', 'servicediscovery', check=False)
    private = Path('runtime/android-nsd-during-smartlife.txt')
    private.write_text(raw)
    private.chmod(0o600)
    report = {'raw_dump_uploaded': False, 'captured_during': 'Smart Life Searching for devices',
              'matter_service_type_mentions': len(re.findall(r'_matterc\._udp', raw)),
              'app_package_mentions': len(re.findall(r'com\.tuya\.smartlife', raw)),
              'note': 'NSD counters do not identify raw UDP discovery implemented outside NsdManager.'}
    Path('artifacts/smartlife-discovery-requests.json').write_text(json.dumps(report, indent=2))


def capture_status():
    source = Path('runtime/matter-tcpdump.log')
    raw = source.read_text() if source.exists() else ''
    report = {'capture_started': 'listening on ' in raw,
              'packets_captured': None, 'packets_dropped_by_kernel': None}
    for key, pattern in [('packets_captured', r'(\d+) packets captured'),
                         ('packets_dropped_by_kernel', r'(\d+) packets dropped by kernel')]:
        match = re.search(pattern, raw)
        if match:
            report[key] = int(match.group(1))
    Path('artifacts/matter-capture-status.json').write_text(json.dumps(report, indent=2))


if __name__ == '__main__':
    capture_status()
