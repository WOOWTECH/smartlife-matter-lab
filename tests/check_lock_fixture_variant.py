"""Use real HA Demo entities to distinguish OPEN and binary capability fixtures."""
from pathlib import Path
import os
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import entity_lab_ha as original
import entity_lab_binary_lock as binary
from lock_variant import validate_variant

profile={'id':'lock','kind':'lock','name':'Lab Lock','entity_id':'lock.lab_lock'}
a=original.make_entity(None,profile);b=binary.make_entity(None,profile)
assert a.supported_features==1 and b.supported_features==0
assert a.state=='locked' and b.state=='locked'
assert a.entity_id==b.entity_id==profile['entity_id']
assert a.unique_id==b.unique_id
with patch.dict(os.environ,{'SMARTLIFE_LOCK_VARIANT':'openable'}):
    assert validate_variant([profile],'bridge')=='openable'
with patch.dict(os.environ,{'SMARTLIFE_LOCK_VARIANT':'binary_no_open'}):
    assert validate_variant([profile],'standalone')=='binary_no_open'
    for profiles,topology in [([profile],'bridge'),([], 'standalone'),
                              ([profile,{'id':'fan'}],'standalone')]:
        try:validate_variant(profiles,topology)
        except ValueError:pass
        else:raise AssertionError('VariantScopeNotRejected')
with patch.dict(os.environ,{'SMARTLIFE_LOCK_VARIANT':'invalid'}):
    try:validate_variant([profile],'standalone')
    except ValueError:pass
    else:raise AssertionError('UnknownVariantNotRejected')
print('PASS real DemoLock capability0/1, same identity/default semantics, single standalone scope and unknown rejection')
