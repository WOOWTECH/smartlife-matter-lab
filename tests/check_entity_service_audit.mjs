import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { selectProfile, sanitizeEvent, parseArgs, runAudit } from '../scripts/entity_service_audit.mjs';

const catalogue = { profiles: [{ id: 'fan', entity_id: 'fan.lab_speed' }, { id: 'lock', entity_id: 'lock.lab_lock' }, { id: 'temperature', entity_id: 'sensor.lab_temperature' }] };
const fan = selectProfile(catalogue, 'fan');
const stamp = '2026-12-06T01:00:00.123456+00:00';
const ctx = { id: '01J9Z7K1M3S8TQ0Y6E4H2B5N7C', parent_id: null, user_id: 'ACCOUNT_SECRET' };
const service = (extra = {}) => ({ event_type: 'call_service', time_fired: stamp, context: ctx,
  data: { domain: 'fan', service: 'turn_on', service_data: { entity_id: ['fan.lab_speed'], percentage: 75, secret: 'DATA_SECRET', ...extra } } });
const state = (value, entity = fan.entity_id) => ({ entity_id: entity, state: value, attributes: { percentage: 75, token: 'ATTRIBUTE_SECRET', friendly_name: 'PRIVATE_NAME' }, context: ctx, last_changed: stamp });
const changed = (oldState = state('off'), newState = state('on')) => ({ event_type: 'state_changed', time_fired: stamp, context: ctx, data: { entity_id: fan.entity_id, old_state: oldState, new_state: newState } });

test('exact catalogue selection; unknown, duplicate or unsupported entity rejected', () => {
  assert.equal(fan.domain, 'fan');
  for (const c of [{ profiles: [] }, { profiles: [...catalogue.profiles, catalogue.profiles[0]] }, { profiles: [{ id: 'fan', entity_id: 'camera.private' }] }]) assert.throws(() => selectProfile(c, 'fan'));
});
test('service retains bounded numbers and context, never secret/account/whole body', () => {
  const out = sanitizeEvent(service(), fan);
  assert.deepEqual(out.service_data, { percentage: 75 });
  assert.deepEqual(out.context, { id: ctx.id });
  assert.doesNotMatch(JSON.stringify(out), /SECRET|PRIVATE|user_id/);
});
test('other entity, mixed target, area target, arbitrary service/domain rejected', () => {
  for (const data of [{ entity_id: 'fan.other' }, { entity_id: ['fan.lab_speed', 'fan.other'] }, { entity_id: [] }, { area_id: 'private' }]) assert.equal(sanitizeEvent(service(data), fan), null);
  for (const [k, v] of [['service', 'private_service'], ['domain', 'script']]) { const e = service(); e.data[k] = v; assert.equal(sanitizeEvent(e, fan), null); }
  const conflict = service(); conflict.data.target = { entity_id: 'fan.other' }; assert.equal(sanitizeEvent(conflict, fan), null);
});
test('malformed/nested strings and out-of-range service data omitted', () => {
  const e = service({ percentage: 101, preset_mode: 'TOKEN_SECRET', oscillating: 'true', direction: 'forward', token: 'TOKEN' });
  assert.deepEqual(sanitizeEvent(e, fan).service_data, { direction: 'forward' });
});
test('state transitions retain exact selected identity and only approved attributes', () => {
  const out = sanitizeEvent(changed(), fan);
  assert.equal(out.old_state.state, 'off'); assert.equal(out.new_state.state, 'on');
  assert.deepEqual(out.new_state.attributes, { percentage: 75 });
  assert.doesNotMatch(JSON.stringify(out), /SECRET|PRIVATE|user_id/);
  assert.equal(sanitizeEvent(changed(state('off', 'fan.other')), fan), null);
  assert.equal(sanitizeEvent(changed(state('SECRET')), fan), null);
});
test('null state allowed, malformed time and arbitrary event rejected', () => {
  assert.equal(sanitizeEvent(changed(null), fan).old_state, null);
  for (const e of [null, {}, { ...changed(), time_fired: 'SECRET' }, { ...changed(), event_type: 'custom_secret' }]) assert.equal(sanitizeEvent(e, fan), null);
});
test('lock code never retained', () => {
  const e = service(); e.data = { domain: 'lock', service: 'unlock', service_data: { entity_id: 'lock.lab_lock', code: 'PIN_SECRET' } };
  assert.deepEqual(sanitizeEvent(e, selectProfile(catalogue, 'lock')).service_data, {});
});
test('fixture value is admitted only for selected numeric/binary sensor', () => {
  const e = service(); e.data = { domain: 'matter_lab', service: 'set_fixture', service_data: { entity_id: 'sensor.lab_temperature', value: 23.5 } };
  const sensor = selectProfile(catalogue, 'temperature');
  assert.equal(sanitizeEvent(e, sensor).service_data.value, 23.5);
  assert.equal(sanitizeEvent(e, fan), null);
  e.data.service_data.value = 'SECRET'; assert.equal(sanitizeEvent(e, sensor), null);
});

