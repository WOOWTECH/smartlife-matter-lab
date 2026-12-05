"""Real HA Core + official DemoLight, isolated in a disposable container."""
import asyncio
import logging
import os
import signal
from datetime import timedelta
from pathlib import Path
from homeassistant.core import HomeAssistant
from homeassistant import bootstrap, loader
from homeassistant.components.light import DATA_COMPONENT, ColorMode
from homeassistant.components.demo.light import DemoLight


async def main():
    root = Path(os.environ['SMARTLIFE_LAB_ROOT'])
    (root / 'ha-config').mkdir(exist_ok=True)
    logging.basicConfig(level=logging.WARNING)
    hass = HomeAssistant(str(root / 'ha-config'))
    loader.async_setup(hass)
    hass.config.skip_pip = True
    config = {'homeassistant': {'name': 'Smart Life isolated lab', 'latitude': 0,
              'longitude': 0, 'elevation': 0, 'unit_system': 'metric',
              'time_zone': 'UTC', 'country': 'TW'},
              'http': {'server_host': '127.0.0.1', 'server_port': 18123},
              'api': {}, 'websocket_api': {}, 'config': {}, 'light': {}}
    from homeassistant.components.http.config import async_get_and_load_store, ActiveConfigType
    store = await async_get_and_load_store(hass)
    await store.async_migrate_yaml(config['http'])
    await store.async_activate_config()
    if store.active_config_type is ActiveConfigType.PENDING:
        await store.async_promote_pending()
    assert await bootstrap.async_from_config_dict(config, hass)
    lamp = DemoLight(unique_id='smartlife_matter_lab', device_name='WOOW Lab Light',
                     state=False, ct=4000, supported_color_modes={ColorMode.COLOR_TEMP})
    lamp.entity_id = 'light.matter_lab'
    await hass.data[DATA_COMPONENT].async_add_entities([lamp])
    user = await hass.auth.async_create_system_user(
        'Disposable Smart Life test', group_ids=['system-admin'], local_only=True)
    refresh = await hass.auth.async_create_refresh_token(user, access_token_expiration=timedelta(hours=1))
    path = root / 'ha-token'
    path.write_text(hass.auth.async_create_access_token(refresh))
    path.chmod(0o600)
    await hass.async_start()
    await hass.async_block_till_done()
    print('READY: isolated HA Core with light.matter_lab', flush=True)
    stopped = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stopped.set)
    await stopped.wait()
    await hass.async_stop()


asyncio.run(main())
