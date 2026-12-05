// One real Matter commissioning/functional profile; input and raw logs stay private.
import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {ServerNode, ControllerBehavior, Environment, Seconds, Logger} from '@matter/main';
import {DescriptorClient} from '@matter/main/behaviors/descriptor';
import {OnOffClient} from '@matter/main/behaviors/on-off';
import {LevelControlClient} from '@matter/main/behaviors/level-control';
import {ColorControlClient} from '@matter/main/behaviors/color-control';
import {WindowCoveringClient} from '@matter/main/behaviors/window-covering';
import {ThermostatClient} from '@matter/main/behaviors/thermostat';
import {FanControlClient} from '@matter/main/behaviors/fan-control';
import {DoorLockClient} from '@matter/main/behaviors/door-lock';
import {ValveConfigurationAndControlClient} from '@matter/main/behaviors/valve-configuration-and-control';
import {TemperatureMeasurementClient} from '@matter/main/behaviors/temperature-measurement';
import {RelativeHumidityMeasurementClient} from '@matter/main/behaviors/relative-humidity-measurement';
import {IlluminanceMeasurementClient} from '@matter/main/behaviors/illuminance-measurement';
import {PressureMeasurementClient} from '@matter/main/behaviors/pressure-measurement';
import {CarbonDioxideConcentrationMeasurementClient} from '@matter/main/behaviors/carbon-dioxide-concentration-measurement';
import {Pm25ConcentrationMeasurementClient} from '@matter/main/behaviors/pm25-concentration-measurement';
import {AirQualityClient} from '@matter/main/behaviors/air-quality';
import {BooleanStateClient} from '@matter/main/behaviors/boolean-state';
import {OccupancySensingClient} from '@matter/main/behaviors/occupancy-sensing';
import {SmokeCoAlarmClient} from '@matter/main/behaviors/smoke-co-alarm';

const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const output = process.argv[3];
const profile = input.profile;
const token = fs.readFileSync(input.token_path, 'utf8').trim();
const report = {profile: profile.id, entity_id: profile.entity_id, scope: 'independent_protocol_only',
  smartlife_app_tested: false, physical_device_tested: false, status: 'running', checks: [],
  started_at: new Date().toISOString(), commissioning_completed: false,
  attestation_policy: 'Matter.js development controller; production DCL trust validation not enabled'};
const json = value => JSON.stringify(value, (_, v) => typeof v === 'bigint' ? v.toString() : v, 2);
function save() {fs.writeFileSync(output + '.tmp', json(report)); fs.renameSync(output + '.tmp', output);}
function safeError(error) {return {name: String(error?.name || 'Error'), code: String(error?.code || 'UNCLASSIFIED')};}
function noteError(error) {fs.appendFileSync(path.join(input.private_dir, 'errors.log'), String(error?.stack || error) + '\n');}
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function ha(api, body) {
  const response = await fetch(input.ha_url + '/api/' + api, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {Authorization: 'Bearer ' + token, 'Content-Type': 'application/json'},
    ...(body === undefined ? {} : {body: JSON.stringify(body)}), signal: AbortSignal.timeout(15000)});
  if (!response.ok) {const error = new Error('HA HTTP failure'); error.code = 'HA_HTTP_' + response.status; throw error;}
  return response.json();
}
const state = () => ha('states/' + profile.entity_id);
const service = (name, extra = {}) => ha('services/' + profile.entity_id.split('.')[0] + '/' + name,
  {entity_id: profile.entity_id, ...extra});
const fixture = value => ha('services/matter_lab/set_fixture', {entity_id: profile.entity_id, value});
const attributes = ['brightness','color_mode','color_temp_kelvin','hs_color','rgb_color','rgbw_color',
  'rgbww_color','current_position','current_tilt_position','temperature','current_temperature',
  'target_temp_low','target_temp_high','hvac_modes','percentage','preset_mode','oscillating',
  'direction','humidity','current_humidity','mode','supported_features','supported_color_modes'];
