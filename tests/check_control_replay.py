"""H2 replay: real panel XMLs. Assert what is identifiable and that nothing is guessed."""
from io import BytesIO
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'scripts'))
import smartlife_type_control as subject

def load(name):
    return ET.parse(HERE / 'fixtures/ui' / name).getroot()

def labels(root):
    return {(n.get('text') or n.get('content-desc') or '').strip() for n in root.iter('node')} - {''}

blank = BytesIO(); Image.new('RGB', (1080, 2400), (40, 40, 40)).save(blank, 'PNG'); blank = blank.getvalue()

# (a) cover bridge child 16: XML layout gate matches the reviewed layout, but the
# selector also requires live glyph pixels (PNG not stored as fixture): without a
# real image it must refuse rather than guess.
cover = load('cover-bridge-panel-16.xml')
assert {'TopBar_Btn_Title', 'Wi-Fi Window Covering Motor', 'curtain1', 'Slider', 'allOff', 'AllOn'} <= labels(cover)
for purpose in ('open', 'close', 'stop', 'position'):
    assert subject.reviewed_cover_control(cover, None, purpose) is None
    assert subject.reviewed_cover_control(cover, blank, purpose) is None
# The ScrollView/Slider geometry gate itself passes on the real dump.
sc = [n for n in cover.iter('node') if n.get('class') == 'android.widget.ScrollView']
assert len(sc) == 1 and sc[0].get('bounds') == '[396,647][684,1511]'

# (b) dimmable 16: the panel exposes only the HomeScene switch; no brightness
# node exists in the dump -> must stay unidentified (evidence gap, needs CI dump).
dim = load('dimmable-sa-panel-16.xml')
assert not any(k in n.get('class', '') for n in dim.iter('node') for k in ('SeekBar', 'Slider'))
assert subject.reviewed_native_control(dim, 'light_dimmable', 'brightness') is None
assert subject.reviewed_native_control(dim, 'light_dimmable', 'power') is not None

# (c) humidifier 16: rendered as a Fan Mode panel; no humidity control in the dump.
hum = load('humidifier-sa-panel-16.xml')
assert 'Fan Mode' in labels(hum) and not any('umid' in s.casefold() for s in labels(hum))
assert subject.reviewed_native_control(hum, 'humidifier', 'humidity') is None
assert subject.reviewed_native_control(hum, 'humidifier', 'power')['label'] == 'Low'
print('PASS control replay: cover needs live pixels; dimmable brightness / humidifier humidity absent from evidence XML (no guessed selector)')
