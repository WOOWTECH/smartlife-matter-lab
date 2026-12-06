from pathlib import Path
import os,sys,tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from instrument_matter_subscriptions import instrument,PINNED_SHA256,IMPORT,validate_trace_scope,export_trace
import json,copy

bundle=Path('/data/pi-agent/home/work/matter-e2e-20261205/hub-runtime/install/node_modules/home-assistant-matter-hub/dist/backend/cli.js').read_bytes()
patched=instrument(bundle)
assert patched.count(IMPORT.encode())==1 and patched.count(b'__woowTraceSubscribe(request);')==1
assert b'message) {\n        __woowTraceSubscribe(request);\n        const {' in patched
try:instrument(bundle+b'\n')
except ValueError:pass
else:raise AssertionError('UnpinnedBundleAccepted')
with patch.dict(os.environ,{'SMARTLIFE_SUBSCRIBE_TRACE':'true','SMARTLIFE_HA_SERVICE_AUDIT':'true'}):
    assert validate_trace_scope([{'id':'fan'}],'standalone')
    assert validate_trace_scope([{'id':'lock'}],'standalone')
    for profiles,topology in [([{'id':'lock'}],'bridge'),([{'id':'fan'}],'bridge'),([], 'standalone'),
                              ([{'id':'light_rgb'}],'standalone'),([{'id':'fan'},{'id':'lock'}],'standalone')]:
        try:validate_trace_scope(profiles,topology)
        except ValueError:pass
        else:raise AssertionError('TraceScopeNotRejected')
with patch.dict(os.environ,{'SMARTLIFE_SUBSCRIBE_TRACE':'true','SMARTLIFE_HA_SERVICE_AUDIT':'false'}):
    try:validate_trace_scope([{'id':'lock'}],'standalone')
    except ValueError:pass
    else:raise AssertionError('LockTraceWithoutAuditAccepted')
with patch.dict(os.environ,{'SMARTLIFE_SUBSCRIBE_TRACE':'false'}):
    for profiles,topology in [([{'id':'lock'}],'bridge'),([{'id':'light_rgb'},{'id':'fan'}],'standalone')]:
        assert validate_trace_scope(profiles,topology) is False
rows=[{'record':'trace_started','schema_version':1,'scope':'numeric_attribute_paths_only','owner_run':'123','at':'2026-12-06T05:00:00.000Z'},
      {'record':'subscribe_request_paths','owner_run':'123','at':'2026-12-06T05:00:01.000Z',
       'min_interval':2,'max_interval':10,'keep_subscriptions':False,'fabric_filtered':True,
       'attribute_paths':[{'endpointId':1,'clusterId':514,'attributeId':0}],
       'omitted_attribute_paths':0,'event_path_count':0},
      {'record':'trace_closed','owner_run':'123','at':'2026-12-06T05:00:02.000Z',
       'request_records':1,'limited':False,'write_errors':0}]
for where,key,value in [(0,'secret','PRIVATE_TRACE_CANARY'),(2,'secret','PRIVATE_TRACE_CANARY'),
                        (1,'min_interval','PRIVATE_TRACE_CANARY'),(1,'keep_subscriptions','PRIVATE_TRACE_CANARY'),
                        (1,'event_path_count','PRIVATE_TRACE_CANARY'),(1,'at','PRIVATE_TRACE_CANARY')]:
    bad=copy.deepcopy(rows);bad[where][key]=value
    with tempfile.TemporaryDirectory(prefix='trace-export-') as temp:
        root=Path(temp);out=root/'out';out.mkdir()
        (root/'matter-subscribe-paths.jsonl').write_text('\n'.join(json.dumps(r) for r in bad)+'\n')
        result=export_trace(root,out,'123')
        assert result['status']=='UNVERIFIED','UntrustedTraceSchemaAccepted'
        assert not (out/'matter-subscribe-paths.jsonl').exists(),'UntrustedTraceCopied'
with tempfile.TemporaryDirectory(prefix='trace-export-good-') as temp:
    root=Path(temp);out=root/'out';out.mkdir()
    (root/'matter-subscribe-paths.jsonl').write_text('\n'.join(json.dumps(r) for r in rows)+'\n')
    assert export_trace(root,out,'123')['status']=='COMPLETE_SANITIZED_TRACE'
print('PASS pinned bundle, unique hook, digest/scope rejection and strict trace privacy export')