function fixture(t) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'entity-audit-offline-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  fs.writeFileSync(path.join(dir, 'catalogue.json'), JSON.stringify(catalogue));
  fs.writeFileSync(path.join(dir, 'token'), 'OFFLINE_TEST_TOKEN');
  return { dir, options: { selected: fan, tokenFile: path.join(dir, 'token'), output: path.join(dir, 'events.jsonl'), ready: path.join(dir, 'ready.json'), port: 21123, duration: 20 } };
}
class FakeSocket extends EventTarget {
  static instance;
  sent = [];
  constructor(url) { super(); FakeSocket.instance = this; this.url = url; }
  send(value) { this.sent.push(JSON.parse(value)); }
  close() { queueMicrotask(() => this.dispatchEvent(new Event('close'))); }
  message(data) { this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(data) })); }
  auth() { this.dispatchEvent(new Event('open')); this.message({ type: 'auth_required' }); this.message({ type: 'auth_ok' }); }
  subscribe() { this.message({ type: 'result', id: 1, success: true }); this.message({ type: 'result', id: 2, success: true }); }
}
test('CLI requires new absolute destinations, bounded port/duration and no token argv', t => {
  const { dir } = fixture(t);
  const args = ['--catalogue', path.join(dir, 'catalogue.json'), '--profile', 'fan', '--token-file', path.join(dir, 'token'), '--output', path.join(dir, 'out'), '--ready', path.join(dir, 'ready')];
  assert.equal(parseArgs(args).port, 18123);
  for (const suffix of [['--host', 'example.com'], ['--token', 'SECRET'], ['--duration', '901'], ['--port', '0'], ['--port', '18123', '--port', '18123']]) assert.throws(() => parseArgs([...args, ...suffix]));
});
test('ready requires both acknowledgements and safely closes; no service commands sent', async t => {
  const { options } = fixture(t); const a = runAudit(options, { WebSocketClass: FakeSocket }); const ws = FakeSocket.instance;
  assert.equal(ws.url, 'ws://127.0.0.1:21123/api/websocket'); ws.auth();
  ws.message({ type: 'result', id: 1, success: true }); assert.equal(JSON.parse(fs.readFileSync(options.ready)).ready, false);
  ws.message({ type: 'result', id: 2, success: true }); assert.equal(JSON.parse(fs.readFileSync(options.ready)).ready, true);
  ws.message({ type: 'event', id: 1, event: service() }); ws.message({ type: 'event', id: 2, event: changed() });
  ws.message({ type: 'event', id: 1, event: service({ entity_id: 'fan.other' }) });
  a.stop(); const final = await a.done;
  assert.equal(final.exitCode, 0); assert.equal(final.closed, true); assert.equal(final.ready, false);
  assert.deepEqual(final.events, { call_service: 1, state_changed: 1 });
  assert.deepEqual(ws.sent.map(x => x.type), ['auth', 'subscribe_events', 'subscribe_events']);
  const text = fs.readFileSync(options.output, 'utf8') + fs.readFileSync(options.ready, 'utf8');
  assert.doesNotMatch(text, /SECRET|OFFLINE_TEST_TOKEN|fan.other/);
});
test('subscription failure does not become ready and does not log server error body', async t => {
  const { options } = fixture(t); const a = runAudit(options, { WebSocketClass: FakeSocket }); const ws = FakeSocket.instance; ws.auth();
  ws.message({ type: 'result', id: 1, success: false, error: { message: 'TOKEN_SECRET' } });
  const final = await a.done; assert.equal(final.exitCode, 1); assert.equal(final.subscribed, false); assert.equal(final.error, 'SubscriptionRejected');
  assert.doesNotMatch(fs.readFileSync(options.output, 'utf8'), /TOKEN_SECRET/);
});
test('auth rejection and unexpected close are failed, not successful empty traces', async t => {
  for (const kind of ['auth', 'close']) {
    const sub = { ...fixture(t).options }; const a = runAudit(sub, { WebSocketClass: FakeSocket });
    if (kind === 'auth') FakeSocket.instance.message({ type: 'auth_invalid', message: 'TOKEN_SECRET' });
    else FakeSocket.instance.close();
    const final = await a.done; assert.equal(final.failed, true); assert.equal(final.exitCode, 1);
  }
});
test('pre-ready cancellation fails, existing output never overwritten', async t => {
  const { options } = fixture(t); const a = runAudit(options, { WebSocketClass: FakeSocket }); a.stop();
  assert.equal((await a.done).error, 'StoppedBeforeReady');
  const before = fs.readFileSync(options.output); assert.throws(() => runAudit(options, { WebSocketClass: FakeSocket })); assert.deepEqual(fs.readFileSync(options.output), before);
});
test('wrong subscription id/type cannot smuggle an accepted entity event', async t => {
  const { options } = fixture(t); const a = runAudit(options, { WebSocketClass: FakeSocket }); const ws = FakeSocket.instance; ws.auth(); ws.subscribe();
  for (const id of [2, 99]) ws.message({ type: 'event', id, event: service() });
  a.stop(); assert.equal((await a.done).events.call_service, 0);
});
test('duration ends automatically with bounded close', async t => {
  const { options } = fixture(t); options.duration = 1;
  const a = runAudit(options, { WebSocketClass: FakeSocket }); FakeSocket.instance.auth(); FakeSocket.instance.subscribe();
  const final = await a.done; assert.equal(final.exitCode, 0); assert.equal(final.stop_reason, 'duration'); assert.ok(final.elapsed_ms < 3000);
});
test('event output limit still persists final failed/closed metadata', async t => {
  const { options } = fixture(t); const a = runAudit(options, { WebSocketClass: FakeSocket }); const ws = FakeSocket.instance; ws.auth(); ws.subscribe();
  for (let i = 0; i < 5000; i++) ws.message({ type: 'event', id: 1, event: service() });
  const final = await a.done; const meta = JSON.parse(fs.readFileSync(options.ready));
  assert.equal(final.exitCode, 1); assert.equal(meta.error, 'OutputLimit'); assert.equal(meta.closed, true); assert.equal(meta.ready, false); assert.equal(meta.failed, true);
  assert.ok(fs.statSync(options.output).size <= 1024 * 1024);
});
test('unresponsive close is a bounded failure, never claims closed', async t => {
  class NoCloseSocket extends FakeSocket { close() {} }
  const { options } = fixture(t); const a = runAudit(options, { WebSocketClass: NoCloseSocket }); FakeSocket.instance.auth(); FakeSocket.instance.subscribe(); a.stop();
  const final = await a.done;
  assert.equal(final.exitCode, 1); assert.equal(final.error, 'CloseTimeout'); assert.equal(final.closed, false); assert.ok(final.elapsed_ms < 4000);
});
