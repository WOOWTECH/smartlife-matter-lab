"""Terminal failure collector contract; synthetic frames are not App evidence."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import smartlife_control as subject

for labels, unsafe in [(['Error 3062'], False), (['Failed to add the device', 'Add again'], False),
                       (['Error 3062'], True)]:
    root=ET.Element('hierarchy')
    for text in labels:
        ET.SubElement(root,'node',{'package':subject.APP,'text':text})
    if unsafe:
        ET.SubElement(root,'node',{'package':subject.APP,'class':'android.widget.EditText'})
    def capture(*args,**kwargs):
        assert kwargs=={'screenshot':False}
        return root,labels
    capture.last_method={'focus_package':subject.APP,'focus_stable':True}
    trace=[]
    def adb(*args,**kwargs):
        assert args==('exec-out','screencap','-p') and kwargs=={'binary':True}
        trace.append('picture')
        return b'collector-test-placeholder'
    def no_input(*args,**kwargs):
        raise AssertionError('Terminal failure sent an App input')
    subject.snapshot=lambda:{'fabric_count':1,'commissioned':True}
    report={'steps':[]}
    original=Path.cwd()
    with TemporaryDirectory(prefix='pairing-failure-') as temp:
        try:
            os.chdir(temp)
            Path('artifacts/smartlife-guest').mkdir(parents=True)
            try:
                subject.run(report,10,[],capture,no_input,no_input,adb)
            except RuntimeError as error:
                assert str(error)=='VisibleAppPairingFailureAfterFabric'
            else:
                raise AssertionError('Terminal failure did not stop')
            assert trace==([] if unsafe else ['picture'])
            assert report['steps'][0]['action']=='stop_visible_pairing_failure_without_input'
            assert ('screen_image' in report['steps'][0]) is not unsafe
            if labels[0]=='Error 3062':
                assert report['app_error_code']=='3062'
            else:
                assert report['matter_pairing']=='failed_app_pairing_reason_unknown'
                assert 'app_error_code' not in report
        finally:
            os.chdir(original)
print('PASS terminal failure: no retry/input, unknown reason preserved, safe-only picture capture')
