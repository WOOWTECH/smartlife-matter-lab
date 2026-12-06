"""H1: configurable HA->App sampling; default must equal historical (10, 30)."""
from pathlib import Path
import re
import sys
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from reverse_window import parse_offsets, selected_offsets, DEFAULT

assert parse_offsets() == (10, 30) and parse_offsets('') == (10, 30) and DEFAULT == '10,30'
assert selected_offsets({}) == (10, 30)
assert selected_offsets({'SMARTLIFE_REVERSE_OFFSETS': '10,30,60,90'}) == (10, 30, 60, 90)
assert parse_offsets('10,30,60') == (10, 30, 60) and parse_offsets(' 30 , 90 ') == (30, 90)
for bad in ('5', '10,120', '30,10', '10,10', 'ten', '10;30', '-10'):
    try:
        parse_offsets(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)

workflow = yaml.safe_load((ROOT / '.github/workflows/entity-types.yml').read_text())
inputs = workflow[True]['workflow_dispatch']['inputs'] if True in workflow else workflow['on']['workflow_dispatch']['inputs']
spec = inputs['reverse_window']
assert spec['default'] == '10,30' and spec['type'] == 'choice'
for option in spec['options']:
    assert max(parse_offsets(option)) <= 90
job = workflow['jobs']['entity-app']
assert job['env']['SMARTLIFE_REVERSE_OFFSETS'] == '${{ inputs.reverse_window }}'

source = (ROOT / 'scripts/smartlife_type_control.py').read_text()
assert 'for offset in (10, 30)' not in source and 'for offset in offsets:' in source
assert re.search(r'offsets = selected_offsets\(\)', source)
batch = (ROOT / 'scripts/run_entity_app_batch.py').read_text()
assert 'reverse_offsets=selected_offsets()' in batch
print('PASS reverse window: default 10,30 unchanged; 60/90 opt-in; workflow input wired; invalid rejected')
