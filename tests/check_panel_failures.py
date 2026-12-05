"""Regression for actual bridgechild offline/loading text; no real App claim."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import smartlife_control as subject

for labels, expected in [
    (['Offline Device', 'The name or password of the router may have changed.'], 'device_offline'),
    (['Loading failed. Please try again later.(99999)', 'Retry'], 'panel_loading_failed_99999'),
]:
    root = ET.Element('hierarchy')
    for label in labels:
        ET.SubElement(root, 'node', {'package': subject.APP, 'text': label})
    assert not subject.account_form(root, labels)
    assert subject.terminal_panel_failure(labels) == expected
    trace = []
    def capture(*args, **kwargs):
        return root, labels
    capture.last_method = {'focus_package': subject.APP, 'focus_stable': True}
    def adb(*args, **kwargs):
        assert args == ('exec-out', 'screencap', '-p') and kwargs == {'binary': True}
        trace.append('picture')
        return b'regression-placeholder-not-app-evidence'
    def no_input(*args, **kwargs):
        raise AssertionError('A terminal panel sent an input or retry')
    subject.snapshot = lambda: {'fabric_count': 1, 'commissioned': True}
    original = Path.cwd()
    with TemporaryDirectory(prefix='panel-failure-') as temp:
        try:
            os.chdir(temp)
            Path('artifacts/smartlife-guest').mkdir(parents=True)
            report = {'steps': []}
            try:
                subject.run(report, 10, [], capture, no_input, no_input, adb)
            except RuntimeError as error:
                assert str(error) == 'VisibleDevicePanelFailure'
            else:
                raise AssertionError('Terminal panel did not stop')
            assert trace == ['picture']
            assert report['post_fabric']['status'] == expected
            assert report['steps'][0]['action'] == 'stop_visible_panel_failure_without_input'
        finally:
            os.chdir(original)
    credential = ET.SubElement(root, 'node', {'package': subject.APP,
                'class': 'android.widget.EditText', 'password': 'true'})
    assert subject.account_form(root, labels)
    assert not subject.safe_panel_failure_picture(root, labels, [subject.APP], capture.last_method)
    root.remove(credential)
    assert not subject.safe_panel_failure_picture(root, labels, ['other.app'], capture.last_method)
    assert not subject.safe_panel_failure_picture(root, labels, [subject.APP], {'focus_stable': False})
    assert not subject.safe_panel_failure_picture(root, labels + ['Scan QR'], [subject.APP], capture.last_method)

print('PASS panel failure: router prose is not a credential form; offline/loading stop without input; safe-only capture')
