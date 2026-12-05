"""Exercise the producer's real mode dispatch without starting network services.

This regression catches a missing manual-mode producer. It is not a Smart Life
pairing test; actual App acceptance remains in the original CI artifacts.
"""
import os
import copy
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import matter_network as subject
from android_dns_relay import ready_for_app


def worker_modes(mode):
    started, browsed = [], []
    def browser(zc, service_type, listener):
        browsed.append(service_type)
        return SimpleNamespace(cancel=lambda: None)
    def thread(target, args=(), daemon=False):
        return SimpleNamespace(start=lambda: started.append(target),
                               join=lambda timeout: None)
    with patch.dict(os.environ, {'SMARTLIFE_PAIRING_METHOD': mode,
                                 'SMARTLIFE_MDNS_REFLECTOR': 'false',
                                 'SMARTLIFE_DNS_PROXY': 'false'}), \
         patch.object(subject, 'Zeroconf', lambda **kw: SimpleNamespace(close=lambda: None)), \
         patch.object(subject, 'ServiceBrowser', browser), \
         patch.object(subject, 'save', lambda: None), \
         patch.object(subject, 'STOP', SimpleNamespace(set=lambda: None, wait=lambda seconds: True)), \
         patch.object(subject.threading, 'Thread', thread), \
         patch.object(subject.signal, 'signal', lambda *args: None):
        subject.main()
    return started, browsed


for mode in ('qr_guest_dns_relay', 'manual_guest_dns_relay'):
    started, browsed = worker_modes(mode)
    assert subject.relay in started, f'{mode}: genuine DNS producer was not started'
    assert subject.OPERATIONAL in browsed, f'{mode}: operational DNS browser absent'
for mode in ('manual', 'qr', ''):
    started, browsed = worker_modes(mode)
    assert subject.relay not in started
    assert subject.OPERATIONAL not in browsed
print('PASS: actual mode dispatch starts genuine DNS producer for QR and manual relay modes only')

ready={'status':'active','launched_pid':42,'guest':{'status':'active','pid':42,
       'source_generated_at':99,'last_round_sent':1,'frames_sent':1,
       'source_kinds':['commissionable'],'source_packet_sha256':['a'*64]}}
assert ready_for_app(ready,100)
assert not ready_for_app({},100)
for key,value in [('pid',41),('last_round_sent',0),('frames_sent',0),
                  ('source_generated_at',90),('source_generated_at',float('nan')),
                  ('source_kinds',['operational']),('source_packet_sha256',[])]:
    failed=copy.deepcopy(ready);failed['guest'][key]=value
    assert not ready_for_app(failed,100),(key,value)
print('PASS: stale, empty, wrong-PID and noncommissionable relay reports cannot start the App')
