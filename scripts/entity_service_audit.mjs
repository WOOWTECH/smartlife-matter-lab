// Passive HA event audit. Node 22 built-ins only; never calls an HA service.
// CLI: --catalogue ABS --profile fan --token-file ABS --port 18123
//      --output ABS.jsonl --ready ABS.json --duration 300
// Both files must be new. ready=true requires successful acknowledgements for
// both subscriptions; it does not prove that HA emitted either event type.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const DOMAINS = new Set(['light', 'cover', 'climate', 'fan', 'switch', 'lock', 'valve', 'humidifier', 'sensor', 'binary_sensor']);
const SERVICES = {
  light: ['turn_on', 'turn_off', 'toggle'], switch: ['turn_on', 'turn_off', 'toggle'],
  fan: ['turn_on', 'turn_off', 'toggle', 'set_percentage', 'set_preset_mode', 'set_direction', 'oscillate', 'increase_speed', 'decrease_speed'],
  lock: ['lock', 'unlock', 'open'],
  cover: ['open_cover', 'close_cover', 'stop_cover', 'set_cover_position', 'open_cover_tilt', 'close_cover_tilt', 'stop_cover_tilt', 'set_cover_tilt_position', 'toggle'],
  valve: ['open_valve', 'close_valve', 'stop_valve', 'set_valve_position', 'toggle'],
  climate: ['turn_on', 'turn_off', 'toggle', 'set_temperature', 'set_hvac_mode', 'set_fan_mode', 'set_swing_mode', 'set_preset_mode', 'set_humidity'],
  humidifier: ['turn_on', 'turn_off', 'toggle', 'set_humidity', 'set_mode'],
  sensor: [], binary_sensor: [],
};
const STATES = new Set(['on', 'off', 'unknown', 'unavailable', 'locked', 'unlocked', 'locking', 'unlocking', 'jammed', 'open', 'closed', 'opening', 'closing', 'heat', 'cool', 'heat_cool', 'auto', 'dry', 'fan_only']);
const ENUMS = {
  preset_mode: ['auto', 'smart', 'whoosh', 'none', 'eco', 'comfort', 'away', 'home', 'sleep', 'boost'],
  mode: ['normal', 'auto'], direction: ['forward', 'reverse'],
  hvac_mode: ['off', 'heat', 'cool', 'heat_cool', 'auto', 'dry', 'fan_only'],
  hvac_action: ['off', 'heating', 'cooling', 'idle', 'drying', 'fan'],
  fan_mode: ['auto', 'on', 'off', 'low', 'medium', 'high', 'middle'],
  swing_mode: ['off', 'on', 'vertical', 'horizontal', 'both'],
  color_mode: ['onoff', 'brightness', 'color_temp', 'hs', 'xy', 'rgb', 'rgbw', 'rgbww', 'white'],
};
const NUMBERS = {
  percentage: [0, 100], percentage_step: [0, 100], humidity: [0, 100], current_humidity: [0, 100],
  brightness: [0, 255], brightness_pct: [0, 100], color_temp_kelvin: [1000, 20000], color_temp: [1, 1000],
  transition: [0, 120], position: [0, 100], tilt_position: [0, 100], current_position: [0, 100], current_tilt_position: [0, 100],
  temperature: [-100, 200], current_temperature: [-100, 200], target_temp_high: [-100, 200], target_temp_low: [-100, 200],
};
const DOMAIN_FIELDS = {
  fan: ['percentage', 'percentage_step', 'preset_mode', 'direction', 'oscillating'],
  humidifier: ['humidity', 'current_humidity', 'mode'],
  light: ['brightness', 'brightness_pct', 'color_temp_kelvin', 'color_temp', 'color_mode', 'hs_color', 'rgb_color', 'rgbw_color', 'rgbww_color', 'xy_color', 'transition'],
  cover: ['position', 'tilt_position', 'current_position', 'current_tilt_position'],
  valve: ['position', 'current_position'],
  climate: ['temperature', 'current_temperature', 'target_temp_high', 'target_temp_low', 'humidity', 'current_humidity', 'hvac_mode', 'hvac_action', 'fan_mode', 'swing_mode', 'preset_mode'],
  lock: [], switch: [], sensor: [], binary_sensor: [],
};
const obj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const validTime = v => typeof v === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?(?:Z|[+-]\d\d:\d\d)$/.test(v) && Number.isFinite(Date.parse(v));
const context = v => Object.fromEntries(['id', 'parent_id'].filter(k => typeof v?.[k] === 'string' && /^(?:[0-9A-HJKMNP-TV-Z]{26}|[a-fA-F0-9]{32})$/.test(v[k])).map(k => [k, v[k]]));