function safeState(value) {return {state: value.state, attributes: Object.fromEntries(
  attributes.filter(key => key in value.attributes).map(key => [key, value.attributes[key]]))};}
async function until(fn, timeout = 20000) {
  const started = performance.now();
  while (performance.now() - started < timeout) {
    if (await fn()) return Math.round(performance.now() - started);
    await sleep(150);
  }
  const error = new Error('Expected observation absent before deadline'); error.code = 'OBSERVATION_TIMEOUT'; throw error;
}
async function check(name, fn) {
  const started = performance.now();
  try {report.checks.push({name, status: 'PASS', details: await fn(), elapsed_ms: Math.round(performance.now() - started)});}
  catch (error) {noteError(error); const item = {name, status: 'FAIL', error: safeError(error), elapsed_ms: Math.round(performance.now() - started)};
    try {item.ha_at_failure = safeState(await state());} catch {}
    report.checks.push(item);
  }
  save();
  await sleep(600);
}
const near = (actual, expected, tolerance = 1) => typeof actual === 'number' && Math.abs(actual - expected) <= tolerance;
Environment.default.vars.set('storage.path', path.join(input.private_dir, 'controller-data'));
Environment.default.vars.set('mdns.networkInterface', input.interface);
Logger.level = 'error';
let controller;
let endpoint;
const cached = (type, key) => endpoint.stateOf(type)[key];
const write = (type, values) => endpoint.setStateOf(type, values);
const commands = type => endpoint.commandsOf(type);
const requireClient = type => assert(endpoint.behaviors.has(type), 'Required cluster absent');
save();
try {
  controller = await ServerNode.create(ServerNode.RootEndpointWithoutGroupcast,
    {id: 'entity-' + profile.id, network: {port: input.controller_port}});
  await controller.start();
  controller.behaviors.require(ControllerBehavior);
  await controller.act(agent => agent.load(ControllerBehavior));
  const started = performance.now();
  const peer = await controller.peers.commission({id: profile.id,
    pairingCode: input.manual_code, timeout: Seconds(40)});
  report.commissioning_completed = true;
  report.commissioning_ms = Math.round(performance.now() - started);
  const endpoints = [];
  async function visit(part) {
    const desc = await part.getStateOf(DescriptorClient, ['deviceTypeList', 'serverList']);
    endpoints.push({number: part.number, device_types: desc.deviceTypeList, server_clusters: desc.serverList});
    for (const child of part.parts) await visit(child);
  }
  await visit(peer);
  report.descriptor = endpoints;
  const functional = [];
  function collect(part) {if (Number(part.number) !== 0) functional.push(part); for (const child of part.parts) collect(child);}
  collect(peer);
  assert.equal(functional.length, 1, 'Exactly one functional endpoint required');
  endpoint = functional[0];
  await check('standalone_descriptor', async () => {
    assert(endpoints.every(e => e.device_types.length && e.server_clusters.length));
    assert(!endpoints.some(e => e.device_types.some(t => Number(t.deviceType) === 14)));
    assert(!endpoints.some(e => e.server_clusters.some(c => Number(c) === 0x39)));
    return {functional_endpoints: functional.length, aggregator: false, bridged_basic_information: false};
  });
  await check('expected_device_type', async () => {
    const typeNames = {
      light_onoff: ['on-off-light', 'OnOffLightDevice'], light_dimmable: ['dimmable-light', 'DimmableLightDevice'],
      light_ct: ['extended-color-light', 'ExtendedColorLightDevice'], light_rgb: ['extended-color-light', 'ExtendedColorLightDevice'],
      light_rgbw: ['extended-color-light', 'ExtendedColorLightDevice'], light_rgbww: ['extended-color-light', 'ExtendedColorLightDevice'],
      cover: ['window-covering', 'WindowCoveringDevice'], climate: ['thermostat', 'ThermostatDevice'],
      fan: ['fan', 'FanDevice'], switch: ['on-off-plug-in-unit', 'OnOffPlugInUnitDevice'],
      temperature: ['temperature-sensor', 'TemperatureSensorDevice'], humidity: ['humidity-sensor', 'HumiditySensorDevice'],
      illuminance: ['light-sensor', 'LightSensorDevice'], pressure: ['pressure-sensor', 'PressureSensorDevice'],
      co2: ['air-quality-sensor', 'AirQualitySensorDevice'], pm25: ['air-quality-sensor', 'AirQualitySensorDevice'],
      air_quality: ['air-quality-sensor', 'AirQualitySensorDevice'], contact: ['contact-sensor', 'ContactSensorDevice'],
      leak: ['contact-sensor', 'ContactSensorDevice'], motion: ['occupancy-sensor', 'OccupancySensorDevice'],
      presence: ['occupancy-sensor', 'OccupancySensorDevice'], smoke: ['smoke-co-alarm', 'SmokeCoAlarmDevice'],
      carbon_monoxide: ['smoke-co-alarm', 'SmokeCoAlarmDevice'], lock: ['door-lock', 'DoorLockDevice'],
      valve: ['water-valve', 'WaterValveDevice'], humidifier: ['fan', 'FanDevice'],
    };
    const [moduleName, exportName] = typeNames[profile.id];
    const type = (await import('@matter/main/devices/' + moduleName))[exportName];
    const actual = endpoints.find(e => Number(e.number) === Number(endpoint.number)).device_types;
    assert(actual.some(value => Number(value.deviceType) === Number(type.deviceType)));
    return {expected_name: exportName, expected_id: Number(type.deviceType), observed: actual};
  });
  report.initial_ha = safeState(await state());
  const kind = profile.kind;
  if (kind.startsWith('light_') || ['switch', 'fan', 'humidifier'].includes(kind)) {
    requireClient(OnOffClient);
    await service('turn_off'); await until(() => cached(OnOffClient, 'onOff') === false);
    for (const enabled of [true, false]) {
      await check('matter_power_' + (enabled ? 'on' : 'off') + '_to_ha', async () => {
        await commands(OnOffClient)[enabled ? 'on' : 'off']();
        const latency = await until(async () => (await state()).state === (enabled ? 'on' : 'off'));
        return {ha: safeState(await state()), settle_ms: latency};
      });
    }
    for (const enabled of [true, false]) {
      await check('ha_power_' + (enabled ? 'on' : 'off') + '_to_matter', async () => {
        await service(enabled ? 'turn_on' : 'turn_off');
        const latency = await until(() => cached(OnOffClient, 'onOff') === enabled);
        return {matter_on_off: cached(OnOffClient, 'onOff'), subscription_settle_ms: latency};
      });
    }
  }
  if (kind.startsWith('light_') && kind !== 'light_onoff') {
    requireClient(LevelControlClient);
    await check('matter_brightness_to_ha', async () => {
      await commands(LevelControlClient).moveToLevelWithOnOff({level: 128, transitionTime: 0, optionsMask: {}, optionsOverride: {}});
      await until(async () => near((await state()).attributes.brightness, 129, 2));
      return {ha: safeState(await state()), matter_level: cached(LevelControlClient, 'currentLevel')};
    });
    await check('ha_brightness_to_matter', async () => {
      await service('turn_on', {brightness: 64});
      await until(() => near(cached(LevelControlClient, 'currentLevel'), 64, 1));
      return {ha: safeState(await state()), matter_level: cached(LevelControlClient, 'currentLevel')};
    });
  }
  if (kind === 'light_ct') {
    requireClient(ColorControlClient);
    await check('matter_ct_to_ha', async () => {
      await commands(ColorControlClient).moveToColorTemperature({colorTemperatureMireds: 333, transitionTime: 0, optionsMask: {}, optionsOverride: {}});
      await until(async () => near((await state()).attributes.color_temp_kelvin, 3003, 10));
      return {ha: safeState(await state())};
    });
    await check('ha_ct_to_matter', async () => {
      await service('turn_on', {color_temp_kelvin: 5000});
      await until(() => near(cached(ColorControlClient, 'colorTemperatureMireds'), 200, 1));
      return {matter_mireds: cached(ColorControlClient, 'colorTemperatureMireds')};
    });
  }
  if (['light_rgb', 'light_rgbw', 'light_rgbww'].includes(kind)) {
    requireClient(ColorControlClient);
    await service('turn_on');
    await check('matter_hs_color_to_ha', async () => {
      await commands(ColorControlClient).moveToHueAndSaturation({hue: 85, saturation: 254, transitionTime: 0, optionsMask: {}, optionsOverride: {}});
      await until(async () => {const hs = (await state()).attributes.hs_color; return hs && near(hs[0], 120.5, 3) && near(hs[1], 100, 2);});
      return {ha: safeState(await state()), expected_hue_degrees: 120.5};
    });
    await check('ha_native_color_to_matter', async () => {
      const payload = kind === 'light_rgb' ? {rgb_color: [0, 0, 255]} :
        kind === 'light_rgbw' ? {rgbw_color: [0, 0, 255, 0]} : {rgbww_color: [0, 0, 255, 0, 0]};
      await service('turn_on', payload);
      await until(() => near(cached(ColorControlClient, 'currentHue'), 169, 3) && near(cached(ColorControlClient, 'currentSaturation'), 254, 3));
      return {native_service_payload: payload, ha: safeState(await state()),
        matter_hue: cached(ColorControlClient, 'currentHue'), matter_saturation: cached(ColorControlClient, 'currentSaturation')};
    });
  }
  if (kind === 'cover') {
    requireClient(WindowCoveringClient);
    await check('matter_cover_position_to_ha', async () => {
      await commands(WindowCoveringClient).goToLiftPercentage({liftPercent100thsValue: 2000});
      await until(async () => (await state()).attributes.current_position === 80, 35000);
      return {ha: safeState(await state()), matter_closed_percent100ths: 2000};
    });
    await check('ha_cover_position_to_matter', async () => {
      await service('set_cover_position', {position: 40});
      await until(() => cached(WindowCoveringClient, 'currentPositionLiftPercent100ths') === 6000, 35000);
      return {matter_closed_percent100ths: cached(WindowCoveringClient, 'currentPositionLiftPercent100ths')};
    });
    await check('matter_cover_stop_to_ha', async () => {
      await commands(WindowCoveringClient).upOrOpen();
      await until(async () => (await state()).state === 'opening');
      await sleep(1200); await commands(WindowCoveringClient).stopMotion();
      await until(async () => !['opening', 'closing'].includes((await state()).state));
      const position = (await state()).attributes.current_position;
      await sleep(2300); assert.equal((await state()).attributes.current_position, position);
      return {stopped_position: position};
    });
    await check('ha_cover_stop_to_matter', async () => {
      await service('close_cover'); await sleep(1200); await service('stop_cover');
      const position = (await state()).attributes.current_position;
      await until(() => cached(WindowCoveringClient, 'currentPositionLiftPercent100ths') === (100 - position) * 100);
      await sleep(2300); assert.equal((await state()).attributes.current_position, position);
      return {ha_position: position, matter_closed_percent100ths: cached(WindowCoveringClient, 'currentPositionLiftPercent100ths')};
    });
  }
  if (kind === 'climate') {
    requireClient(ThermostatClient);
    await check('matter_thermostat_mode_to_ha', async () => {
      await write(ThermostatClient, {systemMode: 4});
      await until(async () => (await state()).state === 'heat'); return {ha: safeState(await state())};
    });
    await check('matter_temperature_to_ha', async () => {
      await write(ThermostatClient, {occupiedHeatingSetpoint: 2300});
      await until(async () => near((await state()).attributes.temperature, 23, 0.1)); return {ha: safeState(await state())};
    });
    await check('ha_thermostat_mode_to_matter', async () => {
      await service('set_hvac_mode', {hvac_mode: 'cool'});
      await until(() => cached(ThermostatClient, 'systemMode') === 3); return {matter_system_mode: 3};
    });
    await check('ha_temperature_to_matter', async () => {
      await service('set_temperature', {temperature: 24});
      await until(() => cached(ThermostatClient, 'occupiedCoolingSetpoint') === 2400);
      return {matter_cooling_setpoint: cached(ThermostatClient, 'occupiedCoolingSetpoint')};
    });
    await check('ha_thermostat_off_to_matter', async () => {
      await service('set_hvac_mode', {hvac_mode: 'off'});
      await until(() => cached(ThermostatClient, 'systemMode') === 0); return {matter_system_mode: 0};
    });
  }
  if (kind === 'fan' || kind === 'humidifier') {
    requireClient(FanControlClient);
    await service('turn_on');
    await check('matter_' + (kind === 'fan' ? 'speed' : 'humidity') + '_to_ha', async () => {
      const step = kind === 'fan' ? Number((await state()).attributes.percentage_step || 0) : 0;
      // RiDDiX rounds to the native fan's step; HA's percentage schema coerces to int.
      const expected = step > 0 ? Math.trunc(Math.max(step, Math.min(100, Math.round(60 / step) * step))) : 60;
      await write(FanControlClient, {percentSetting: 60});
      const attr = kind === 'fan' ? 'percentage' : 'humidity';
      await until(async () => near((await state()).attributes[attr], expected, 1));
      return {ha: safeState(await state()), requested_percent: 60, native_step: step,
        expected_native_percent: expected, matter_percent: cached(FanControlClient, 'percentSetting')};
    });
    await check('ha_' + (kind === 'fan' ? 'speed' : 'humidity') + '_to_matter', async () => {
      await service(kind === 'fan' ? 'set_percentage' : 'set_humidity', kind === 'fan' ? {percentage: 30} : {humidity: 30});
      await until(() => near(cached(FanControlClient, 'percentSetting'), 30, 1));
      return {matter_percent: cached(FanControlClient, 'percentSetting')};
    });
  }
  if (kind === 'lock') {
    requireClient(DoorLockClient);
    const hasOpen = Boolean((await state()).attributes.supported_features & 1);
    for (const locked of [false, true]) await check('matter_' + (locked ? 'lock' : 'unlock') + '_to_ha', async () => {
      await commands(DoorLockClient)[locked ? 'lockDoor' : 'unlockDoor']({});
      // RiDDiX's Unbolting lock maps unlockDoor to lock.open (unlatch).
      const expected = locked ? 'locked' : hasOpen ? 'open' : 'unlocked';
      await until(async () => (await state()).state === expected);
      return {ha: safeState(await state()), expected_native_state: expected,
        lab_mapping_lock_without_pin: true};
    });
    if (hasOpen) await check('matter_unbolt_to_ha_unlock', async () => {
      await commands(DoorLockClient).unboltDoor({});
      await until(async () => (await state()).state === 'unlocked');
      return {ha: safeState(await state())};
    });
    // Establish the opposite state so HA unlock must produce a new report.
    await commands(DoorLockClient).lockDoor({});
    await until(async () => (await state()).state === 'locked' && cached(DoorLockClient, 'lockState') === 1);
    for (const locked of [false, true]) await check('ha_' + (locked ? 'lock' : 'unlock') + '_to_matter', async () => {
      assert.equal(cached(DoorLockClient, 'lockState'), locked ? 2 : 1);
      await service(locked ? 'lock' : 'unlock');
      await until(() => cached(DoorLockClient, 'lockState') === (locked ? 1 : 2));
      return {matter_lock_state: cached(DoorLockClient, 'lockState')};
    });
    if (hasOpen) await check('ha_open_to_matter_unlatched', async () => {
      await service('open');
      await until(() => cached(DoorLockClient, 'lockState') === 3);
      return {matter_lock_state: cached(DoorLockClient, 'lockState')};
    });
  }
  if (kind === 'valve') {
    requireClient(ValveConfigurationAndControlClient);
    for (const open of [true, false]) await check('matter_valve_' + (open ? 'open' : 'close') + '_to_ha', async () => {
      await commands(ValveConfigurationAndControlClient)[open ? 'open' : 'close'](open ? {} : undefined);
      await until(async () => (await state()).state === (open ? 'open' : 'closed'));
      return {ha: safeState(await state())};
    });
    for (const open of [true, false]) await check('ha_valve_' + (open ? 'open' : 'close') + '_to_matter', async () => {
      await service(open ? 'open_valve' : 'close_valve');
      await until(() => cached(ValveConfigurationAndControlClient, 'currentState') === (open ? 1 : 0));
      return {matter_valve_state: cached(ValveConfigurationAndControlClient, 'currentState')};
    });
  }
  if (kind === 'sensor' || kind === 'binary_sensor') {
    const rules = {
      temperature: [TemperatureMeasurementClient, 'measuredValue', v => Math.round(v * 100)],
      humidity: [RelativeHumidityMeasurementClient, 'measuredValue', v => Math.round(v * 100)],
      illuminance: [IlluminanceMeasurementClient, 'measuredValue', v => Math.round(10000 * Math.log10(v) + 1)],
      pressure: [PressureMeasurementClient, 'measuredValue', v => v],
      co2: [CarbonDioxideConcentrationMeasurementClient, 'measuredValue', v => v],
      pm25: [Pm25ConcentrationMeasurementClient, 'measuredValue', v => v],
      air_quality: [AirQualityClient, 'airQuality', v => v <= 50 ? 1 : v <= 100 ? 2 : v <= 150 ? 3 : v <= 200 ? 4 : v <= 300 ? 5 : 6],
      contact: [BooleanStateClient, 'stateValue', v => !v],
      leak: [BooleanStateClient, 'stateValue', v => v],
      motion: [OccupancySensingClient, 'occupancy', v => v],
      presence: [OccupancySensingClient, 'occupancy', v => v],
      smoke: [SmokeCoAlarmClient, 'smokeState', v => v ? 1 : 0],
      carbon_monoxide: [SmokeCoAlarmClient, 'coState', v => v ? 1 : 0],
    };
    const [client, key, encode] = rules[profile.id]; requireClient(client);
    const observed = () => key === 'occupancy' ? cached(client, key).occupied : cached(client, key);
    for (const value of profile.values) await check('ha_sensor_' + String(value) + '_to_matter', async () => {
      const before = observed(); await fixture(value); const expected = encode(value);
      const latency = await until(() => typeof expected === 'number' ? near(observed(), expected, 0.01) : observed() === expected);
      return {injected_fixture: value, before, expected, observed: observed(), subscription_settle_ms: latency,
        polarity: profile.id === 'contact' ? 'HA open/on -> Matter contact false' : 'source-defined'};
    });
  }
  report.final_ha = safeState(await state());
  report.status = report.checks.length && report.checks.every(check => check.status === 'PASS') ? 'PASS' : 'FAIL';
} catch (error) {
  noteError(error); report.status = 'FAIL'; report.error = safeError(error);
} finally {
  try {if (controller) await controller.close(); report.controller_closed = true;}
  catch (error) {noteError(error); report.controller_closed = false; report.status = 'FAIL';}
  report.finished_at = new Date().toISOString(); save();
  console.log(JSON.stringify({profile: profile.id, status: report.status, commissioning_completed: report.commissioning_completed,
    checks_passed: report.checks.filter(check => check.status === 'PASS').length, checks_total: report.checks.length}));
}
process.exitCode = report.status === 'PASS' ? 0 : 1;
