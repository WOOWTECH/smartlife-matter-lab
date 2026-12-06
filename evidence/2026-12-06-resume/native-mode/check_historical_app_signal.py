"""Replay only two already visually reviewed public App frames; never controls App."""
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from PIL import Image

BASE = Path('/data/pi-agent/home/work/smartlife-github-lab-20261205')
QA = BASE / 'qa/entity-app-target7-retry-47539317439/entity-types'
OUT = Path(__file__).resolve().parent / 'historical-app-feedback.json'
rows = []
for profile, capture, expected in [('fan', '21', 75), ('humidifier', '22', 60)]:
    case = QA / profile
    functional = json.loads((case / 'entity-functional.json').read_text())
    frame = next(f for c in functional['checks'] for f in c.get('captures', []) if f['capture'] == capture)
    assert frame['snapshot']['ha_state'] == 'on'
    value = frame['snapshot']['ha_attributes']['percentage' if profile == 'fan' else 'humidity']
    assert value == expected
    png = case / 'smartlife-guest' / (capture + '.png')
    xml = png.with_suffix('.xml')
    digest = hashlib.sha256(png.read_bytes()).hexdigest()
    assert digest == frame['image_sha256']
    im = Image.open(png).convert('RGB')
    assert im.size == (1080, 2400)
    ratios = {}
    for node in ET.parse(xml).iter('node'):
        label = node.get('text')
        if label not in ('Off', 'Low', 'Middle', 'High', 'Automatic'):
            continue
        bounds = [int(x) for x in re.findall(r'\d+', node.get('bounds', ''))]
        pixels = list(im.crop(bounds).get_flattened_data())
        ratios[label] = round(sum(g > r + 30 and g > b and g > 120 for r, g, b in pixels) / len(pixels), 6)
    assert set(ratios) == {'Off', 'Low', 'Middle', 'High', 'Automatic'}
    red = ratios['Off'] > .8 and all(v < .15 for k, v in ratios.items() if k != 'Off')
    rows.append({'profile': profile, 'capture': capture, 'png_sha256': digest,
                 'xml_sha256': hashlib.sha256(xml.read_bytes()).hexdigest(),
                 'ha_state': 'on', 'ha_numeric_value': value, 'mode_fill_ratios': ratios,
                 'verdict': 'RED_APP_OFF_SELECTION_WHILE_HA_ON' if red else 'INCONCLUSIVE'})
report = {'scope': 'fixed visually reviewed historical frames only; not a general image classifier',
          'rows': rows, 'app_restarted_or_input_sent': False}
OUT.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'historical_app_signal': 'RED' if all(x['verdict'].startswith('RED_') for x in rows) else 'INCONCLUSIVE', 'cases': len(rows)}))
raise SystemExit(1 if all(x['verdict'].startswith('RED_') for x in rows) else 2)