export function selectProfile(catalogue, id) {
  if (!Array.isArray(catalogue?.profiles) || typeof id !== 'string' || !/^[a-z0-9_]{1,64}$/.test(id)) throw new Error('InvalidProfile');
  const matches = catalogue.profiles.filter(p => p.id === id);
  if (matches.length !== 1) throw new Error('InvalidProfile');
  const p = matches[0];
  if (typeof p.entity_id !== 'string' || !/^[a-z_]+\.[a-z0-9_]{1,128}$/.test(p.entity_id)) throw new Error('InvalidEntity');
  const domain = p.entity_id.split('.')[0];
  if (!DOMAINS.has(domain) || catalogue.profiles.filter(x => x.entity_id === p.entity_id).length !== 1) throw new Error('InvalidEntity');
  return { profile: id, entity_id: p.entity_id, domain };
}

function fields(data, domain) {
  const out = {};
  if (!obj(data)) return out;
  for (const key of DOMAIN_FIELDS[domain]) {
    const v = data[key];
    if (NUMBERS[key] && typeof v === 'number' && Number.isFinite(v) && v >= NUMBERS[key][0] && v <= NUMBERS[key][1]) out[key] = v;
    else if (ENUMS[key]?.includes(v)) out[key] = v;
    else if (key === 'oscillating' && typeof v === 'boolean') out[key] = v;
    else if (['hs_color', 'xy_color', 'rgb_color', 'rgbw_color', 'rgbww_color'].includes(key)) {
      const max = key === 'hs_color' ? [360, 100] : key === 'xy_color' ? [1, 1] : Array({rgb_color:3,rgbw_color:4,rgbww_color:5}[key]).fill(255);
      if (Array.isArray(v) && v.length === max.length && v.every((n, i) => typeof n === 'number' && Number.isFinite(n) && n >= 0 && n <= max[i])) out[key] = [...v];
    }
  }
  return out;
}

function safeState(state, selected) {
  if (state === null) return null;
  if (!obj(state) || state.entity_id !== selected.entity_id) return undefined;
  let value = state.state;
  if (!STATES.has(value)) {
    if (selected.domain !== 'sensor' || typeof value !== 'string' || !/^-?\d+(?:\.\d+)?(?:e[+-]?\d+)?$/i.test(value) || !Number.isFinite(Number(value)) || Math.abs(Number(value)) > 1e12) return undefined;
    value = Number(value);
  }
  return { state: value, attributes: fields(state.attributes, selected.domain), context: context(state.context),
    ...(validTime(state.last_changed) ? { last_changed: state.last_changed } : {}),
    ...(validTime(state.last_updated) ? { last_updated: state.last_updated } : {}) };
}

function onlySelected(value, entity) {
  return value === entity || (Array.isArray(value) && value.length === 1 && value[0] === entity);
}

// Untrusted event objects are reduced to a fixed schema before any file write.
export function sanitizeEvent(event, selected) {
  if (!obj(event) || !obj(event.data) || !validTime(event.time_fired)) return null;
  const common = { record: 'event', event_type: event.event_type, time_fired: event.time_fired,
    entity_id: selected.entity_id, context: context(event.context) };
  const d = event.data;
  if (event.event_type === 'call_service') {
    const fixture = selected.domain === 'sensor' || selected.domain === 'binary_sensor';
    if (!(d.domain === selected.domain && SERVICES[selected.domain].includes(d.service)) &&
        !(fixture && d.domain === 'matter_lab' && d.service === 'set_fixture')) return null;
    if (!obj(d.service_data)) return null;
    const targets = [d.service_data.entity_id, d.target?.entity_id].filter(v => v !== undefined);
    if (!targets.length || !targets.every(v => onlySelected(v, selected.entity_id))) return null;
    // Area/device/group expansion cannot be attributed to this exact entity.
    if (['area_id', 'device_id', 'floor_id', 'label_id'].some(k => d.service_data[k] !== undefined || d.target?.[k] !== undefined)) return null;
    const safe = fields(d.service_data, selected.domain);
    if (fixture && d.domain === 'matter_lab') {
      const v = d.service_data.value;
      if (selected.domain === 'binary_sensor' ? typeof v !== 'boolean' : typeof v !== 'number' || !Number.isFinite(v) || Math.abs(v) > 1e12) return null;
      safe.value = v;
    }
    return { ...common, domain: d.domain, service: d.service, service_data: safe };
  }
  if (event.event_type === 'state_changed' && d.entity_id === selected.entity_id) {
    const oldState = safeState(d.old_state, selected), newState = safeState(d.new_state, selected);
    if (oldState === undefined || newState === undefined) return null;
    return { ...common, old_state: oldState, new_state: newState };
  }
  return null;
}

