"""Give the actual requested pairing symptom a failing CI signal."""
from pathlib import Path
import json
import sys

def evaluate(root):
    def read(path):
        try:
            return json.loads((root / path).read_text())
        except (FileNotFoundError, ValueError):
            return {}
    guest = read('smartlife-guest/report.json')
    final = read('matter-final.json')
    paired = (guest.get('app_pairing_confirmed') is True
              and final.get('fabric_count', 0) > 0
              and final.get('commissioned') is True)
    return {'SL-01': 'PASS' if paired else 'FAIL',
            'app_pairing': guest.get('matter_pairing', 'not_run'),
            'app_error': guest.get('app_error_code'),
            'fabric_count': final.get('fabric_count'),
            'ha_control': guest.get('ha_control', 'not_run'),
            'reverse_sync': guest.get('reverse_sync', 'not_run'),
            'full_path': 'NOT_ACCEPTED',
            'note': 'Fabric creation alone does not confirm App completion or HA control.'}

if __name__ == '__main__':
    root = Path(sys.argv[1] if len(sys.argv) > 1 else 'artifacts')
    report = evaluate(root)
    (root / 'acceptance.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    sys.exit(0 if report['SL-01'] == 'PASS' else 1)
