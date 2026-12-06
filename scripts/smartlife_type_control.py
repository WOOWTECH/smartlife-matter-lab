"""Real visible App controls for catalogue entities; failures never auto-retry."""
from io import BytesIO
from pathlib import Path
import hashlib
import json
import re
import time
from PIL import Image, ImageChops
from entity_profiles import selected
from matter_stack import ROOT, request, snapshot
from smartlife_visual import locate_power, _components, _box
from smartlife_control import terminal_panel_failure, account_form
from reverse_window import selected_offsets
import mapping_experiment

APP = 'com.tuya.smartlife'


def reviewed_cover_control(root, png, purpose):
    """Measured bridgechild cover16 layout; arrows/pause must match live pixels."""
    if purpose not in ('open', 'close', 'stop', 'position'):
        return None
    nodes = [n for n in root.iter('node') if n.get('package') == APP
             and n.get('enabled') == 'true' and n.get('visible-to-user') == 'true']
    labels = {n.get('text') or n.get('content-desc') for n in nodes}
    if not {'TopBar_Btn_Title', 'Wi-Fi Window Covering Motor', 'curtain1',
            'Slider', 'allOff', 'AllOn'}.issubset(labels):
        return None
    def box(node):
        return list(map(int, re.findall(r'\d+', node.get('bounds', ''))))
    scrolls = [n for n in nodes if n.get('class') == 'android.widget.ScrollView']
    sliders = [n for n in nodes if n.get('content-desc') == 'Slider']
    if len(scrolls) != 1 or len(sliders) != 1:
        return None
    area, slider = box(scrolls[0]), box(sliders[0])
    if (len(area) != 4 or len(slider) != 4
            or not (370 <= area[0] < area[2] <= 710 and 600 <= area[1] < area[3] <= 1570
                    and 270 <= area[2]-area[0] <= 310 and 840 <= area[3]-area[1] <= 900)
            or not (190 <= slider[0] < slider[2] <= 850 and 1880 <= slider[1] < slider[3] <= 2070
                    and 570 <= slider[2]-slider[0] <= 640 and 70 <= slider[3]-slider[1] <= 120)):
        return None
    if not isinstance(png, bytes) or len(png) > 16*1024*1024:
        return None
    with Image.open(BytesIO(png)) as source:
        if source.size != (1080, 2400) or source.format != 'PNG':
            return None
        image = source.convert('RGB')
    glyphs = {}
    for node in scrolls[0].iter('node'):
        if node not in nodes or node.get('class') != 'android.widget.ImageView':
            continue
        bounds = box(node)
        if len(bounds) != 4:
            continue
        l, t, r, b = bounds
        w, h = r-l, b-t
        if not (area[0] <= l < r <= area[2] and area[1] <= t < b <= area[3]):
            continue
        icon = image.crop(bounds)
        if 65 <= w <= 95 and 25 <= h <= 50:
            pts = [(x, y) for y in range(h) for x in range(w)
                   if min(icon.getpixel((x, y))) > 160
                   and max(icon.getpixel((x, y)))-min(icon.getpixel((x, y))) < 35]
            inner = [y for x, y in pts if .35*w < x < .65*w]
            outer = [y for x, y in pts if x < .2*w or x > .8*w]
            if not (200 <= len(pts) <= 1600 and len(inner) >= 60 and len(outer) >= 60):
                continue
            delta = sum(inner)/len(inner)-sum(outer)/len(outer)
            key = 'open' if delta < -.3*h else 'close' if delta > .3*h else None
            if key and ((t < area[1]+h*4) if key == 'open' else (b > area[3]-h*4)):
                if key in glyphs:
                    return None
                glyphs[key] = bounds
        elif 270 <= w <= 310 and 270 <= h <= 310:
            # The actual center button contains two separate upright white bars.
            crop = icon.crop((w//2-60, h//2-65, w//2+60, h//2+65))
            mask = Image.new('L', crop.size)
            mask.putdata([255 if min(p) > 160 and max(p)-min(p) < 35 else 0
                          for p in (crop.get_flattened_data() if hasattr(crop, 'get_flattened_data') else crop.getdata())])
            bars = [part for part in _components(mask) if len(part) > 400]
            if len(bars) != 2:
                continue
            boxes = sorted(_box(part) for part in bars)
            if (all(8 <= x2-x1 <= 24 and 60 <= y2-y1 <= 110 for x1,y1,x2,y2 in boxes)
                    and 35 <= boxes[1][0]-boxes[0][2] <= 65
                    and abs(boxes[0][1]-boxes[1][1]) < 8):
                if 'stop' in glyphs:
                    return None
                glyphs['stop'] = bounds
    if set(glyphs) != {'open', 'close', 'stop'}:
        return None
    bounds = slider if purpose == 'position' else glyphs[purpose]
    return {'point': [(bounds[0]+bounds[2])//2, (bounds[1]+bounds[3])//2],
            'bounds': bounds, 'method': 'reviewed_native_cover_' + purpose,
            'image_sha256': hashlib.sha256(png).hexdigest(),
            'glyphs_verified': ['up_chevron', 'two_pause_bars', 'down_chevron']}


def reviewed_native_control(root, kind, purpose, names=()):
    """Reviewed 9a/13 native controls omit clickable even on their ancestors.

    Require the reviewed semantic layout and live measured bounds. The caller
    separately verifies the identified device, foreground, image and HA baseline.
    """
    nodes = [n for n in root.iter('node') if n.get('package') == APP
             and n.get('enabled') == 'true' and n.get('visible-to-user') == 'true']
    def label(node):
        return (node.get('text') or node.get('content-desc') or '').strip()
    choices = []
    if kind in ('light_onoff', 'light_dimmable') and purpose == 'power':
        for node in nodes:
            if (node.get('content-desc') == 'HomeScene_SwitchView_Switch'
                    and node.get('class') == 'android.view.ViewGroup'
                    and any(label(child) == 'Switch' for child in node.iter('node'))):
                choices.append(node)
        method = 'reviewed_native_HomeScene_switch'
        geometry = lambda b: (250 <= b[0] < b[2] <= 830 and 700 <= b[1] < b[3] <= 1800
                              and 300 <= b[2]-b[0] <= 420 and 600 <= b[3]-b[1] <= 800)
    elif ((kind == 'fan' and purpose in ('power', 'speed'))
          or (kind == 'humidifier' and purpose == 'power')):
        visible = {label(n) for n in nodes}
        if not {'Fan Mode', 'Off', 'Low', 'Middle', 'High', 'Automatic',
                'Speed Setting', 'Current Speed'}.issubset(visible):
            return None
        wanted = 'Middle' if purpose == 'speed' else ('Off' if 'Off' in names else 'Low')
        choices = [n for n in nodes if label(n) == wanted]
        method = 'reviewed_native_Fan_Mode_' + wanted
        geometry = lambda b: (0 <= b[0] < b[2] <= 1080 and 600 <= b[1] < b[3] <= 1000
                              and 100 <= b[2]-b[0] <= 400 and 50 <= b[3]-b[1] <= 130)
    elif kind == 'lock' and purpose in ('unlock', 'lock'):
        visible = {label(n) for n in nodes}
        if not {'TEST_PRODUCT', 'TopBar_Btn_Title', 'Lock Status', 'Lock', 'Unlock'}.issubset(visible):
            return None
        wanted = 'Unlock' if purpose == 'unlock' else 'Lock'
        choices = [n for n in nodes if label(n) == wanted and n.get('class') == 'android.widget.TextView']
        method = 'reviewed_native_Lock_Status_' + wanted
        geometry = lambda b: (0 <= b[0] < b[2] <= 1080 and 650 <= b[1] < b[3] <= 900
                              and 300 <= b[2]-b[0] <= 550 and 50 <= b[3]-b[1] <= 130
                              and (b[0] >= 540 if wanted == 'Unlock' else b[2] <= 540))
    elif kind == 'switch' and purpose == 'power':
        visible = {label(n) for n in nodes}
        if (not {'pages/home/index', 'TEST_PRODUCT', 'Power'}.issubset(visible)
                or len(visible & {'Power On', 'Power Off'}) != 1):
            return None
        captions = [n for n in nodes if label(n) == 'Power' and n.get('class') == 'android.widget.TextView']
        if len(captions) != 1:
            return None
        caption = [int(n) for n in re.findall(r'\d+', captions[0].get('bounds', ''))]
        if (len(caption) != 4 or not (400 <= caption[0] < caption[2] <= 700
                and 2240 <= caption[1] < caption[3] <= 2340
                and 40 <= caption[2]-caption[0] <= 120)):
            return None
        choices = [n for n in nodes if label(n) == '\ue63b' and n.get('class') == 'android.widget.TextView']
        method = 'reviewed_visible_switch_Power_glyph'
        geometry = lambda b: (400 <= b[0] < b[2] <= 700 and 2050 <= b[1] < b[3] <= caption[1]
                              and 40 <= b[2]-b[0] <= 120 and 40 <= b[3]-b[1] <= 140
                              and abs((b[0]+b[2])-(caption[0]+caption[2])) <= 40
                              and 0 <= caption[1]-b[3] <= 70)
    else:
        return None
    if len(choices) != 1:
        return None
    node = choices[0]
    bounds = [int(n) for n in re.findall(r'\d+', node.get('bounds', ''))]
    if len(bounds) != 4 or not geometry(bounds):
        return None
    return {'point': [(bounds[0]+bounds[2])//2, (bounds[1]+bounds[3])//2],
            'method': method, 'label': label(node), 'bounds': bounds,
            'accessibility_clickable': node.get('clickable')}


def point_for_light(png, purpose):
    """Measure visible controls; no power/state inference is performed here."""
    if not isinstance(png, bytes) or len(png) > 16 * 1024 * 1024 or not locate_power(png):
        return None
    with Image.open(BytesIO(png)) as source:
        if source.size != (1080, 2400) or source.format != 'PNG':
            return None
        image = source.convert('RGB')
    if purpose == 'brightness':
        tracks = []
        for y in range(1400, 1550):
            start = None
            for x in range(120, 951):
                pixel = image.getpixel((x, y))
                neutral = min(pixel) > 20 and max(pixel) - min(pixel) < 30
                if neutral and start is None:
                    start = x
                if not neutral and start is not None:
                    if 600 <= x - start <= 820:
                        tracks.append((start, x, y))
                    start = None
        if not tracks or max(p[2] for p in tracks) - min(p[2] for p in tracks) > 30:
            return None
        left, right, y = max(tracks, key=lambda p: p[1] - p[0])
        return {'point': [(left + right) // 2, y], 'method': 'measured_neutral_light_track_midpoint',
                'bounds': [left, min(p[2] for p in tracks), right, max(p[2] for p in tracks) + 1]}
    origin = (100, 600)
    region = image.crop((100, 600, 980, 1390))
    red, green, blue = region.split()
    if purpose in ('warm', 'cool'):
        mask = ImageChops.multiply(ImageChops.multiply(red.point(lambda p: 255 if p > 150 else 0),
                                  green.point(lambda p: 255 if p > 100 else 0)),
                                  blue.point(lambda p: 255 if p > 40 else 0))
    else:
        high = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        low = ImageChops.darker(ImageChops.darker(red, green), blue)
        mask = ImageChops.multiply(high.point(lambda p: 255 if p > 130 else 0),
                                  ImageChops.subtract(high, low).point(lambda p: 255 if p > 85 else 0))
    parts = _components(mask)
    if not parts:
        return None
    component = parts[0]
    left, top, right, bottom = _box(component)
    width, height = right - left, bottom - top
    if not (600 <= width <= 820 and 520 <= height <= 820 and len(component) > 30000):
        return None
    cx = origin[0] + (left + right) / 2
    cy = origin[1] + top + width / 2 if purpose in ('warm', 'cool') else origin[1] + (top + bottom) / 2
    if purpose in ('warm', 'cool'):
        x = origin[0] + (left + 45 if purpose == 'warm' else right - 45)
        pixel = image.getpixel((int(x), int(cy)))
        if purpose == 'warm' and not (pixel[0] - pixel[2] > 30 and pixel[1] > 130):
            return None
        if purpose == 'cool' and not (pixel[2] - pixel[0] > 10 and pixel[1] > 130):
            return None
        point = [int(x), int(cy)]
    else:
        candidates = []
        for x, y in component:
            px, py = x + origin[0], y + origin[1]
            distance = ((px - cx) ** 2 + (py - cy) ** 2) ** .5
            if not .55 * width / 2 < distance < .85 * width / 2:
                continue
            color = image.getpixel((px, py))
            wanted = (color[1] > color[0] + 60 and color[1] > color[2] + 30) if purpose == 'green' else (color[2] > color[0] + 50 and color[2] > color[1] + 30)
            if wanted:
                candidates.append((px, py))
        if len(candidates) < 300:
            return None
        target = (sum(p[0] for p in candidates) / len(candidates), sum(p[1] for p in candidates) / len(candidates))
        point = list(min(candidates, key=lambda p: (p[0] - target[0]) ** 2 + (p[1] - target[1]) ** 2))
    return {'point': point, 'method': 'measured_visible_' + purpose + '_color_band',
            'bounds': [left + origin[0], top + origin[1], right + origin[0], bottom + origin[1]]}


def run(report, result, frame, adb):
    profile = selected()
    data = {'profile': profile, 'source': 'actual_smartlife_app', 'checks': [],
            'status': 'running', 'ha_writes_during_app_commands': 0,
            'independent_controller_used': False}
    report['entity_functional'] = data
    result['status'] = 'entity_functional_tests'
    # Mapping experiment (opt-in): only the expected HA states/reverse services and
    # the existing reviewed locator family change; profile identity stays original.
    flow_kind = mapping_experiment.flow_kind(profile)
    locator_kind = mapping_experiment.locator_kind(profile)
    if mapping_experiment.current() != 'none':
        data['mapping_experiment'] = {'name': mapping_experiment.current(), 'effective_flow_kind': flow_kind,
                                      'locator_kind': locator_kind, 'variant_not_original_profile': True}
    output = Path('artifacts/entity-functional.json')

    def save():
        output.write_text(json.dumps(data, indent=2))

    def observe():
        root, labels, step = frame()
        meta = step.get('hierarchy_capture', {})
        # A terminal dialog (e.g. Offline Device) over the panel: stop with an
        # explicit state, keep the frame, never type or tap anything.
        panel_failure = terminal_panel_failure(labels)
        if panel_failure and not account_form(root, labels):
            data['panel_failure'] = {'state': panel_failure, 'capture': step.get('capture'),
                                     'app_inputs': 0}
            save()
            raise RuntimeError('VisibleDevicePanelFailure')
        if (set(step.get('packages', [])) != {APP} or result.get('device_name') not in labels
                or meta.get('focus_package') != APP or not meta.get('focus_stable')
                or any('EditText' in n.get('class', '') for n in root.iter('node'))):
            raise RuntimeError('UnidentifiedProfilePanel')
        if not step.get('screen_image'):
            raise RuntimeError('ProfilePanelImageUnavailable')
        raw = (Path('artifacts/smartlife-guest') / step['screen_image']).read_bytes()
        step['image_sha256'] = hashlib.sha256(raw).hexdigest()
        return root, labels, step, raw

    def named(root, names):
        choices = []
        parents = {child: parent for parent in root.iter() for child in parent}
        for node in root.iter('node'):
            if (node.get('package') != APP or node.get('enabled') != 'true'
                    or node.get('visible-to-user') != 'true'
                    or (node.get('text', '').strip().casefold() not in {n.casefold() for n in names}
                        and node.get('content-desc', '').strip().casefold() not in {n.casefold() for n in names})):
                continue
            click = node
            for _ in range(3):
                if click.get('clickable') == 'true':
                    break
                click = parents.get(click)
                if click is None:
                    break
            if click is None or click.get('clickable') != 'true':
                continue
            bounds = [int(n) for n in re.findall(r'\d+', node.get('bounds', ''))]
            if len(bounds) == 4 and bounds[2] > bounds[0] and bounds[3] > bounds[1]:
                choices.append({'point': [(bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2],
                                'method': 'visible_named_control', 'label': node.get('text') or node.get('content-desc'), 'bounds': bounds})
        return choices[0] if len(choices) == 1 else None

    # Opt-in bridge discovery opened a child whose label is not reviewed: every
    # App input below needs a reviewed locator, so name/slider/visual guesses are refused.
    unreviewed = bool(result.get('bridge_child_discovery'))
    if unreviewed:
        data['app_input_policy'] = 'refused_unreviewed_bridge_child_discovery_panel'

    def control(root, labels, image, purpose, names=()):
        if unreviewed:
            return None
        if locator_kind == 'cover':
            reviewed = reviewed_cover_control(root, image, purpose)
            if reviewed:
                return reviewed
        target = named(root, names) if names else None
        if target:
            return target
        target = reviewed_native_control(root, locator_kind, purpose, names)
        if target:
            return target
        if purpose in ('brightness','speed','position','humidity'):
            sliders = []
            for node in root.iter('node'):
                if (node.get('package') != APP or node.get('enabled') != 'true'
                        or node.get('visible-to-user') != 'true'
                        or not any(s in node.get('class','') for s in ('SeekBar','Slider'))):
                    continue
                try:
                    low, high = float(node.get('range-min')), float(node.get('range-max'))
                except (TypeError,ValueError):
                    continue
                bounds = [int(n) for n in re.findall(r'\d+',node.get('bounds',''))]
                if (0<=low<high<=100 and len(bounds)==4 and bounds[2]-bounds[0]>200
                        and 0<bounds[3]-bounds[1]<180):
                    sliders.append({'point':[(bounds[0]+bounds[2])//2,(bounds[1]+bounds[3])//2],
                                    'method':'unambiguous_native_range_midpoint','bounds':bounds,'range':[low,high]})
            if len(sliders)==1:
                return sliders[0]
        if purpose == 'power' and (locator_kind.startswith('light_') or locator_kind in ('switch','fan','humidifier')):
            measured = locate_power(image)
            if measured:
                l, t, r, b = measured['bounds']
                return {**measured, 'point': [(l+r)//2, (t+b)//2]}
        if locator_kind.startswith('light_') and purpose == 'brightness' and any('%' in s for s in labels):
            return point_for_light(image, purpose)
        if locator_kind == 'light_ct' and purpose in ('warm', 'cool') and 'Temperature' in labels:
            return point_for_light(image, purpose)
        if locator_kind in ('light_rgb', 'light_rgbw', 'light_rgbww') and purpose in ('green', 'blue') and 'Color' in labels:
            return point_for_light(image, purpose)
        return None

    def command(name, purpose, predicate, names=(), *, optional=False):
        root, labels, before, image = observe()
        target = control(root, labels, image, purpose, names)
        check = {'name': name, 'before_capture': before['capture'],
                 'before': before['matter_snapshot'], 'ha_api_write': False}
        data['checks'].append(check)
        if unreviewed:
            # Discovery panel: never tap; record and continue to HA-only reverse observation.
            check['status'] = 'NOT_TESTED_CONTROL_NOT_IDENTIFIED'; save()
            return False
        if predicate(before['matter_snapshot'], before['matter_snapshot']):
            check['status'] = 'NOT_TESTED_PRECONDITION_ALREADY_MATCHES'; save()
            if optional:
                return False
            raise RuntimeError('CommandPreconditionAlreadyMatches')
        if target is None:
            check['status'] = 'NOT_TESTED_CONTROL_NOT_IDENTIFIED'; save()
            if optional:
                return False
            raise RuntimeError('VisibleControlNotIdentified')
        check.update(target=target, tap_at=time.time(), ha_observations=[])
        save()
        adb('shell', 'input', 'tap', *map(str, target['point']))
        check['tap_returned_at'] = time.time()
        stable = 0; deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            state = snapshot(); check['ha_observations'].append(state)
            stable = stable + 1 if predicate(state, before['matter_snapshot']) else 0
            if stable >= 2:
                break
            time.sleep(1)
        check['status'] = 'PASS_HA_TRANSITION' if stable >= 2 else 'FAIL_TIMEOUT_30S'
        time.sleep(2)
        _, _, after, _ = observe()
        check.update(after_capture=after['capture'], after=after['matter_snapshot'], after_image_sha256=after['image_sha256'])
        save()
        if stable < 2:
            raise RuntimeError('AppCommandTransitionTimeout')
        return True

    token = (ROOT / 'ha-token').read_text().strip()
    # Validated before any App/HA action; default '10,30' keeps historical sampling.
    offsets = selected_offsets()
    data['reverse_sample_offsets'] = list(offsets)

    def ha(service, body):
        return request('http://127.0.0.1:18123/api/services/' + service.replace('.', '/'),
                       {'entity_id': profile['entity_id'], **body}, token=token)

    def reverse(service, body):
        check = {'name': 'ha_to_app_' + service, 'direction': 'ha_to_app',
                 'ha_service': service, 'body': body, 'started_at': time.time(),
                 'app_inputs': 0, 'status': 'VISUAL_REVIEW_REQUIRED', 'captures': []}
        check['before']=snapshot()
        data['checks'].append(check); save()
        def matches(state):
            attrs=state.get('ha_attributes',{})
            if service=='matter_lab.set_fixture':
                return state['ha_state']==('on' if body['value'] else 'off') if type(body['value']) is bool else abs(float(state['ha_state'])-body['value'])<.001
            expected_state={'turn_on':'on','turn_off':'off','unlock':'unlocked','lock':'locked','open_valve':'open','close_valve':'closed'}.get(service.split('.')[1])
            if expected_state and state['ha_state']!=expected_state:return False
            if 'hvac_mode' in body and state['ha_state']!=body['hvac_mode']:return False
            for key,attribute in [('position','current_position'),('tilt_position','current_tilt_position'),('temperature','temperature'),('humidity','humidity'),('brightness','brightness'),('percentage','percentage'),('color_temp_kelvin','color_temp_kelvin')]:
                if key in body and abs(attrs.get(attribute,-10000)-body[key])>2:return False
            if 'hs_color' in body:
                actual=attrs.get('hs_color')
                if not actual or any(abs(a-b)>2 for a,b in zip(actual,body['hs_color'])):return False
            return True
        if matches(check['before']):
            check['status']='NOT_TESTED_REVERSE_PRECONDITION_ALREADY_MATCHES';save()
            raise RuntimeError('ReversePreconditionAlreadyMatches')
        ha(service, body)
        deadline=time.monotonic()+30;stable=0;check['ha_observations']=[]
        while time.monotonic()<deadline:
            state=snapshot();check['ha_observations'].append(state)
            stable=stable+1 if matches(state) else 0
            if stable>=2:break
            time.sleep(1)
        check['ha_service_transition']='PASS' if stable>=2 else 'FAIL_TIMEOUT_30S'
        if stable<2:
            check['status']='FAIL_HA_SERVICE_TRANSITION';save();raise RuntimeError('ReverseHaTransitionTimeout')
        # Keep HA-only reverse tests open long enough to observe slow App panels.
        # Both captures are fresh; there are still zero App inputs in this phase.
        settled_at = time.monotonic()
        check['sample_offsets_requested'] = list(offsets)
        for offset in offsets:
            remaining = offset - (time.monotonic() - settled_at)
            if remaining > 0:
                time.sleep(remaining)
            _, labels, step, _ = observe()
            check['captures'].append({'capture': step['capture'], 'labels': labels,
                                      'snapshot': step['matter_snapshot'], 'image_sha256': step['image_sha256'],
                                      'seconds_after_ha_stable': round(time.monotonic()-settled_at, 3)})
            save()

    save()
    try:
        observe()
        kind = flow_kind
        if kind in ('sensor', 'binary_sensor'):
            for value in profile['values']:
                reverse('matter_lab.set_fixture', {'value': value})
            data['status'] = 'SENSOR_UPDATES_RECORDED_REQUIRES_VISUAL_REVIEW'
        elif kind.startswith('light_') or kind in ('switch', 'fan', 'humidifier'):
            on = command('app_power_on', 'power', lambda s,b: s['ha_state']=='on', ('Turn on','On','Power'))
            if on or unreviewed:  # discovery: commands record NOT_TESTED, reverse still observed
                if kind.startswith('light_') and kind != 'light_onoff':
                    command('app_brightness_midpoint', 'brightness', lambda s,b: abs(s['ha_attributes'].get('brightness', -1000)-128)<=5, optional=True)
                if kind == 'light_ct':
                    command('app_warm_color_temperature', 'warm', lambda s,b: s['ha_attributes'].get('color_temp_kelvin', 10000) < b['ha_attributes'].get('color_temp_kelvin', 0)-200)
                    command('app_cool_color_temperature', 'cool', lambda s,b: s['ha_attributes'].get('color_temp_kelvin', 0) > b['ha_attributes'].get('color_temp_kelvin', 10000)+300)
                if kind in ('light_rgb','light_rgbw','light_rgbww'):
                    root, _, step, image = observe(); tab = named(root, ['Color'])
                    if tab is None and locate_power(image):
                        # Run37's real light panel exposes the Color tab label
                        # without a clickable flag. Its visible text and bounds
                        # identify this reviewed navigation control.
                        tabs = [n for n in root.iter('node') if n.get('text') == 'Color'
                                and n.get('package') == APP and n.get('enabled') == 'true'
                                and n.get('visible-to-user') == 'true']
                        if len(tabs) == 1:
                            bounds = [int(n) for n in re.findall(r'\d+',tabs[0].get('bounds',''))]
                            if len(bounds)==4 and 250<=bounds[1]<bounds[3]<=500:
                                tab={'point':[(bounds[0]+bounds[2])//2,(bounds[1]+bounds[3])//2],
                                     'method':'reviewed_visible_light_Color_tab','bounds':bounds}
                    if tab and not unreviewed:
                        data['checks'].append({'name':'open_visible_color_tab','capture':step['capture'],'target':tab,'status':'NAVIGATION_ONLY'})
                        adb('shell','input','tap',*map(str,tab['point'])); time.sleep(2)
                    command('app_select_green', 'green', lambda s,b: 85<=s['ha_attributes'].get('hs_color',[-1000])[0]<=155)
                    command('app_select_blue', 'blue', lambda s,b: 205<=s['ha_attributes'].get('hs_color',[-1000])[0]<=275)
                if kind == 'fan':
                    command('app_fan_speed_medium', 'speed', lambda s,b: s['ha_attributes'].get('percentage') in (66,67), ('Medium','Middle','Mid','50%'))
                if kind == 'humidifier':
                    command('app_humidity_increase', 'humidity', lambda s,b: s['ha_attributes'].get('humidity',0)>b['ha_attributes'].get('humidity',100), ('+','Increase'), optional=True)
                command('app_power_off', 'power', lambda s,b: s['ha_state']=='off', ('Turn off','Off','Power'))
                domain = profile['entity_id'].split('.')[0]
                if kind == 'light_ct':
                    reverse('light.turn_on', {'brightness':64,'color_temp_kelvin':5000})
                elif kind in ('light_rgb','light_rgbw','light_rgbww'):
                    reverse('light.turn_on', {'brightness':100,'hs_color':[30,100]})
                elif kind == 'fan':
                    reverse('fan.turn_on', {'percentage':75})
                elif kind == 'humidifier':
                    reverse('humidifier.turn_on', {})
                    reverse('humidifier.set_humidity', {'humidity':60})
                else:
                    reverse(domain+'.turn_on', {})
                reverse(domain+'.turn_off', {})
        elif kind == 'cover':
            command('app_cover_open','open',lambda s,b:s['ha_attributes'].get('current_position')==100,('Open','Fully Open'))
            command('app_cover_start_closing','close',lambda s,b:s['ha_state']=='closing',('Close','Fully Close'))
            command('app_cover_stop','stop',lambda s,b:s['ha_state'] not in ('opening','closing'),('Stop','Pause'))
            command('app_cover_close','close',lambda s,b:s['ha_attributes'].get('current_position')==0,('Close','Fully Close'))
            command('app_cover_position_midpoint','position',lambda s,b:abs(s['ha_attributes'].get('current_position',-1000)-50)<=5)
            # DemoCover rounds requested positions to tens; use exact fixture values.
            reverse('cover.set_cover_position',{'position':70})
            reverse('cover.set_cover_tilt_position',{'tilt_position':30})
        elif kind == 'climate':
            command('app_climate_heat','heat',lambda s,b:s['ha_state']=='heat',('Heat','Heating'))
            command('app_climate_setpoint_up','temperature',lambda s,b:s['ha_attributes'].get('temperature',0)>b['ha_attributes'].get('temperature',100),('+','Increase'))
            command('app_climate_setpoint_down','temperature_down',lambda s,b:s['ha_attributes'].get('temperature',100)<b['ha_attributes'].get('temperature',0),('−','-','Decrease'))
            reverse('climate.set_temperature',{'temperature':24})
            reverse('climate.set_hvac_mode',{'hvac_mode':'cool'})
        elif kind == 'lock':
            command('app_unlock_or_unlatch','unlock',lambda s,b:s['ha_state'] in ('unlocked','open'),('Unlock','Unlock door'))
            command('app_lock','lock',lambda s,b:s['ha_state']=='locked',('Lock','Lock door'))
            reverse('lock.unlock',{});reverse('lock.lock',{})
        elif kind == 'valve_as_plug':
            plug = mapping_experiment.VALVE_AS_PLUG
            # The hub plug reports On for every state except "off" and a valve is never "off",
            # so a closed valve shows On. Open it from HA first (HA-only, zero App input): the
            # plug then shows On truthfully and both App commands move the valve for real.
            reverse(plug['on_service'],{})
            command('app_power_off', 'power', lambda s,b: s['ha_state']==plug['off_state'], ('Turn off','Off','Power'))
            command('app_power_on', 'power', lambda s,b: s['ha_state']==plug['on_state'], ('Turn on','On','Power'))
            reverse(plug['off_service'],{})
        elif kind == 'valve':
            command('app_valve_open','open',lambda s,b:s['ha_state']=='open',('Open','Turn on'))
            command('app_valve_close','close',lambda s,b:s['ha_state']=='closed',('Close','Turn off'))
            reverse('valve.open_valve',{});reverse('valve.close_valve',{})
        if unreviewed and data['status'] == 'running':
            data['status'] = 'UNREVIEWED_DISCOVERY_REVERSE_OBSERVATION_ONLY_REQUIRES_VISUAL_REVIEW'
        if data['status'] == 'running':
            missing = any(c['status'].startswith('NOT_TESTED') for c in data['checks'])
            data['status'] = 'PARTIAL_CONTROLS_REQUIRE_REVIEW' if missing else 'FUNCTIONAL_EVIDENCE_REQUIRES_VISUAL_REVIEW'
        # H3 opt-in only: default disabled leaves this flow unchanged.
        import extended_suite
        decision, reason = extended_suite.eligibility(profile, data)
        if extended_suite.enabled():
            data['extended_suite_decision'] = {'decision': decision, 'reason': reason}
            save()
        if decision == 'run':
            def power_target(root, labels, image):
                return control(root, labels, image, 'power', ('Turn on', 'On', 'Power'))

            def relaunch_identify():
                from smartlife_guest import choose, tap
                old_pid = adb('shell', 'pidof', APP, check=False).strip()
                if not old_pid:
                    raise RuntimeError('ExtendedAppProcessNotObserved')
                adb('shell', 'am', 'force-stop', APP)
                if adb('shell', 'pidof', APP, check=False).strip():
                    raise RuntimeError('ExtendedAppDidNotStop')
                adb('shell', 'monkey', '-p', APP, '-c', 'android.intent.category.LAUNCHER', '1')
                time.sleep(10)
                info = {'old_pid': old_pid, 'actions': []}
                opened = skipped = False
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    root, labels, step = frame()
                    lowered = {label.casefold() for label in labels}
                    if result.get('device_name') in labels and not {'home', 'smart', 'me'}.issubset(lowered):
                        try:
                            root, labels, step, image = observe()
                        except RuntimeError as error:
                            if str(error) == 'VisibleDevicePanelFailure':
                                raise  # keep the real cause; do not retry into a timeout
                            time.sleep(3); continue
                        if power_target(root, labels, image):
                            info['panel_capture'] = step['capture']
                            break
                    elif {'Skip', 'Your AI Assistant for Living'}.issubset(set(labels)) and not skipped:
                        target = choose(root, ['Skip'])
                        if (target is None or target[0].get('resource-id') != APP + ':id/tv_skip'
                                or any('EditText' in n.get('class', '') for n in root.iter('node'))):
                            raise RuntimeError('ExtendedRelaunchIntroRequiresReview')
                        step.update(action='skip_observed_startup_ai_intro', target=tap(target))
                        info['actions'].append(step['capture']); skipped = True
                    elif {'home', 'smart', 'me'}.issubset(lowered) and not opened:
                        cards = [n for n in root.iter('node')
                                 if (n.get('text') or n.get('content-desc')) == result.get('device_name')]
                        target = choose(root, [result.get('device_name')])
                        if len(cards) != 1 or target is None:
                            raise RuntimeError('ExtendedRelaunchDeviceCardAmbiguous')
                        step.update(action='open_existing_visible_device_card', target=tap(target))
                        info['actions'].append(step['capture']); opened = True
                    else:
                        raise RuntimeError('ExtendedRelaunchUnknownUI')
                    time.sleep(3)
                else:
                    raise RuntimeError('ExtendedRelaunchPanelTimeout')
                new_pid = adb('shell', 'pidof', APP, check=False).strip()
                if not new_pid or new_pid == old_pid:
                    raise RuntimeError('ExtendedAppNewProcessNotObserved')
                info['new_pid'] = new_pid
                return info

            def restart_hub():
                from smartlife_hub_restart import restart_owned_hub
                return restart_owned_hub()

            def ha_call(service, body):
                domain_name, action = service.split('.', 1)
                request('http://127.0.0.1:18123/api/services/%s/%s' % (domain_name, action), body, token=token)

            data['extended_suite'] = extended_suite.run(
                profile, result.get('device_name'), observe, power_target, adb, snapshot,
                ha_call, restart_hub, relaunch_identify)
            if data.get('panel_failure'):
                # Raised during the extended phase: the basic flow had already passed, so keep it
                # with the suite result instead of leaving it on the main report.
                data['extended_suite']['panel_failure'] = data.pop('panel_failure')
            save()
    except Exception as error:
        data.update(status='FAIL_OR_REVIEW_REQUIRED', error_type=type(error).__name__,
                    error=str(error) if re.fullmatch('[A-Za-z][A-Za-z0-9]{0,80}',str(error)) else 'SeePrivateRuntime')
        if data.get('panel_failure'):
            data['status'] = data['panel_failure']['state']
    finally:
        report['ha_control'] = ('FAIL' if any(c.get('status','').startswith('FAIL') for c in data['checks']) else 'REQUIRES_REVIEW')
        report['reverse_sync'] = 'REQUIRES_VISUAL_REVIEW' if any(c.get('direction')=='ha_to_app' for c in data['checks']) else 'not_run'
        result['status'] = data['status']; save()