export function parseArgs(argv) {
  const keys = new Set(['catalogue', 'profile', 'token-file', 'port', 'output', 'ready', 'duration']);
  const raw = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i]?.replace(/^--/, '');
    if (!argv[i]?.startsWith('--') || !keys.has(key) || Object.hasOwn(raw, key) || !argv[i + 1] || argv[i + 1].startsWith('--')) throw new Error('InvalidArguments');
    raw[key] = argv[i + 1];
  }
  for (const key of ['catalogue', 'token-file', 'output', 'ready']) if (!raw[key] || !path.isAbsolute(raw[key])) throw new Error('AbsolutePathsRequired');
  if (new Set(['catalogue', 'token-file', 'output', 'ready'].map(k => path.resolve(raw[k]))).size !== 4) throw new Error('DistinctPathsRequired');
  const port = Number(raw.port ?? 18123), duration = Number(raw.duration ?? 300);
  if (!/^\d+$/.test(raw.port ?? '18123') || !Number.isInteger(port) || port < 1024 || port > 65535 || !/^\d+$/.test(raw.duration ?? '300') || !Number.isInteger(duration) || duration < 1 || duration > 900) throw new Error('InvalidBounds');
  const selected = selectProfile(JSON.parse(fs.readFileSync(raw.catalogue, 'utf8')), raw.profile);
  return { selected, tokenFile: raw['token-file'], output: raw.output, ready: raw.ready, port, duration };
}

