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
    control_requested = (root / 'android-matter-control.json').exists()
    snapshot_name = 'matter-app-final.json' if control_requested else 'matter-final.json'
    final = read(snapshot_name)
    paired = (guest.get('app_pairing_confirmed') is True
              and not guest.get('app_error_code') and not guest.get('error')
              and final.get('fabric_count', 0) > 0
              and final.get('commissioned') is True)
    post = guest.get('post_fabric', {})
    checks = {c.get('name'): c.get('status') for c in post.get('checks', [])}
    required = ('baseline_ha_and_app_off', 'app_on_precondition', 'app_on_updates_ha',
                'app_on_state_visible', 'app_off_precondition', 'app_off_updates_ha',
                'app_off_state_visible', 'ha_on_precondition', 'ha_on_updates_app',
                'ha_off_precondition', 'ha_off_updates_app')
    complete = (paired and post.get('source') == 'actual_smartlife_ui'
                and post.get('status') == 'bidirectional_control_passed'
                and guest.get('status') == 'bidirectional_control_passed'
                and guest.get('ha_control') == 'PASS' and guest.get('reverse_sync') == 'PASS'
                and all(checks.get(name) == 'PASS' for name in required)
                and all(c.get('status') == 'PASS' for c in post.get('checks', []))
                and final.get('ha_state') == 'off')
    return {'SL-01': 'PASS' if paired else 'FAIL',
            'app_pairing': guest.get('matter_pairing', 'not_run'),
            'app_error': guest.get('app_error_code'),
            'fabric_count': final.get('fabric_count'),
            'snapshot_source': snapshot_name,
            'independent_controller_excluded': control_requested,
            'ha_control': guest.get('ha_control', 'not_run'),
            'reverse_sync': guest.get('reverse_sync', 'not_run'),
            'full_path': 'PASS_SOFTWARE_LAB' if complete else 'NOT_ACCEPTED',
            'note': 'Fabric creation alone does not confirm App completion or HA control.'}

if __name__ == '__main__':
    root = Path(sys.argv[1] if len(sys.argv) > 1 else 'artifacts')
    report = evaluate(root)
    (root / 'acceptance.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    sys.exit(0 if report['full_path'] == 'PASS_SOFTWARE_LAB' else 1)
