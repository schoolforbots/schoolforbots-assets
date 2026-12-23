"""Homepage scene: three parallax layers of hand-written vector art.

Usage: python tools/home_scene.py
Writes home/far.svg, home/mid.svg, home/near.svg and the homeScene entry of manifest.json.
Standard library only. After changing the drawing, measure the outer boxes again and update BOXES.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# name: (day, night)
C = {
    'leaf': ('#5DAE4B', '#2A5346'),
    'leaf-shade': ('#44903C', '#1F4038'),
    'trunk': ('#8A5A36', '#3E2F33'),
    'grass': ('#9CCF62', '#22332F'),
    'wall': ('#E6D3AC', '#5A5670'),
    'wall-shade': ('#D2BB8E', '#48455E'),
    'cap': ('#7590AC', '#34436A'),
    'body': ('#F8EDD2', '#6A6785'),
    'body-shade': ('#E4D0A8', '#4E4B69'),
    'roof': ('#F5853F', '#8E3F3A'),
    'roof-shade': ('#D9642A', '#6C2D31'),
    'window': ('#4A97D2', '#FFD36B'),
    'window-off': ('#3F86C0', '#27355F'),
    'trim': ('#FFFFFF', '#9A97B4'),
    'door': ('#2F6FA8', '#F0B64F'),
    'path': ('#F3E7C4', '#242A33'),
    'kerb': ('#D8C491', '#2F3641'),
    'skin': ('#F7F8FA', '#C3C7DA'),
    'skin-shade': ('#C9D1DC', '#8E93AE'),
    'face': ('#2E3A4F', '#121829'),
    'eye': ('#8FE6F5', '#9CF2FF'),
    'coat': ('#2F63A8', '#34558C'),
    'coat-shade': ('#244E88', '#283F6C'),
    'ink': ('#35404F', '#1B2137'),
}


# Outer boxes [x, y, width, height] as shares of the canvas, one per thing, in drawing order.
# Measured from the rendered layers in a browser.
BOXES = {
    'far': [
        [0.0074, 0.3917, 0.0211, 0.475],
        [0.0297, 0.2833, 0.0172, 0.5833],
        [0.1055, 0.3083, 0.0234, 0.5583],
        [0.1004, 0.45, 0.0453, 0.4167],
        [0.2227, 0.4, 0.0203, 0.4667],
        [0.232, 0.275, 0.0359, 0.5917],
        [0.2605, 0.425, 0.0414, 0.4417],
        [0.393, 0.3333, 0.0188, 0.5333],
        [0.4234, 0.2833, 0.025, 0.5833],
        [0.4223, 0.4167, 0.0438, 0.45],
        [0.548, 0.2833, 0.0289, 0.5833],
        [0.5879, 0.3417, 0.018, 0.525],
        [0.5824, 0.4417, 0.0297, 0.425],
        [0.6617, 0.275, 0.0344, 0.5917],
        [0.6879, 0.3917, 0.0195, 0.475],
        [0.7656, 0.3, 0.0234, 0.5667],
        [0.7984, 0.2833, 0.0172, 0.5833],
        [0.8258, 0.3667, 0.0219, 0.5],
        [0.7895, 0.45, 0.0641, 0.4167],
        [0.9297, 0.325, 0.0313, 0.5417],
        [0.9758, 0.4, 0.0188, 0.4667],
    ],
    'mid': [
        [0.0488, 0.3583, 0.0492, 0.5083],
        [0.1539, 0.3083, 0.0672, 0.5583],
        [0.307, 0.375, 0.0805, 0.4917],
        [0.4711, 0.2625, 0.0766, 0.6042],
        [0.6191, 0.3333, 0.0508, 0.5333],
        [0.7117, 0.3667, 0.0547, 0.5],
        [0.8586, 0.3417, 0.0719, 0.525],
    ],
    'near': [
        [0.0652, 0.5167, 0.0223, 0.3667],
        [0.1895, 0.475, 0.0246, 0.4083],
        [0.2152, 0.5417, 0.0207, 0.3417],
        [0.2895, 0.4625, 0.0277, 0.4208],
        [0.3738, 0.525, 0.0215, 0.3583],
        [0.4629, 0.4542, 0.0258, 0.4292],
        [0.6043, 0.4958, 0.023, 0.3875],
        [0.6879, 0.4583, 0.0281, 0.425],
        [0.7184, 0.5458, 0.0203, 0.3375],
        [0.827, 0.4875, 0.0238, 0.3958],
        [0.934, 0.5042, 0.0227, 0.3792],
    ],
}


def f(name):
    return f'fill="var(--sfb-scene-{name},{C[name][0]})"'


def rect(name, x, y, w, h, r=0):
    rx = f' rx="{r}"' if r else ''
    return f'<rect {f(name)} x="{x}" y="{y}" width="{w}" height="{h}"{rx}/>'


def circle(name, x, y, r):
    return f'<circle {f(name)} cx="{x}" cy="{y}" r="{r}"/>'


def path(name, d):
    return f'<path {f(name)} d="{d}"/>'


def thing(name, body):
    """One drawn thing: a direct child of the scene, so it can be measured on its own."""
    return f'<g data-name="{name}">{body}</g>'


def tree(cx, height, r, kind='round'):
    """kind: round (one ball), tall (oval crown), bushy (three balls). height is above the ground line."""
    top = 208 - height
    if kind == 'tall':
        rx, ry = r, round(r * 1.45)
        cy = top + ry
        return thing('tree', path('trunk', f'M{cx-5} {cy+20}h10l2 {208-cy-20}h-14z')
                     + f'<ellipse {f("leaf")} cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/>'
                     + path('leaf-shade', f'M{cx} {top}a{rx} {ry} 0 0 1 0 {2*ry}C{cx+rx*0.7:.0f} {cy+ry*0.5:.0f} '
                                          f'{cx+rx*0.7:.0f} {cy-ry*0.5:.0f} {cx} {top}z'))
    cy = top + r
    k = r / 38
    trunk = path('trunk', f'M{cx-6} {cy+20}h12l2 {208-cy-20}h-16z')
    shade = path('leaf-shade', f'M{cx+r*0.62:.1f} {cy-r*0.785:.1f}A{r} {r} 0 0 1 {cx-r*0.70:.1f} {cy+r*0.714:.1f}'
                               f'C{cx+10*k:.1f} {cy+26*k:.1f} {cx+32*k:.1f} {cy+2*k:.1f} {cx+r*0.62:.1f} {cy-r*0.785:.1f}z')
    if kind == 'bushy':
        side = round(r * 0.68)
        return thing('tree', trunk + circle('leaf-shade', cx - side, cy + side // 2 + 4, side)
                     + circle('leaf-shade', cx + side, cy + side // 2 + 7, side) + circle('leaf', cx, cy, r) + shade)
    return thing('tree', trunk + circle('leaf', cx, cy, r) + shade)


def wall(x0, x1, height=108):
    """Solid brick wall with coping and square piers. height is the top of the piers above the ground line."""
    top = 208 - height
    out = [rect('wall', x0, top + 12, x1 - x0, 196 - top), rect('cap', x0, top + 6, x1 - x0, 8),
           rect('wall-shade', x0, top + 14, x1 - x0, 4), rect('wall-shade', x0, 196, x1 - x0, 12)]
    d = ''.join(f'M{x0} {y}h{x1-x0}v2h-{x1-x0}z' for y in range(top + 30, 196, 16))
    for row, y in enumerate(range(top + 18, 196, 16)):
        h = min(y + 14, 196) - y
        d += ''.join(f'M{x} {y}h2v{h}h-2z' for x in range(x0 + 20 + (row % 2) * 12, x1 - 10, 24))
    out.append(path('wall-shade', d))
    bays = max(1, round((x1 - x0) / 60))
    step = (x1 - x0 - 12) / bays
    for i in range(bays + 1):
        px = round(x0 + i * step)
        out += [rect('wall', px, top + 6, 8, 202 - top), rect('wall-shade', px + 8, top + 6, 4, 202 - top),
                rect('cap', px - 1, top, 14, 8, 2)]
    return thing('wall', ''.join(out))


def window(x, y, lit=True, w=18, h=22):
    return (rect('trim', x - 2, y - 2, w + 4, h + 4) + rect('window' if lit else 'window-off', x, y, w, h)
            + rect('trim', x + w // 2 - 1, y, 2, h))


def windows(x0, x1, y, n, dark=(), w=18, h=22):
    """n windows spread evenly between x0 and x1; the ones listed in dark are unlit at night."""
    gap = (x1 - x0 - n * w) / (n + 1)
    return ''.join(window(round(x0 + gap + i * (w + gap)), y, i not in dark, w, h) for i in range(n))


def door(cx, w=28, h=34):
    x, y = cx - w // 2, 204 - h
    return (rect('trim', x - 2, y - 2, w + 4, h + 2) + rect('door', x, y, w, h) + rect('trim', cx - 1, y, 2, h))


def block(x, w, height, roof):
    """Flat-roofed teaching block with a parapet and a small stair head."""
    top = 208 - height
    n = max(3, w // 36)
    rows = [top + 30, top + 64]
    out = [rect('body', x, top + 16, w, 192 - top), rect(roof, x - 4, top + 12, w + 8, 10),
           rect(roof + '-shade' if roof == 'roof' else 'ink', x - 4, top + 20, w + 8, 4),
           rect('body', x + 14, top + 2, 34, 10), rect(roof, x + 11, top, 40, 5)]
    for r, y in enumerate(rows):
        out.append(windows(x, x + w, y, n, dark=((r * 2 + 1) % n,)))
        out.append(rect('body-shade', x, y + 27, w, 4))
    out += [door(x + w // 2), rect(roof, x + w // 2 - 22, 164, 44, 5), rect('body-shade', x, 201, w, 7)]
    return thing('building', ''.join(out))


def house(x, w, height, roof):
    """Small two-storey classroom with a gable roof and a round window."""
    top = 208 - height
    cx = x + w // 2
    eave = top + 40
    shade = 'roof-shade' if roof == 'roof' else 'cap'
    out = [rect('body', x, eave, w, 208 - eave),
           path('body', f'M{x} {eave+2}L{cx} {top+8}L{x+w} {eave+2}z'),
           path(roof, f'M{x-8} {eave}L{cx} {top}L{x+w+8} {eave}l-6 7L{cx} {top+11}L{x-2} {eave+7}z'),
           path(shade, f'M{cx} {top}L{x+w+8} {eave}l-6 7L{cx} {top+11}z'),
           circle('trim', cx, top + 28, 10), circle('window', cx, top + 28, 7),
           windows(x, x + w, eave + 12, 3, dark=(2,), w=18, h=20),
           rect('body-shade', x, eave + 39, w, 4),
           windows(x, cx - 14, 168, 1, w=20, h=22), windows(cx + 14, x + w, 168, 1, dark=(0,), w=20, h=22),
           door(cx, 24, 32), rect('body-shade', x, 201, w, 7)]
    return thing('building', ''.join(out))


def hall(x, w, height, roof):
    """Long low hall with a curved roof and tall arched windows."""
    top = 208 - height
    eave = top + 34
    shade = 'roof-shade' if roof == 'roof' else 'ink'
    out = [rect('body', x, eave, w, 208 - eave),
           path(roof, f'M{x-6} {eave+4}Q{x+w/2:.0f} {2*top-eave-4} {x+w+6} {eave+4}z'),
           rect(shade, x - 6, eave + 2, w + 12, 6)]
    n = max(4, w // 36)
    gap = (w - n * 18) / (n + 1)
    for i in range(n):
        if i == n // 2:
            continue
        wx, wy = round(x + gap + i * (18 + gap)), eave + 18
        lit = 'window-off' if i == 1 else 'window'
        out += [path('trim', f'M{wx-2} {wy+11}a11 11 0 0 1 22 0V{wy+43}h-22z'),
                path(lit, f'M{wx} {wy+11}a9 9 0 0 1 18 0V{wy+41}h-18z'),
                rect('trim', wx + 8, wy + 2, 2, 39)]
    mid = round(x + gap + (n // 2) * (18 + gap)) + 9
    out += [door(mid, 28, 36), rect('body-shade', x, 201, w, 7)]
    return thing('building', ''.join(out))


def main_building():
    out = []
    # two wings
    for x in (1208, 1330):
        out += [rect('body', x, 90, 70, 118), rect('body-shade', x, 90, 70, 5),
                rect('roof', x - 2, 76, 74, 10), rect('roof-shade', x - 2, 86, 74, 5),
                rect('roof', x, 127, 70, 4), rect('roof', x, 165, 70, 4)]
    off = {(1213, 99), (1360, 137), (1237, 175)}
    for y in (99, 137, 175):
        for x in (1213, 1237, 1336, 1360):
            out.append(window(x + 1, y, (x, y) not in off))
    # middle bay, a little taller: gable, clock, door
    out += [
        rect('body', 1276, 90, 56, 118),
        path('body', 'M1276 92L1304 72L1332 92z'),
        path('roof', 'M1270 90L1304 62L1338 90L1332 96L1304 73L1276 96z'),
        path('roof-shade', 'M1304 62L1338 90L1332 96L1304 73z'),
        rect('body-shade', 1327, 95, 5, 113),
        circle('cap', 1304, 98, 12), circle('trim', 1304, 98, 9),
        path('ink', 'M1303 91h2v8h-2zM1303 97h7v2h-7z'),
        window(1282, 120, True, 20, 24), window(1306, 120, True, 20, 24),
        rect('roof', 1278, 155, 52, 7), rect('roof-shade', 1278, 162, 52, 4),
        rect('trim', 1286, 170, 36, 34), rect('door', 1288, 172, 32, 32), rect('trim', 1303, 172, 2, 32),
        rect('body-shade', 1208, 201, 192, 7),
        rect('kerb', 1280, 204, 48, 4),
    ]
    return thing('building', ''.join(out))


BAGS = {'orange': ('roof', 'roof-shade'), 'green': ('leaf', 'leaf-shade'), 'brown': ('trunk', 'ink')}


def student(x, s=1.0, bag='orange', pose='stand', bottom='shorts', head='box', top='aerial', flip=False):
    """A new, generic robot pupil in school uniform with a satchel. Drawn in a 64 x 102 box, feet on the path."""
    b, bs = BAGS[bag]
    out = [
        # the satchel: wider than the shoulders, with a carry loop and side pockets
        path(bs, 'M5 52q-7 2-6 14v9q1 9 9 9z M59 52q7 2 6 14v9q-1 9-9 9z'),
        rect(b, 6, 46, 52, 40, 12), rect(bs, 6, 74, 52, 3),
    ]
    # legs, socks and shoes
    if pose == 'walk':
        out += [path('skin-shade', 'M21 80h9l-7 17h-9z'), path('skin-shade', 'M34 80h9l7 17h-9z'),
                rect('face', 9, 95, 16, 7, 3), rect('face', 40, 95, 16, 7, 3)]
    else:
        out += [rect('skin-shade', 21, 82, 9, 15), rect('skin-shade', 34, 82, 9, 15),
                rect('trim', 21, 90, 9, 6), rect('trim', 34, 90, 9, 6),
                rect('face', 16, 95, 15, 7, 3), rect('face', 33, 95, 15, 7, 3)]
    if bottom == 'skirt':
        out += [path('cap', 'M17 74h30l7 16H10z'), path('ink', 'M23 77h2l-3 13h-2zM31 77h2v13h-2zM39 77h2l3 13h-2z')]
    else:
        out += [path('ink', 'M17 74h30l2 14H35l-3-7-3 7H15z')]
    # arms
    left = [path('coat', 'M19 52L7 74l8 5 10-18z'), circle('skin', 11, 79, 5)]
    right = [path('coat-shade', 'M45 52l12 22-8 5-10-18z'), circle('skin-shade', 53, 79, 5)]
    if pose == 'wave':
        right = [path('coat-shade', 'M44 51l16-12 5 8-17 17z'), circle('skin-shade', 65, 39, 6)]
    if pose != 'book':
        out += left + right
    # navy school jacket with a sailor collar and a red-orange neckerchief
    out += [
        path('coat', 'M22 49h20q5 0 6 6l2 24H14l2-24q1-6 6-6z'),
        path('coat-shade', 'M38 49h4q5 0 6 6l2 24H38z'),
        path('trim', 'M20 49h24l-3 8-9 10-9-10z'),
        path('coat', 'M26 49h12l-6 10z'),
        path('roof', 'M28 59h8l-2 4 3 10-5 4-5-4 3-10z'),
        # satchel straps with buckles
        path(b, 'M17 51h6l1 24h-6z'), path(b, 'M47 51h-6l-1 24h6z'),
        rect('ink', 17, 66, 8, 4, 1), rect('ink', 39, 66, 8, 4, 1),
    ]
    if pose == 'book':
        out += [path('coat', 'M17 54L8 70l15 8 4-8z'), path('coat-shade', 'M47 54l9 16-15 8-4-8z'),
                rect('leaf' if bag != 'green' else 'roof', 20, 64, 24, 18, 2), rect('trim', 24, 68, 16, 3),
                circle('skin', 20, 75, 5), circle('skin-shade', 44, 75, 5)]
    # neck, ears, head, screen face
    out += [rect('skin-shade', 26, 43, 12, 7), rect('cap', 1, 19, 8, 16, 4), rect('cap', 55, 19, 8, 16, 4)]
    if head == 'round':
        out += [f'<ellipse {f("skin")} cx="32" cy="26" rx="28" ry="21"/>',
                path('skin-shade', 'M46 8q14 7 14 18 0 21-28 21 22-6 22-21 0-11-8-18z'),
                rect('face', 13, 15, 38, 23, 11)]
    else:
        out += [rect('skin', 5, 6, 54, 40, 15),
                path('skin-shade', 'M45 7q14 3 14 18v4q0 17-17 17H22q17-1 22-12 5-10 1-27z'),
                rect('face', 12, 14, 40, 25, 10)]
    if pose == 'wave':
        out.append(path('eye', 'M19 27q4-9 9 0h-3q-2-4-3 0zM36 27q4-9 9 0h-3q-2-4-3 0z'))
    else:
        out += [rect('eye', 20, 20, 7, 9, 3), rect('eye', 37, 20, 7, 9, 3)]
    out.append(path('eye', 'M27 32h10q-1 4-5 4t-5-4z'))
    if top == 'aerial':
        out += [rect('ink', 31, 1, 2, 6), circle('roof', 32, 2, 3)]
    elif top == 'twin':
        out += [path('ink', 'M19 8l-4-7h3l4 7zM45 8l4-7h-3l-4 7z'), circle('leaf', 16, 2, 3), circle('leaf', 48, 2, 3)]
    else:  # school cap
        out += [path('coat', 'M11 12q2-12 21-12t21 12z'), rect('coat-shade', 9, 10, 46, 4, 2)]
    y = round(212 - 102 * s, 1)
    move = f'translate({x + (64 * s if flip else 0):g} {y:g}) scale({-s if flip else s:g} {s:g})'
    return thing('student', f'<g transform="{move}">{"".join(out)}</g>')


# x, scale, then looks. 1186 is the one in the phone safe area.
STUDENTS = [
    dict(x=168, s=0.86, bag='green', pose='walk', head='round', top='cap'),
    dict(x=486, s=0.95, bag='brown', pose='book', bottom='skirt', top='twin'),
    dict(x=552, s=0.8, bag='orange', head='round'),
    dict(x=742, s=0.98, bag='green', pose='wave', bottom='skirt'),
    dict(x=958, s=0.84, bag='orange', pose='walk', top='cap', flip=True),
    dict(x=1186, s=1.0, bag='orange'),
    dict(x=1548, s=0.9, bag='green', pose='book', head='round', top='twin'),
    dict(x=1768, s=1.0, bag='brown', pose='wave', top='cap', flip=True),
    dict(x=1840, s=0.79, bag='orange', bottom='skirt', head='round'),
    dict(x=2118, s=0.92, bag='green', pose='walk', top='twin'),
    dict(x=2392, s=0.88, bag='brown', pose='book', bottom='skirt'),
]


def far_layer():
    return ''.join([
        tree(46, 114, 27), tree(98, 140, 22, 'tall'),
        tree(300, 134, 30), wall(258, 372, 100),
        tree(596, 112, 26), tree(640, 142, 34, 'bushy'),
        wall(668, 772, 106),
        tree(1030, 128, 24, 'tall'),
        # phone safe area, as approved in A-v1
        tree(1116, 140, 32), wall(1082, 1192, 108), tree(1440, 140, 37),
        tree(1528, 126, 23, 'tall'), wall(1492, 1566, 102),
        tree(1738, 142, 33, 'bushy'), tree(1786, 114, 25),
        tree(1990, 136, 30),
        tree(2066, 140, 22, 'tall'), tree(2142, 120, 28), wall(2022, 2184, 100),
        tree(2420, 130, 29, 'bushy'),
        tree(2522, 112, 24),
        rect('grass', 0, 203, 2560, 37),
    ])


def mid_layer():
    return ''.join([
        house(132, 112, 122, 'cap'),
        block(398, 164, 134, 'roof'),
        hall(792, 194, 118, 'cap'),
        main_building(),
        house(1592, 116, 128, 'roof'),
        block(1826, 132, 120, 'cap'),
        hall(2204, 172, 126, 'roof'),
        rect('grass', 0, 207, 2560, 33),
    ])


def near_layer():
    shadows = ''.join(f'<ellipse {f("kerb")} cx="{d["x"] + 32 * d["s"]:g}" cy="213" rx="{28 * d["s"]:g}" ry="3"/>'
                      for d in STUDENTS)
    return (rect('kerb', 0, 209, 2560, 31) + rect('path', 0, 212, 2560, 28) + shadows
            + ''.join(student(**d) for d in STUDENTS))


def svg(body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2560 240"><g id="scene">'
            + body + '</g></svg>\n')


def scene_entry(files):
    """The homeScene value of manifest.json. Night colours live only here."""
    layers = []
    for layer in ('far', 'mid', 'near'):
        names = re.findall(r'data-name="([a-z]+)"', files[layer])
        boxes = BOXES[layer]
        if len(names) != len(boxes):
            raise SystemExit(f'{layer}: {len(names)} things drawn but {len(boxes)} boxes; measure again')
        layers.append({'id': layer, 'image': f'home/{layer}.svg',
                       'objects': [{'name': n, 'box': b} for n, b in zip(names, boxes)]})
    return {'viewBox': [2560, 240], 'license': 'CC BY-NC 4.0', 'layers': layers,
            'colors': {n: {'day': day, 'night': night} for n, (day, night) in C.items()}}


def manifest_with(text, entry):
    """Put homeScene into the manifest text without reformatting any other key."""
    body = json.dumps(entry, ensure_ascii=False, indent=2)
    # one box or viewBox per line
    body = re.sub(r'\[\s+([\d.]+(?:,\s+[\d.]+)*)\s+\]',
                  lambda m: '[' + ', '.join(re.split(r',\s+', m.group(1))) + ']', body)
    body = body.replace('\n', '\n  ')
    key = '\n  "homeScene": '
    if key in text:
        start = text.index(key) + len(key)
        end = json.JSONDecoder().raw_decode(text, start)[1]
        return text[:start] + body + text[end:]
    head = text.rstrip()
    if not head.endswith('}'):
        raise SystemExit('manifest.json does not end with an object')
    return head[:-1].rstrip() + ',' + key + body + '\n}\n'


def main():
    files = {'far': svg(far_layer()), 'mid': svg(mid_layer()), 'near': svg(near_layer())}
    manifest = ROOT / 'manifest.json'
    text = manifest_with(manifest.read_bytes().decode('utf-8').replace('\r\n', '\n'), scene_entry(files))
    (ROOT / 'home').mkdir(exist_ok=True)
    for layer, source in files.items():
        (ROOT / 'home' / f'{layer}.svg').write_bytes(source.encode('utf-8'))
    manifest.write_bytes(text.encode('utf-8'))


if __name__ == '__main__':
    main()