export function runAudit(options, { WebSocketClass = globalThis.WebSocket, signal } = {}) {
  const { selected, tokenFile, output, ready, port, duration } = options;
  if (typeof WebSocketClass !== 'function') throw new Error('WebSocketUnavailable');
  const tokenStat = fs.lstatSync(tokenFile);
  if (!tokenStat.isFile() || tokenStat.size < 1 || tokenStat.size > 16384) throw new Error('InvalidTokenFile');
  let token = fs.readFileSync(tokenFile, 'utf8').trim();
  if (!token || /\s/.test(token)) throw new Error('InvalidTokenFile');
  const fd = fs.openSync(output, 'wx', 0o600);
  let readyFd;
  try { readyFd = fs.openSync(ready, 'wx', 0o600); fs.closeSync(readyFd); }
  catch (error) { fs.closeSync(fd); throw error; }
  const started = Date.now(), ack = new Set();
  let bytes = 0, events = 0, finished = false, stopping = false, ws, deadline, startup, closeTimer;
  const meta = { schema_version: 1, profile: selected.profile, entity_id: selected.entity_id, pid: process.pid, node_version: process.versions.node,
    transport: 'node_builtin_websocket_loopback', port, connected: false, authenticated: false,
    subscribed: false, subscriptions: [], ready: false, closed: false, failed: false,
    started_at: new Date(started).toISOString(), events: { call_service: 0, state_changed: 0 },
    call_service_is_completion_proof: false, other_entity_events_recorded: false };
  const snapshot = () => {
    const temp = `${ready}.${process.pid}.tmp`;
    fs.writeFileSync(temp, `${JSON.stringify({ ...meta, updated_at: new Date().toISOString() })}\n`, { mode: 0o600, flag: 'wx' });
    fs.renameSync(temp, ready);
  };
  const write = row => {
    const line = `${JSON.stringify({ ...row, received_at: new Date().toISOString() })}\n`;
    if (bytes + Buffer.byteLength(line) > 1024 * 1024 || events >= 4096) throw new Error('OutputLimit');
    fs.writeSync(fd, line); bytes += Buffer.byteLength(line);
  };
  let resolveDone;
  const done = new Promise(resolve => { resolveDone = resolve; });
  const finish = (code, closed) => {
    if (finished) return;
    finished = true; clearTimeout(deadline); clearTimeout(startup); clearTimeout(closeTimer);
    signal?.removeEventListener('abort', requestedStop);
    meta.ready = false; meta.closed = closed; meta.status = meta.failed ? 'failed' : 'closed';
    meta.finished_at = new Date().toISOString(); meta.elapsed_ms = Date.now() - started;
    // The event file can be full; final metadata must still say closed/failed.
    try { write({ record: meta.status, closed, ...(meta.error ? { error: meta.error } : {}) }); }
    catch { meta.failed = true; meta.status = 'failed'; meta.error ??= 'OutputWriteFailed'; code = 1; }
    try { snapshot(); } catch { meta.failed = true; meta.error = 'OutputWriteFailed'; code = 1; }
    fs.closeSync(fd); token = ''; resolveDone({ exitCode: code, ...meta });
  };
  const stop = (reason = 'requested') => {
    if (finished || stopping) return;
    stopping = true; meta.ready = false; meta.stop_reason = reason;
    closeTimer = setTimeout(() => { meta.failed = true; meta.error = 'CloseTimeout'; finish(1, false); }, 2000);
    try { snapshot(); ws?.close(); } catch { /* bounded close above */ }
  };
  const fail = error => {
    if (finished || stopping) return;
    meta.failed = true; meta.error = error; stop('failure');
  };
  function requestedStop() { if (!meta.subscribed) { meta.failed = true; meta.error = 'StoppedBeforeReady'; } stop('requested'); }
  try {
    write({ record: 'starting', entity_id: selected.entity_id }); snapshot();
    ws = new WebSocketClass(`ws://127.0.0.1:${port}/api/websocket`);
    deadline = setTimeout(() => { if (!meta.subscribed) { meta.failed = true; meta.error = 'StoppedBeforeReady'; } stop('duration'); }, duration * 1000);
    startup = setTimeout(() => fail('StartupTimeout'), Math.min(15000, duration * 1000));
    signal?.addEventListener('abort', requestedStop, { once: true });
    ws.addEventListener('open', () => {
      if (finished || stopping) return;
      try { meta.connected = true; meta.status = 'connected'; write({ record: 'connected' }); snapshot(); } catch { fail('OutputWriteFailed'); }
    });
    ws.addEventListener('message', message => {
      if (finished || stopping) return;
      try {
        if (typeof message.data !== 'string' || message.data.length > 524288) return fail('InvalidMessage');
        const data = JSON.parse(message.data);
        if (data.type === 'auth_required' && !meta.authenticated && token) { ws.send(JSON.stringify({ type: 'auth', access_token: token })); token = ''; }
        else if (data.type === 'auth_invalid') fail('AuthenticationRejected');
        else if (data.type === 'auth_ok' && !meta.authenticated) {
          meta.authenticated = true; write({ record: 'authenticated' });
          ws.send(JSON.stringify({ id: 1, type: 'subscribe_events', event_type: 'call_service' }));
          ws.send(JSON.stringify({ id: 2, type: 'subscribe_events', event_type: 'state_changed' }));
        } else if (data.type === 'result' && meta.authenticated && [1, 2].includes(data.id)) {
          if (data.success !== true) return fail('SubscriptionRejected');
          ack.add(data.id);
          if (ack.size === 2 && !meta.subscribed) {
            meta.subscribed = true; meta.ready = true; meta.status = 'subscribed';
            meta.subscriptions = ['call_service', 'state_changed']; clearTimeout(startup);
            write({ record: 'subscribed', subscriptions: meta.subscriptions }); snapshot();
          }
        } else if (data.type === 'event' && meta.authenticated && ack.has(data.id) && data.event?.event_type === ({ 1: 'call_service', 2: 'state_changed' })[data.id]) {
          const safe = sanitizeEvent(data.event, selected);
          if (safe) { write(safe); events++; meta.events[safe.event_type]++; }
        }
      } catch (error) { fail(error?.message === 'OutputLimit' ? 'OutputLimit' : 'MessageProcessingFailed'); }
    });
    ws.addEventListener('error', () => fail('WebSocketError'));
    ws.addEventListener('close', () => {
      if (!stopping) { meta.failed = true; meta.error = 'UnexpectedClose'; }
      finish(meta.failed ? 1 : 0, true);
    });
    if (signal?.aborted) requestedStop();
  } catch { fail('ConnectionSetupFailed'); }
  return { done, stop: requestedStop, metadata: meta };
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  let guard;
  try {
    const options = parseArgs(process.argv.slice(2));
    guard = setTimeout(() => process.exit(1), (options.duration + 5) * 1000);
    const audit = runAudit(options);
    process.once('SIGTERM', audit.stop); process.once('SIGINT', audit.stop);
    const result = await audit.done;
    clearTimeout(guard);
    process.stdout.write(`${JSON.stringify({ completed: true, connected: result.connected, subscribed: result.subscribed, closed: result.closed, failed: result.failed, events: result.events, ...(result.error ? { error: result.error } : {}) })}\n`);
    process.exit(result.exitCode);
  } catch {
    clearTimeout(guard);
    process.stdout.write(`${JSON.stringify({ completed: true, failed: true, error: 'AuditSetupFailed' })}\n`);
    process.exit(1);
  }
}
