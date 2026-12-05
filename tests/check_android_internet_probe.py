"""Offline host guards and mocked Node HTTPS behavior; never invokes adb/network."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import ast
import copy
import json
import os
import shlex
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))
import android_internet_probe as subject

GUEST = subject.GUEST_ROOT
LAUNCH = ['/system/bin/env', '-i', 'PATH=/system/bin', 'LANG=C', 'TMPDIR=' + GUEST + '/tmp',
          GUEST + '/lib/ld-linux-x86-64.so.2', '--inhibit-cache', '--library-path',
          GUEST + '/lib', GUEST + '/node']
CACHE = {'owner_run': '42', 'runtime': {'completed': True, 'ok': True,
    'privateguestroot': GUEST, 'guest_node_version': 'v22.23.5',
    'adb_argv_prefix': ['adb', 'shell', *LAUNCH], 'adb_shell_prefix_length': 2}}
GUEST_RESULT = {'schema_version': 1, 'completed': True, 'identity': 'shellNode_notvendor',
    'matter_controller_started': False, 'guest_deadline_reached': False,
    'elapsed_ms': 25, 'requests': [
        {'target': key, 'url': url, 'status': 'http_response', 'phase': 'https',
         'http_status': 204 if key == 'gstatic_204' else 403, 'elapsed_ms': 20,
         'body': 'MUST_NOT_RETAIN', 'headers': {'secret': 'MUST_NOT_RETAIN'},
         'dns': {'status': 'resolved', 'addresses': [{'address': '192.0.2.1', 'family': 4}],
                 'elapsed_ms': 2}} for key, url in subject.TARGETS.items()]}
count = 0


def case(*, cache=CACHE, env=None, serial='emulator-5554', qemu='1',
         output=None, launch_timeout=False, exit_code=0):
    global count
    calls = []
    with TemporaryDirectory(prefix='internet-probe-offline-') as temp:
        folder = Path(temp); cache_path = folder / 'cache.json'
        if cache is not None: cache_path.write_text(json.dumps(cache))

        def adb(*args, serial=None, timeout=5):
            calls.append((args, serial, timeout)); assert 0 < timeout <= 30
            if args == ('get-serialno',): answer = case_serial
            elif args == ('get-state',): answer = 'device'
            elif args == ('shell', 'getprop', 'ro.kernel.qemu'): answer = qemu
            elif args[0] == 'push':
                assert Path(args[1]).name == 'guest_internet_probe.mjs'
                assert args[2] == GUEST + '/guest_internet_probe.mjs'; answer = ''
            else:
                assert args[0] == 'shell' and len(args) == 2
                argv = shlex.split(args[1])
                assert argv[:6] == ['/system/bin/toybox', 'timeout', '-s', 'KILL', '22', '/system/bin/env']
                assert argv[5:] == [*LAUNCH, GUEST + '/guest_internet_probe.mjs']
                if launch_timeout: raise subprocess.TimeoutExpired('redacted', timeout)
                answer = json.dumps(output if output is not None else GUEST_RESULT)
                return SimpleNamespace(returncode=exit_code, stdout=answer, stderr='MUST_NOT_RETAIN')
            return SimpleNamespace(returncode=0, stdout=answer, stderr='MUST_NOT_RETAIN')

        case_serial = serial
        environment = {'GITHUB_ACTIONS': 'true', 'GITHUB_RUN_ID': '42', **(env or {})}
        with patch.dict(os.environ, environment, clear=True), \
             patch.object(subject.runtime_cache, 'CACHE', cache_path), \
             patch.object(subject.runtime_cache, 'prepare', side_effect=AssertionError('prepare forbidden')), \
             patch.object(subject.runtime_cache, 'get_runtime', side_effect=AssertionError('get_runtime forbidden')), \
             patch.object(subject, 'OUT', folder / 'artifacts'), patch.object(subject, 'adb', adb):
            result = subject.run('wifi_before_app_failure')
        saved = json.loads((folder / 'artifacts/internet-probe-wifi_before_app_failure.json').read_text())
        assert saved == result and result['completed'] and not result['runtime_prepared']
        assert 'MUST_NOT_RETAIN' not in json.dumps(result)
        assert all(item[1] == case_serial for item in calls if item[0] != ('get-serialno',))
        count += 1
        return result, calls


result, calls = case()
assert result['status'] == 'observed' and len(result['requests']) == 2
assert result['requests'][1]['http_status'] == 403 and not result['vendor_app_connectivity_proven']
for kwargs, error in [
    ({'cache': None}, 'OWNED_RUNTIME_CACHE_MISSING'),
    ({'cache': {**CACHE, 'owner_run': '43'}}, 'RUNTIME_OWNER_MISMATCH'),
    ({'env': {'GITHUB_ACTIONS': 'false'}}, 'OWNED_GITHUB_RUN_REQUIRED'),
    ({'env': {'GITHUB_RUN_ID': 'local'}}, 'OWNED_GITHUB_RUN_REQUIRED'),
    ({'serial': 'physical-device'}, 'EXACT_EMULATOR_SERIAL_REQUIRED'),
    ({'qemu': '0'}, 'OWNED_LAB_EMULATOR_REQUIRED'),
]:
    result, calls = case(**kwargs); assert result['error_code'] == error
    assert not any(call[0][0] == 'push' for call in calls)
for mutate, expected in [
    (lambda c: c['runtime'].update(privateguestroot='/foreign'), 'OWNED_RUNTIME_UNAVAILABLE'),
    (lambda c: c['runtime'].update(guest_node_version='v18.0.0'), 'NODE_VERSION_UNSUPPORTED'),
    (lambda c: c['runtime']['adb_argv_prefix'].__setitem__(7, GUEST + '/lib/ld;echo-secret'), 'RUNTIME_PREFIX_INVALID'),
    (lambda c: c['runtime']['adb_argv_prefix'].append('HOME=/foreign'), 'RUNTIME_PREFIX_INVALID'),
]:
    changed = copy.deepcopy(CACHE); mutate(changed)
    result, calls = case(cache=changed); assert result['error_code'] == expected and not calls
bound = copy.deepcopy(CACHE)
bound['runtime'].update(adb_argv_prefix=['adb', '-s', 'emulator-5554', 'shell', *LAUNCH], adb_shell_prefix_length=4)
result, calls = case(cache=bound, env={'ANDROID_SERIAL': 'emulator-5556'})
assert result['error_code'] == 'EMULATOR_SERIAL_MISMATCH' and not calls
result, _ = case(cache=bound)
assert result['status'] == 'observed'
result, _ = case(launch_timeout=True)
assert result['status'] == 'host_timeout' and result['error_code'] == 'ADB_TIMEOUT'
result, _ = case(exit_code=137)
assert result['error_code'] == 'GUEST_LAUNCH_OR_WATCHDOG_FAILED'
bad = copy.deepcopy(GUEST_RESULT); bad['requests'][0]['url'] = 'https://example.com/'
result, _ = case(output=bad); assert result['error_code'] == 'GUEST_REPORT_INVALID'
bad = copy.deepcopy(GUEST_RESULT); bad['requests'][0].update(status='error', error_code='SECRET_UNKNOWN_CODE')
result, _ = case(output=bad); assert result['requests'][0]['error_code'] == 'OTHER_ERROR'
with patch.object(subject, 'adb', side_effect=AssertionError('No adb for invalid stage')):
    try: subject.run('../escape')
    except ValueError: pass
    else: raise AssertionError('Unknown stage accepted')
count += 1
# Check the actual adb wrapper binds the serial and caps its timeout.
with patch.object(subject.subprocess, 'run', return_value=SimpleNamespace()) as called:
    subject.adb('get-state', serial='emulator-5554', timeout=99)
    assert called.call_args.args[0] == ['adb', '-s', 'emulator-5554', 'get-state']
    assert called.call_args.kwargs['timeout'] == 30
count += 1

node_checks = r'''
import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
const m = await import(process.env.INTERNET_PROBE_SOURCE_URL);
assert.equal(m.REQUEST_TIMEOUT_MS, 10000); assert.equal(m.TOTAL_TIMEOUT_MS, 21000);
assert.throws(() => m.probe({id:'gstatic_204',url:'http://example.com/'}));
assert.equal(m.safeCode({code:'SECRET_UNKNOWN_CODE',message:'secret'}),'OTHER_ERROR');
let requests=0, destroyed=0, dnsCalls=0, activeDns=0, maxDns=0;
const lookup=async () => {dnsCalls++; activeDns++; maxDns=Math.max(maxDns,activeDns);
  await new Promise(r=>setTimeout(r,3)); activeDns--; return [{address:'192.0.2.1',family:4}];};
const request=(url, options, callback) => {
  requests++; assert.equal(options.method,'GET'); assert.equal(options.agent,false);
  assert.equal(options.autoSelectFamily,false); assert(!('headers' in options));
  const req=new EventEmitter(); req.destroy=()=>{destroyed++;};
  req.end=()=>queueMicrotask(()=>{const response=new EventEmitter();
    response.statusCode=url.includes('gstatic')?204:302;
    response.headers={location:'https://forbidden.example/',authorization:'secret'};
    response.destroy=()=>{};callback(response);}); return req;
};
const results=await Promise.all(m.TARGETS.map(t=>m.probe(t,{lookup,request})));
assert.equal(maxDns,2); assert.equal(dnsCalls,2); assert.equal(requests,2);
assert.equal(destroyed,2); assert.equal(results[1].http_status,302);
assert(!JSON.stringify(results).includes('forbidden')); assert(!JSON.stringify(results).includes('secret'));
const dnsError=await m.probe(m.TARGETS[0],{lookup:async()=>{throw {code:'EPERM',message:'secret'};},request});
assert.equal(dnsError.error_code,'EPERM'); assert.equal(requests,2);
const dnsTimeout=await m.probe(m.TARGETS[0],{lookup:()=>new Promise(()=>{}),request,timeoutMs:5});
assert.equal(dnsTimeout.status,'timeout'); assert.equal(dnsTimeout.phase,'dns'); assert.equal(requests,2);
let socketDestroyed=false;
const pendingRequest=()=>{const r=new EventEmitter(); r.end=()=>{}; r.destroy=()=>{socketDestroyed=true;};return r;};
const httpsTimeout=await m.probe(m.TARGETS[0],{lookup,request:pendingRequest,timeoutMs:10});
assert.equal(httpsTimeout.status,'timeout'); assert.equal(httpsTimeout.phase,'https'); assert(socketDestroyed);
console.log('PASS: Node mocked parallel DNS/HTTPS, redirects not followed, error redaction, DNS/socket deadlines');
'''
ast.parse((REPO / 'scripts/android_internet_probe.py').read_text())
subprocess.run(['/usr/bin/node', '--check', str(subject.SCRIPT)], check=True)
subprocess.run(['/usr/bin/node', '--input-type=module'], input=node_checks, text=True,
    env={**os.environ, 'INTERNET_PROBE_SOURCE_URL': subject.SCRIPT.as_uri()}, timeout=10, check=True)
print('PASS:', count, 'offline host cases; no Android, HTTPS, Matter controller, dependency install or CI executed')
