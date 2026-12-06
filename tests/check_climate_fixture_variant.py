"""Climate fixture variant scope/override checks; standard library only (no HA needed)."""
from pathlib import Path
import ast
import os
import re
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import climate_variant as cv

climate={'id':'climate','kind':'climate','entity_id':'climate.lab_thermostat'}
TURN=cv.FEATURE_BITS['TURN_ON']|cv.FEATURE_BITS['TURN_OFF']

# Scope: default baseline anywhere; variants need exactly [climate], both topologies.
with patch.dict(os.environ,{},clear=False):
    os.environ.pop(cv.ENV,None)
    assert cv.validate_variant([],'standalone')=='baseline'
    assert cv.validate_variant([climate,{'id':'fan'}],'bridge')=='baseline'
with patch.dict(os.environ,{cv.ENV:''}):
    assert cv.validate_variant([{'id':'lock'}],'standalone')=='baseline'
for v in cv.VARIANTS[1:]:
    with patch.dict(os.environ,{cv.ENV:v}):
        for t in ('standalone','bridge'):
            assert cv.validate_variant([climate],t)==v
        for profiles in ([],[{'id':'lock'}],[climate,{'id':'fan'}],[{'id':'fan'},climate]):
            try:cv.validate_variant(profiles,'bridge')
            except ValueError as e:assert str(e)=='ClimateVariantRequiresSingleClimate'
            else:raise AssertionError('ScopeNotRejected')
for bad in ('invalid','Minimal','baseline '):
    with patch.dict(os.environ,{cv.ENV:bad}):
        try:cv.validate_variant([climate],'bridge')
        except ValueError as e:assert str(e)=='UnknownClimateFixtureVariant'
        else:raise AssertionError('UnknownNotRejected')
try:cv.fixture_overrides('nope')
except ValueError:pass
else:raise AssertionError('UnknownOverrideNotRejected')

# Overrides per variant.
assert cv.fixture_overrides('baseline')=={} and cv.expected_readback('baseline')=={}
kw,mask=cv.fixture_kwargs('baseline')
assert kw==cv.BASELINE_KWARGS and mask==0
m=cv.fixture_overrides('minimal')
assert m['hvac_modes']==['off','heat'] and m['current_humidity'] is None
assert m['target_temp_high'] is None and m['target_temp_low'] is None
e=cv.expected_readback('minimal')
assert e['supported_features']==1 and not e['supported_features']&TURN
assert e['hvac_modes']==['off','heat'] and e['current_humidity'] is None
assert cv.expected_readback('no_onoff')['supported_features']==3
assert cv.expected_readback('no_onoff')['hvac_modes']==cv.BASELINE_KWARGS['hvac_modes']
assert cv.fixture_overrides('no_humidity')=={'current_humidity':None}
assert cv.expected_readback('no_humidity')['supported_features']==cv.BASELINE_FEATURES==387
na=cv.expected_readback('no_auto')
assert na['hvac_modes']==['off','heat','cool'] and na['supported_features']==385
rf=cv.expected_readback('rac_fan')
assert rf['fan_mode']=='auto_low' and rf['supported_features']==387|8
ih=cv.expected_readback('initial_heat')
assert ih['state']=='heat' and cv.fixture_overrides('initial_heat')['hvac_action']=='heating'
# Overrides never leak into the baseline constant.
cv.fixture_kwargs('minimal')[0]['hvac_modes'].append('x')
assert cv.BASELINE_KWARGS['hvac_modes']==['off','heat','cool','heat_cool']
# Readback check detects an unapplied fixture.
baseline_state={'state':'off','attributes':{'hvac_modes':['off','heat','cool','heat_cool'],
    'current_humidity':40,'supported_features':387}}
assert set(cv.readback_mismatches('minimal',baseline_state))=={'hvac_modes','current_humidity','supported_features'}
ok={'state':'off','attributes':{'hvac_modes':['off','heat'],'supported_features':1}}
assert cv.readback_mismatches('minimal',ok)=={}

# Baseline equals the current fixture literal in entity_lab_ha.py (parsed, not imported).
src=(ROOT/'scripts/entity_lab_ha.py').read_text()
calls=[n for n in ast.walk(ast.parse(src)) if isinstance(n,ast.Call)
       and getattr(n.func,'id',None)=='DemoClimate' and n.keywords and n.keywords[0].arg]
assert len(calls)==1,'OriginalDemoClimateLiteralMissing'
def lit(node):
    if isinstance(node,ast.Attribute):return node.attr.lower()
    if isinstance(node,ast.List):return [lit(x) for x in node.elts]
    return ast.literal_eval(node)
assert {k.arg:lit(k.value) for k in calls[0].keywords}==cv.BASELINE_KWARGS
assert "if variant != 'baseline':" in src

# Workflow input and env.
wf=(ROOT/'.github/workflows/entity-types.yml').read_text()
block=re.search(r"\n      climate_variant:\n((?:        .*\n)+)",wf)
assert block and 'default: baseline' in block.group(1) and 'type: choice' in block.group(1)
assert 'requires profiles=climate; original results stay separate' in block.group(1)
for v in cv.VARIANTS:assert f'          - {v}\n' in block.group(1)
assert 'SMARTLIFE_CLIMATE_VARIANT: ${{ inputs.climate_variant }}' in wf
# Catalogue climate entry unchanged.
assert '{"id":"climate","entity_id":"climate.lab_thermostat","name":"Lab Thermostat","kind":"climate"}' in (ROOT/'fixtures/entity-types.json').read_text()
print('PASS climate variant scope, per-variant overrides/readback, baseline literal parity and workflow input')
