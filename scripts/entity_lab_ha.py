"""Isolated HA Core with official Demo entities and sensor-only fixture injection.

SMARTLIFE_LAB_ROOT is private; SMARTLIFE_ENTITY_CATALOGUE must be absolute.
Actuators expose their ordinary HA services, never a set-state test endpoint.
"""
import asyncio
from collections import defaultdict
from datetime import timedelta
import json
import logging
import math
import os
from pathlib import Path
import signal

import voluptuous as vol
from homeassistant import bootstrap, loader
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.climate import ClimateEntityFeature, HVACAction, HVACMode
from homeassistant.components.cover import CoverDeviceClass, CoverEntityFeature
from homeassistant.components.fan import FanEntityFeature
from homeassistant.components.humidifier import HumidifierDeviceClass
from homeassistant.components.light import ColorMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.components.demo.binary_sensor import DemoBinarySensor
from homeassistant.components.demo.climate import DemoClimate
from homeassistant.components.demo.cover import DemoCover
from homeassistant.components.demo.fan import AsyncDemoPercentageFan
from homeassistant.components.demo.humidifier import DemoHumidifier
from homeassistant.components.demo.light import DemoLight
from homeassistant.components.demo.lock import DemoLock
from homeassistant.components.demo.sensor import DemoSensor
from homeassistant.components.demo.switch import DemoSwitch
from homeassistant.components.demo.valve import DemoValve

from climate_variant import current_variant as current_climate_variant, fixture_kwargs as climate_fixture_kwargs
from light_variant import current_variant as current_light_variant, fixture_kwargs as light_fixture_kwargs, COLOR_KINDS as LIGHT_VARIANT_KINDS


def make_entity(hass, profile):
    kind, name = profile['kind'], profile['name']
    uid = 'matter_entity_lab_' + profile['id']
    if kind.startswith('light_'):
        mode = {'light_onoff': ColorMode.ONOFF, 'light_dimmable': ColorMode.BRIGHTNESS,
                'light_ct': ColorMode.COLOR_TEMP, 'light_rgb': ColorMode.HS,
                'light_rgbw': ColorMode.RGBW, 'light_rgbww': ColorMode.RGBWW}[kind]
        extra = {'ct': 4000}
        if mode is ColorMode.HS:
            extra['hs_color'] = (0, 100)
        elif mode is ColorMode.RGBW:
            extra['rgbw_color'] = (255, 0, 0, 0)
        elif mode is ColorMode.RGBWW:
            extra['rgbww_color'] = (255, 0, 0, 0, 0)
        entity = DemoLight(uid, name, False, supported_color_modes={mode}, **extra)
        # DemoLight's constructor defaults to CT even for simple lights.
        entity._attr_color_mode = mode
        light_variant = current_light_variant()
        if light_variant != 'baseline' and kind in LIGHT_VARIANT_KINDS:
            # Opt-in experiment only; baseline keeps the constructor above untouched.
            modes, primary, lkw = light_fixture_kwargs(light_variant, kind)
            entity = DemoLight(uid, name, False,
                               supported_color_modes={ColorMode(m) for m in modes}, **lkw)
            entity._attr_color_mode = ColorMode(primary)
    elif kind == 'cover':
        features = (CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE |
                    CoverEntityFeature.SET_POSITION | CoverEntityFeature.STOP |
                    CoverEntityFeature.OPEN_TILT | CoverEntityFeature.CLOSE_TILT |
                    CoverEntityFeature.SET_TILT_POSITION | CoverEntityFeature.STOP_TILT)
        entity = DemoCover(hass, uid, name, position=0, tilt_position=0,
                           device_class=CoverDeviceClass.CURTAIN, supported_features=features)
    elif kind == 'climate':
        entity = DemoClimate(uid, name, target_temperature=22, unit_of_measurement='°C',
                             preset=None, current_temperature=21.5, fan_mode=None,
                             target_humidity=None, current_humidity=40, swing_mode=None,
                             swing_horizontal_mode=None, hvac_mode=HVACMode.OFF,
                             hvac_action=HVACAction.OFF, target_temp_high=25,
                             target_temp_low=19,
                             hvac_modes=[HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL,
                                         HVACMode.HEAT_COOL])
        variant = current_climate_variant()
        if variant != 'baseline':
            # Opt-in experiment only; baseline keeps the constructor above untouched.
            kw, clear = climate_fixture_kwargs(variant)
            kw['hvac_mode'] = HVACMode(kw['hvac_mode'])
            kw['hvac_action'] = HVACAction(kw['hvac_action'])
            kw['hvac_modes'] = [HVACMode(m) for m in kw['hvac_modes']]
            entity = DemoClimate(uid, name, **kw)
            entity._attr_supported_features = ClimateEntityFeature(
                int(entity._attr_supported_features) & ~clear)
    elif kind == 'fan':
        features = (FanEntityFeature.SET_SPEED | FanEntityFeature.DIRECTION |
                    FanEntityFeature.OSCILLATE | FanEntityFeature.TURN_ON |
                    FanEntityFeature.TURN_OFF | FanEntityFeature.PRESET_MODE)
        entity = AsyncDemoPercentageFan(hass, uid, name, features,
                                         ['auto', 'smart', 'whoosh'])
        entity._percentage = 0
    elif kind == 'switch':
        entity = DemoSwitch(uid, name, False, False)
    elif kind == 'lock':
        entity = DemoLock(name, 'locked', openable=True)
    elif kind == 'valve':
        entity = DemoValve(uid, name, 'closed')
    elif kind == 'humidifier':
        entity = DemoHumidifier(name, mode='normal', target_humidity=40,
                                current_humidity=35, available_modes=['normal', 'auto'],
                                is_on=False, device_class=HumidifierDeviceClass.HUMIDIFIER)
    elif kind == 'sensor':
        entity = DemoSensor(uid, uid, name, profile['initial'],
                            SensorDeviceClass(profile['device_class']),
                            SensorStateClass.MEASUREMENT, profile.get('unit'))
    elif kind == 'binary_sensor':
        entity = DemoBinarySensor(uid, name, profile['initial'],
                                  BinarySensorDeviceClass(profile['device_class']))
    else:
        raise ValueError('UnsupportedCatalogueKind')
    entity.entity_id = profile['entity_id']
    if not entity.unique_id:
        entity._attr_unique_id = uid
    return entity


