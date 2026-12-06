"""Opt-in native DemoLock without OPEN; not a fix to the original openable lock.

Reuses the original HA fixture bootstrap. The original source/catalogue remains
unchanged; only the lock constructor's capability argument differs.
"""
import asyncio
import os
import entity_lab_ha as base

original_make_entity=base.make_entity


def make_entity(hass, profile):
    if profile['id']!='lock':
        return original_make_entity(hass,profile)
    if profile['kind']!='lock' or profile['entity_id']!='lock.lab_lock':
        raise ValueError('BinaryLockFixtureIdentityMismatch')
    entity=base.DemoLock(profile['name'],'locked',openable=False)
    entity.entity_id=profile['entity_id']
    if not entity.unique_id:
        entity._attr_unique_id='matter_entity_lab_'+profile['id']
    return entity


if __name__=='__main__':
    if (os.environ.get('SMARTLIFE_LOCK_VARIANT')!='binary_no_open'
            or os.environ.get('SMARTLIFE_ENTITY_PROFILE')!='lock'):
        raise ValueError('ExplicitBinaryLockFixtureRequired')
    base.make_entity=make_entity
    asyncio.run(base.main())
