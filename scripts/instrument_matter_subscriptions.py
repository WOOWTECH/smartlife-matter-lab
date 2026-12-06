"""Hash-guarded copy of a pinned Hub bundle; never edits the original/image."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import re
from datetime import datetime

PINNED_SHA256='ac9599b1e45272181184a46e5a3a2dc72d8896601d34ceedc2253e8faaacfa82'
ANCHOR='''      async handleSubscribeRequest(exchange, request, messenger, message) {
        const {'''
IMPORT="import { traceSubscribeRequest as __woowTraceSubscribe } from './matter_subscribe_trace.mjs';\n"


# 明確允許單獨追蹤的 profile；新增項目須同時更新測試。
TRACE_PROFILE_ALLOWLIST=('fan','lock')


def validate_trace_scope(profiles, topology):
    enabled=os.environ.get('SMARTLIFE_SUBSCRIBE_TRACE','').lower()=='true'
    ids=[p['id'] for p in profiles]
    if enabled and (topology!='standalone' or len(ids)!=1 or ids[0] not in TRACE_PROFILE_ALLOWLIST
                    or os.environ.get('SMARTLIFE_HA_SERVICE_AUDIT','').lower()!='true'):
        raise ValueError('SubscribeTraceRequiresSingleStandaloneFanWithHaAudit')  # 名稱沿用；允許清單見 TRACE_PROFILE_ALLOWLIST
    return enabled


def instrument(original):
    if hashlib.sha256(original).hexdigest()!=PINNED_SHA256:
        raise ValueError('PinnedHubBundleDigestMismatch')
    source=original.decode('utf-8')
    if source.count(ANCHOR)!=1 or not source.startswith('#!/usr/bin/env node\n'):
        raise ValueError('SubscribeTraceAnchorMismatch')
    # The request is only observed; the existing function's arguments and body
    # are untouched. The hook catches its own I/O errors.
    patched=source.replace(ANCHOR,
        ANCHOR.replace('        const {','        __woowTraceSubscribe(request);\n        const {'),1)
    return (patched.split('\n',1)[0]+'\n'+IMPORT+patched.split('\n',1)[1]).encode()


def prepare(original, root, owner):
    if not owner.isdigit():raise ValueError('NumericTraceOwnerRequired')
    patched=instrument(original)
    output=root/'hub-traced-cli.js'
    if output.exists():raise ValueError('TraceBundleAlreadyExists')
    output.write_bytes(patched)
    payload=Path(__file__).with_name('matter_subscribe_trace.mjs')
    shutil.copyfile(payload,root/payload.name)
    report={'enabled':True,'scope':'isolated_github_lab_numeric_subscription_paths',
        'owner_run':owner,'original_bundle_sha256':PINNED_SHA256,
        'instrumented_bundle_sha256':hashlib.sha256(patched).hexdigest(),
        'hook_sha256':hashlib.sha256(payload.read_bytes()).hexdigest(),
        'original_bundle_modified':False,'anchor_count':1}
    return report


def export_trace(root, output, owner):
    source=root/'matter-subscribe-paths.jsonl'
    report={'enabled':True,'owner_run':owner,'status':'UNVERIFIED','subscribe_requests':0}
    if source.exists() and source.stat().st_size<=512*1024:
        try:
            rows=[json.loads(l) for l in source.read_text().splitlines()]
            assert rows and rows[0]['record']=='trace_started' and rows[-1]['record']=='trace_closed'
            assert all(r['owner_run']==owner for r in rows)
            for row in rows:
                assert isinstance(row['at'],str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z',row['at'])
                datetime.fromisoformat(row['at'])
            assert set(rows[0])=={'record','owner_run','at','schema_version','scope'}
            assert type(rows[0]['schema_version']) is int and rows[0]['schema_version']==1
            assert rows[0]['scope']=='numeric_attribute_paths_only'
            assert set(rows[-1])=={'record','owner_run','at','request_records','limited','write_errors'}
            assert type(rows[-1]['request_records']) is int and 0<=rows[-1]['request_records']<=128
            assert type(rows[-1]['write_errors']) is int
            assert rows[-1]['limited'] is False and rows[-1]['write_errors']==0
            expected={'record','owner_run','at','min_interval','max_interval','keep_subscriptions',
                'fabric_filtered','attribute_paths','omitted_attribute_paths','event_path_count'}
            requests=rows[1:-1]
            for row in requests:
                assert row['record']=='subscribe_request_paths' and set(row)==expected
                assert type(row['omitted_attribute_paths']) is int and row['omitted_attribute_paths']==0
                assert isinstance(row['attribute_paths'],list) and len(row['attribute_paths'])<=256
                for key in ('min_interval','max_interval'):
                    assert row[key] is None or (type(row[key]) is int and 0<=row[key]<=65535)
                for key in ('keep_subscriptions','fabric_filtered'):
                    assert row[key] is None or type(row[key]) is bool
                assert type(row['event_path_count']) is int and 0<=row['event_path_count']<2**31
                for p in row['attribute_paths']:
                    assert set(p)=={'endpointId','clusterId','attributeId'}
                    assert all(v is None or (type(v) is int and 0<=v<=(65534 if k=='endpointId' else 0xffffffff)) for k,v in p.items())
            assert len(requests)==rows[-1]['request_records']
            shutil.copyfile(source,output/'matter-subscribe-paths.jsonl')
            report.update(status='COMPLETE_SANITIZED_TRACE',subscribe_requests=len(requests),
                          trace_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        except (OSError,ValueError,AssertionError,KeyError,TypeError):
            report['error']='TraceSchemaOrClosureUnverified'
    (output/'matter-subscribe-trace-summary.json').write_text(json.dumps(report,indent=2))
    return report