async def main():
    root = Path(os.environ['SMARTLIFE_LAB_ROOT'])
    catalogue = Path(os.environ['SMARTLIFE_ENTITY_CATALOGUE'])
    if not root.is_absolute() or not catalogue.is_absolute():
        raise ValueError('AbsoluteLabPathsRequired')
    profiles = json.loads(catalogue.read_text())['profiles']
    if not profiles or len({p['entity_id'] for p in profiles}) != len(profiles):
        raise ValueError('InvalidCatalogueEntities')
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    (root / 'ha-config').mkdir(exist_ok=True, mode=0o700)
    logging.basicConfig(level=logging.WARNING)
    hass = HomeAssistant(str(root / 'ha-config'))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    domains = {p['entity_id'].split('.')[0] for p in profiles}
    allowed = {'light', 'cover', 'climate', 'fan', 'switch', 'sensor', 'binary_sensor',
               'lock', 'valve', 'humidifier'}
    if not domains <= allowed:
        raise ValueError('UnsupportedCatalogueDomain')
    config = {'homeassistant': {'name': 'Matter entity software lab', 'latitude': 0,
              'longitude': 0, 'elevation': 0, 'unit_system': 'metric',
              'time_zone': 'UTC', 'country': 'TW'},
              'http': {'server_host': '127.0.0.1',
                       'server_port': int(os.environ.get('SMARTLIFE_HA_PORT', '18123'))},
              'api': {}, 'websocket_api': {}, 'config': {},
              **{domain: {} for domain in domains}}
    from homeassistant.components.http.config import async_get_and_load_store, ActiveConfigType
    store = await async_get_and_load_store(hass)
    await store.async_migrate_yaml(config['http'])
    await store.async_activate_config()
    if store.active_config_type is ActiveConfigType.PENDING:
        await store.async_promote_pending()
    if not await bootstrap.async_from_config_dict(config, hass):
        raise RuntimeError('HaBootstrapFailed')
    entities = {}
    grouped = defaultdict(list)
    for profile in profiles:
        entity = make_entity(hass, profile)
        entities[profile['entity_id']] = entity
        grouped[profile['entity_id'].split('.')[0]].append(entity)
    for domain, items in grouped.items():
        await hass.data[domain].async_add_entities(items)
    sensors = {p['entity_id']: p for p in profiles
               if p['kind'] in ('sensor', 'binary_sensor')}

    async def set_fixture(call: ServiceCall):
        entity_id = call.data['entity_id']
        profile = sensors.get(entity_id)
        if profile is None:
            raise ServiceValidationError('FixtureEntityNotAllowed')
        value = call.data['value']
        entity = entities[entity_id]
        if profile['kind'] == 'binary_sensor':
            if type(value) is not bool:
                raise ServiceValidationError('FixtureBooleanRequired')
            entity._state = value
        else:
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ServiceValidationError('FixtureFiniteNumberRequired')
            entity._attr_native_value = value
        entity.async_write_ha_state()

    hass.services.async_register('matter_lab', 'set_fixture', set_fixture,
        schema=vol.Schema({vol.Required('entity_id'): str, vol.Required('value'): object}))
    user = await hass.auth.async_create_system_user(
        'Disposable entity protocol test', group_ids=['system-admin'], local_only=True)
    refresh = await hass.auth.async_create_refresh_token(
        user, access_token_expiration=timedelta(hours=8))
    token_path = root / 'ha-token'
    token_path.write_text(hass.auth.async_create_access_token(refresh))
    token_path.chmod(0o600)
    await hass.async_start()
    await hass.async_block_till_done()
    missing = [p['entity_id'] for p in profiles if hass.states.get(p['entity_id']) is None]
    if missing:
        raise RuntimeError('CatalogueEntitiesMissing')
    print(json.dumps({'status': 'ready', 'entity_count': len(entities),
                      'sensor_fixture_only': True}), flush=True)
    stopped = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stopped.set)
    await stopped.wait()
    await hass.async_stop()


if __name__ == '__main__':
    asyncio.run(main())
