"""Exact feedback for native HA-on/positive-percent but FanMode Off, not conformance."""
import argparse
import json
from pathlib import Path


def signal(sample):
    fan = sample.get('fan_control', {})
    mode = fan.get('fanMode', {})
    percent = fan.get('percentSetting', {})
    if mode.get('status') != 'READ' or percent.get('status') != 'READ' or not isinstance(sample.get('on_off'), bool):
        return 'INCONCLUSIVE'
    if sample.get('ha', {}).get('state') == 'on' and sample['on_off'] is True and isinstance(percent.get('value'), (int, float)) and percent['value'] > 0 and mode.get('value') == 0:
        return 'RED'
    return 'GREEN_FOR_THIS_SIGNAL_ONLY'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--observed', type=Path)
    args = parser.parse_args()
    if args.self_test:
        base = {'ha': {'state': 'on'}, 'on_off': True, 'fan_control': {'fanMode': {'status': 'READ', 'value': 0}, 'percentSetting': {'status': 'READ', 'value': 75}}}
        assert signal(base) == 'RED'
        good = json.loads(json.dumps(base)); good['fan_control']['fanMode']['value'] = 3
        assert signal(good) == 'GREEN_FOR_THIS_SIGNAL_ONLY'
        off = json.loads(json.dumps(base)); off['ha']['state'] = 'off'; off['on_off'] = False; off['fan_control']['percentSetting']['value'] = 0
        assert signal(off) == 'GREEN_FOR_THIS_SIGNAL_ONLY'
        missing = json.loads(json.dumps(base)); missing['fan_control']['fanMode'] = {'status': 'ABSENT'}
        assert signal(missing) == 'INCONCLUSIVE'
        print(json.dumps({'feedback_self_test': 'PASS', 'cases': 4, 'red_capable': True, 'real_runtime_proven': False}))
        return 0
    if not args.observed:
        parser.error('--observed required unless --self-test')
    report = json.loads(args.observed.read_text())
    samples = [{'stage': s['stage'], 'signal': signal(s)} for s in report.get('samples', [])]
    verdict = 'RED' if any(s['signal'] == 'RED' for s in samples) else 'INCONCLUSIVE' if not samples or any(s['signal'] == 'INCONCLUSIVE' for s in samples) else 'GREEN_FOR_THIS_SIGNAL_ONLY'
    print(json.dumps({'profile': report.get('profile'), 'verdict': verdict, 'samples': samples, 'not_app_or_physical_acceptance': True}))
    return 1 if verdict == 'RED' else 2 if verdict == 'INCONCLUSIVE' else 0


if __name__ == '__main__':
    raise SystemExit(main())
