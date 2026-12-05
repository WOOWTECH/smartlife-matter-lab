"""Validated catalogue of task-owned software entities; legacy mode is explicit."""
import json
import os
from pathlib import Path


def catalogue():
    path = Path(os.environ.get('SMARTLIFE_ENTITY_CATALOGUE',
                               str(Path(__file__).resolve().parents[1] / 'fixtures/entity-types.json')))
    items = json.loads(path.read_text())['profiles']
    assert len({item['id'] for item in items}) == len(items)
    assert len({item['entity_id'] for item in items}) == len(items)
    return items


def selected():
    identity = os.environ.get('SMARTLIFE_ENTITY_PROFILE', '')
    if not identity:
        return None
    return next((item for item in catalogue() if item['id'] == identity), None) or _invalid()


def _invalid():
    raise ValueError('UnknownSoftwareEntityProfile')


def primary_entity():
    item = selected()
    return item['entity_id'] if item else 'light.matter_lab'


def topology():
    value = os.environ.get('SMARTLIFE_ENTITY_TOPOLOGY', 'standalone')
    if value not in ('standalone', 'bridge'):
        raise ValueError('UnknownEntityTopology')
    return value
