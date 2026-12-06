import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { sanitizeSubscription, createTraceWriter } from '../scripts/matter_subscribe_trace.mjs';

test('only bounded numeric paths and flags survive; wildcard remains null', () => {
  const row=sanitizeSubscription({minIntervalFloorSeconds:2,maxIntervalCeilingSeconds:10,
    keepSubscriptions:false,isFabricFiltered:true,
    attributeRequests:[{endpointId:1,clusterId:514,attributeId:0,secret:'PRIVATE'},{}],
    access_token:'PRIVATE',passcode:'PRIVATE',eventRequests:[]});
  assert.deepEqual(row.attribute_paths,[{endpointId:1,clusterId:514,attributeId:0},
    {endpointId:null,clusterId:null,attributeId:null}]);
  assert.equal(row.min_interval,2);assert.equal(row.keep_subscriptions,false);
  assert.ok(!JSON.stringify(row).includes('PRIVATE'));
});
test('negative, strings, BigInt identifiers and excessive paths never persist', () => {
  const row=sanitizeSubscription({attributeRequests:Array(257).fill({endpointId:-1,
    clusterId:'PRIVATE',attributeId:4n}),minIntervalFloorSeconds:-1});
  assert.equal(row.attribute_paths.length,256);assert.equal(row.omitted_attribute_paths,1);
  assert.equal(row.min_interval,null);assert.ok(!JSON.stringify(row).includes('PRIVATE'));
});
test('trace is new, private, complete and records exact request count', () => {
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'matter-trace-'));
  try {
    const file=path.join(dir,'trace.jsonl'),w=createTraceWriter(file,'123');
    assert.throws(()=>createTraceWriter(file,'123'));
    w.record({attributeRequests:[{endpointId:1,clusterId:514,attributeId:2}]});w.close();
    const rows=fs.readFileSync(file,'utf8').trim().split('\n').map(JSON.parse);
    assert.equal(rows[0].record,'trace_started');assert.equal(rows.at(-1).record,'trace_closed');
    assert.equal(rows.at(-1).request_records,1);assert.equal(rows.at(-1).limited,false);
    assert.equal(fs.statSync(file).mode&0o777,0o600);
  } finally { fs.rmSync(dir,{recursive:true}); }
});
test('record limit is explicit rather than a successful empty/incomplete trace', () => {
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'matter-trace-limit-'));
  try {
    const file=path.join(dir,'trace.jsonl'),w=createTraceWriter(file,'123',{maxRecords:1});
    w.record({});w.record({});w.close();
    const end=JSON.parse(fs.readFileSync(file,'utf8').trim().split('\n').at(-1));
    assert.equal(end.request_records,1);assert.equal(end.limited,true);
  } finally { fs.rmSync(dir,{recursive:true}); }
});
