"""Light (M1) fixture variant scope/override checks; standard library only (no HA needed)."""
from pathlib import Path
import ast
import os
import re
import sys
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import light_variant as lv

rgb={'id':'light_rgb','kind':'light_rgb'}
rgbw={'id':'light_rgbw','kind':'light_rgbw'}
ct={'id':'light_ct','kind':'light_ct'}

# Default baseline accepted anywhere (behaviour unchanged).
with patch.dict(os.environ,{}):
    os.environ.pop(lv.ENV,None)
    assert lv.validate_variant([],'standalone')=='baseline'
    assert lv.validate_variant([rgb,ct,{'id':'fan','kind':'fan'}],'bridge')=='baseline'
with patch.dict(os.environ,{lv.ENV:''}):
    assert lv.validate_variant([ct],'standalone')=='baseline'
for v in lv.VARIANTS[1:]:
    with patch.dict(os.environ,{lv.ENV:v}):
        for t in ('standalone','bridge'):
            for p in (rgb,rgbw,{'id':'light_rgbww','kind':'light_rgbww'}):
                assert lv.validate_variant([p],t)==v
        for profiles in ([],[ct],[{'id':'fan','kind':'fan'}],[rgb,rgbw]):
            try:lv.validate_variant(profiles,'standalone')
            except ValueError as e:assert str(e)=='LightVariantRequiresSingleColorLight'
            else:raise AssertionError('ScopeNotRejected')
for bad in ('nope','CT_ONLY','baseline '):
    with patch.dict(os.environ,{lv.ENV:bad}):
        try:lv.validate_variant([rgb],'standalone')
        except ValueError as e:assert str(e)=='UnknownLightFixtureVariant'
        else:raise AssertionError('UnknownNotRejected')

# Modes and inferred hub shape.
assert lv.fixture_modes('baseline','light_rgb')==['hs'] and lv.expected_readback('baseline','light_rgb')=={}
assert lv.fixture_modes('ct_only','light_rgbw')==['color_temp']
assert lv.fixture_modes('hs_ct','light_rgb')==['color_temp','hs']
m,primary,kw=lv.fixture_kwargs('ct_only','light_rgb')
assert primary=='color_temp' and 'hs_color' not in kw and kw['ct']==4000
m,primary,kw=lv.fixture_kwargs('hs_ct','light_rgb')
assert primary=='hs' and kw['hs_color']==(0,100)
assert lv.fixture_kwargs('xy_only','light_rgb')[1]=='xy'
full=1|8|16
assert lv.expected_matter('ct_only','light_rgb')=={'device_type':269,'color_control_feature_map':24}
for v in ('baseline','hs_only','xy_only','hs_ct'):
    for k in lv.COLOR_KINDS:assert lv.expected_matter(v,k)['color_control_feature_map']==full
# Readback detects an unapplied fixture.
assert lv.readback_mismatches('ct_only','light_rgb',{'attributes':{'supported_color_modes':['hs']}})
assert lv.readback_mismatches('ct_only','light_rgb',{'attributes':{'supported_color_modes':['color_temp']}})=={}
assert lv.readback_mismatches('hs_ct','light_rgb',{'attributes':{'supported_color_modes':['hs','color_temp']}})=={}
assert lv.readback_mismatches('baseline','light_rgb',{})=={}

# Hub source facts the module docstring relies on (read-only local copy, if present).
# Optional: point HUB_BUNDLE at a local copy of the hub's dist/backend/cli.js to also check the source facts.
cli=Path(os.environ['HUB_BUNDLE']) if os.environ.get('HUB_BUNDLE') else None
if cli and cli.exists():
    src=cli.read_text(errors='replace')
    i=src.index('var ExtendedColorLightType = (supportsColorControl')
    seg=src[i:i+400]
    assert 'features.add("Xy");\n  features.add("ColorTemperature");\n  if (supportsColorControl) {\n    features.add("HueSaturation");' in seg
    assert 'const rank = supportsColorControl || supportsColorTemperature ? 2' in src
    j=src.index('function LightDevice(homeAssistantEntity)')
    assert 'ColorTemperatureLightType' not in src[j:j+1500]  # only reachable via mapping matterDeviceType override
    assert 'color_temperature_light: (ha) => ColorTemperatureLightType' in src
    print('hub-source facts verified')

# entity_lab_ha.py: original DemoLight call untouched; variant only when non-baseline.
els=(ROOT/'scripts/entity_lab_ha.py').read_text()
assert "entity = DemoLight(uid, name, False, supported_color_modes={mode}, **extra)\n" in els
assert "if light_variant != 'baseline' and kind in LIGHT_VARIANT_KINDS:" in els
ast.parse(els)
ms=(ROOT/'scripts/matter_stack.py').read_text()
assert "if light_variant!='baseline':\n        fixture_args.extend(['-e','SMARTLIFE_LIGHT_VARIANT='+light_variant])" in ms
assert "raise RuntimeError('LightFixtureVariantNotApplied')" in ms
ast.parse(ms)
rb=(ROOT/'scripts/run_entity_app_batch.py').read_text()
assert "if selected_light_variant!='baseline'" in rb
ast.parse(rb)

# Workflow input and env.
wf=(ROOT/'.github/workflows/entity-types.yml').read_text()
block=re.search(r"\n      light_variant:\n((?:        .*\n)+)",wf)
assert block and 'default: baseline' in block.group(1) and 'type: choice' in block.group(1)
for v in lv.VARIANTS:assert f'          - {v}\n' in block.group(1)
assert 'SMARTLIFE_LIGHT_VARIANT: ${{ inputs.light_variant }}' in wf
cat=(ROOT/'fixtures/entity-types.json').read_text()
assert '{"id":"light_rgb","entity_id":"light.lab_rgb","name":"Lab Color Light","kind":"light_rgb"}' in cat
print('PASS light variant scope, modes, inferred ColorControl shape, readback, baseline parity and workflow input')
