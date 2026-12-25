"""把首页校园背景切成网页用的图，写出 home-scene/home-scene.json。
用法（在仓库根目录）：python -B tools/home-scene/build.py"""
import hashlib, io, json, math, pathlib, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
sys.dont_write_bytecode = True          # 别在仓库里留下缓存
import hero, night, scene
from scene import CFG, LAYERS, PAL, SEASONS, hexa

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT/'home-scene'
# 加宽版画布比定稿左右各多 120、顶部多 90
PAD_X, PAD_Y = 120, 90
# 平板（600 到 1023 宽、放大 2 倍）：各层在 768 宽窗口左沿对应的画布 x
TABLET_LEFT = dict(sky=288, mtn=288, far=172, mid=182, near=420, fore=210)
TABLET_WIDTH = 512
CANVAS = dict(desktop=(960, 540), phone=(390, 844))
APPROVED = dict(
    day=dict(id='P-A-v5', sums='f8664d10f9b8f2cb0240e0afc22d96862cc7bb6e4e341d67e5b264acace74a7f'),
    night=dict(id='P-A-N-v1', sums='1bb54d85f283c5f0f2d97e7e6d1f1b518dcea5f52016c2fb4e5e1d0e51840663'),
    wide=dict(id='P-A-W-v1', sums='eb6aa6367100b07ac34ba79853bdaa59a581c954a7bf94248bada425b62c52ae'),
)

def rgba(im): return np.array(im.convert('RGBA'))

def draw(job):
    dev, ox, oy = job
    out, lit = scene.build(dev, ox, oy)
    return {key: rgba(im) for key, im in out.items()}, lit

def paste(wide, approved, x, y):
    """中间按定稿来：把定稿像素原样放进加宽画布。"""
    out = wide.copy()
    out[y:y+approved.shape[0], x:x+approved.shape[1]] = approved
    return out

def travel(dev, layer):
    """这一层从页顶到页底上移的定稿像素。天空、云、星月不动。"""
    return CFG[dev]['D'].get(layer, 0)/CFG[dev]['k']

def hidden(layer, solid, dev, shape):
    """layer 上从页顶起一直被某个近处图层挡住的像素。solid 是各层四季都不透明的位置。"""
    H, W = shape
    order = ('sky',)+LAYERS
    nearer = order[order.index(layer)+1:]
    def covered(tablet):
        out = np.zeros((H, W), bool)
        for m in nearer:
            sweep = math.ceil(travel(dev, m)-travel(dev, layer))+1
            src = solid[m]
            # 超出近处图层下沿的位置已在画面之外，按挡住算；上下各留 1 行余量
            tall = np.ones((max(src.shape[0], H+sweep)+1, W), bool)
            tall[:src.shape[0]] = src
            gaps = np.zeros((tall.shape[0]+1, W), np.int32)
            np.cumsum(~tall, 0, out=gaps[1:])
            y = np.arange(H)
            col = gaps[y+sweep+1]-gaps[np.maximum(y-1, 0)] == 0
            if tablet:
                dx = TABLET_LEFT[m]-TABLET_LEFT[layer]
                moved = np.zeros_like(col)
                a, b = max(0, -dx), min(W, W-dx)
                moved[:, a:b] = col[:, a+dx:b+dx]
                col = moved
            out |= col
        return out
    out = covered(False)
    if dev == 'desktop':                      # 平板各层左右错开，两种摆法都挡住才算
        a = TABLET_LEFT[layer]
        seen = np.zeros((H, W), bool); seen[:, a:a+TABLET_WIDTH] = True
        out &= ~seen | covered(True)
    return out

def rows(*arrays):
    used = np.nonzero(np.any([a[..., 3].any(1) for a in arrays], axis=0))[0]
    return int(used[0]), int(used[-1])+1

def webp(arr):
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, 'WEBP', lossless=True, quality=100, method=6)
    return buf.getvalue()

def store(name, arr):
    data = webp(arr)
    digest = hashlib.sha256(data).hexdigest()
    rel = f'home-scene/{name}.{digest[:8]}.webp'
    (ROOT/rel).write_bytes(data)
    return dict(src=rel, bytes=len(data), sha256=digest)

def build_set(dev, days, lit, wide_days=None, wide_lit=None):
    """切一套图集和灯光图。返回清单条目、图层和没有脚本时用的画面要的东西。"""
    W = CANVAS[dev][0]
    if dev == 'desktop':
        layers = {(l, s): paste(wide_days[(l, s)], days[(l, s)], PAD_X, PAD_Y) for l in LAYERS for s in SEASONS}
        offset = (PAD_X, PAD_Y)
    else:
        layers = dict(days)
        offset = (0, 0)
    solid = {l: np.all([layers[(l, s)][..., 3] == 255 for s in SEASONS], axis=0) for l in LAYERS}
    clouds = {s: rgba(scene.clouds(dev, s, *offset)) for s in SEASONS}
    _, stars = night.sky(dev, 'spring', *offset)
    stars = rgba(stars)
    sky_hidden = hidden('sky', solid, dev, stars.shape[:2])
    masks = {l: hidden(l, solid, dev, layers[(l, 'spring')].shape[:2]) for l in LAYERS}

    def cleared(arr, mask):
        out = arr.copy(); out[mask[:arr.shape[0], :arr.shape[1]]] = 0
        return out

    atlas = {('cloud', s): cleared(clouds[s], sky_hidden) for s in SEASONS}
    atlas.update({(l, s): cleared(layers[(l, s)], masks[l]) for l in LAYERS for s in SEASONS})
    strips, parts, sheet = [], {s: [] for s in SEASONS}, 0
    for name in ('cloud',)+LAYERS:
        y0, y1 = rows(*(atlas[(name, s)] for s in SEASONS))
        strips.append(dict(layer=name, sheetY=sheet, height=y1-y0, y=y0))
        for s in SEASONS: parts[s].append(atlas[(name, s)][y0:y1])
        sheet += y1-y0

    source = wide_days if dev == 'desktop' else days
    items = wide_lit if dev == 'desktop' else lit
    glow = {l: night.lights(items[l], source[(l, 'spring')]) for l in LAYERS if l in items}
    entries = [('sky', 'stars', cleared(stars, sky_hidden))]
    for l, (g, c) in glow.items():
        entries += [(l, 'glow', cleared(g, masks[l])), (l, 'core', cleared(c, masks[l]))]
    light_strips, light_parts, sheet = [], [], 0
    for layer, kind, arr in entries:
        if not arr[..., 3].any(): continue
        y0, y1 = rows(arr)
        light_strips.append(dict(layer=layer, kind=kind, sheetY=sheet, height=y1-y0, y=y0))
        light_parts.append(arr[y0:y1]); sheet += y1-y0

    edge = None
    if dev == 'desktop':
        # 定稿在画面右缘模糊时有反射，灯光比加宽版亮一小块：单独留一份定稿版本
        found = []
        for l, pair in ((l, night.lights(lit[l], days[(l, 'spring')])) for l in LAYERS if l in lit):
            for kind, ours, theirs in zip(('glow', 'core'), pair, glow[l]):
                mine = paste(theirs, ours, PAD_X, PAD_Y)
                diff = (mine != theirs).any(-1)
                if diff.any(): found.append((l, kind, mine, diff))
        if len(found) != 1: raise SystemExit(f'定稿与加宽版的灯光差异不是一处：{[f[:2] for f in found]}')
        layer, kind, mine, diff = found[0]
        ys, xs = np.nonzero(diff)
        x, y, w, h = int(xs.min()), int(ys.min()), int(np.ptp(xs))+1, int(np.ptp(ys))+1
        patch = cleared(mine, masks[layer])[y:y+h, x:x+w]
        edge = dict(layer=layer, kind=kind, maxViewWidth=CFG[dev]['VW']//CFG[dev]['k'], rect=[x, y, w, h], sheetAt=[0, sheet])
        row = np.zeros((h, W, 4), np.uint8); row[:, :w] = patch
        light_parts.append(row)

    images = {s: store(f'{dev}-{s}', np.concatenate(parts[s])) for s in SEASONS}
    images['lights'] = store(f'{dev}-lights', np.concatenate(light_parts))

    # 没有脚本时的画面：夜间春季页顶，加宽版灯光
    night_layers = {}
    for l in LAYERS:
        arr = night.recolor(layers[(l, 'spring')], night.lut(night.TONE['spring'], night.HORIZON['spring'], night.HAZE[l]))
        if l in glow: arr = night.apply(arr, *glow[l])
        night_layers[l] = arr
    night_base, _ = night.sky(dev, 'spring', *offset)
    out = dict(images=images, strips=strips, lights=light_strips)
    if edge: out['edge'] = edge
    return out, night_base, night_layers

def still(base, layers, size, left):
    """页顶画面：left 是各层在窗口左沿对应的画布 x。"""
    w, h = size
    im = base.crop((left['sky'], 0, left['sky']+w, h))
    for l in LAYERS:
        im.alpha_composite(Image.fromarray(layers[l]).crop((left[l], 0, left[l]+w, h)))
    return np.array(im.convert('RGB'))

def sky_spec(dev):
    """天空由网页画：这里给出定稿脚本里的位置和大小（定稿像素）。"""
    c = CFG[dev]; W, VH = c['VW']//c['k'], c['VH']//c['k']
    n = lambda v: int(v) if float(v).is_integer() else round(float(v), 4)
    sun, moon = scene.SUN, night.MOON[dev]
    return dict(
        dayLimit=n(VH*scene.DAY_LIMIT), nightLimit=n(VH*night.NIGHT_LIMIT),
        sun=dict(center=[n(W*sun['x']), n(VH*sun['y'])], radius=n(VH*sun['r']), falloff=n(VH*sun['falloff']), amount=sun['amount']),
        moonGlow=dict(center=[n(W*moon['x']), n(VH*moon['y'])], falloff=n(VH*night.MOON_GLOW['falloff']), amount=night.MOON_GLOW['amount']),
    )

def main():
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob('*.webp'): old.unlink()
    with ProcessPoolExecutor(3) as pool:
        (days, lit), (wide_days, wide_lit), (phone_days, phone_lit) = pool.map(
            draw, [('desktop', 0, 0), ('desktop', PAD_X, PAD_Y), ('phone', 0, 0)])

    desktop, d_base, d_night = build_set('desktop', days, lit, wide_days, wide_lit)
    phone, p_base, p_night = build_set('phone', phone_days, phone_lit)

    heroes = {}
    for name, dev in (('hero-large', 'desktop'), ('hero-small', 'phone')):
        im = hero.cliff(dev); k = CFG[dev]['k']
        arr = rgba(im.resize((im.width//k, im.height//k), Image.NEAREST))
        heroes[name] = store(name, arr)
        heroes[name+'-night'] = store(name+'-night', night.recolor(arr, night.lut(night.HERO_TONE)))

    same = dict.fromkeys(('sky',)+LAYERS, 0)
    statics = dict(
        desktop=store('desktop-static', still(d_base, d_night, CANVAS['desktop'], same)),
        tablet=store('tablet-static', still(d_base, d_night, (TABLET_WIDTH, CANVAS['desktop'][1]), TABLET_LEFT)),
        phone=store('phone-static', still(p_base, p_night, CANVAS['phone'], same)),
    )

    def set_entry(dev, built, hero_name, approved):
        images = dict(built['images'], hero=heroes[hero_name], heroNight=heroes[hero_name+'-night'], static=statics[dev])
        k = CFG[dev]['k']
        out = dict(size=list(CANVAS[dev]), approved=approved, travelUnit=k, travel=CFG[dev]['D'], images=images,
                   strips=built['strips'], lights=built['lights'])
        if 'edge' in built: out['edge'] = built['edge']
        out['sky'] = sky_spec(dev)
        return out

    manifest = dict(
        version=1, license='CC BY-NC 4.0', approved=APPROVED,
        frame=dict(phoneMaxWidth=599, tabletMaxWidth=1023, phoneBase=390, minScale=2, fullWidth=960, fullHeight=540,
                   shortHeight=480, shortMinScale=1),
        sets=dict(
            desktop=set_entry('desktop', desktop, 'hero-large', [PAD_X, PAD_Y, 720, 450]),
            tablet=dict(use='desktop', onlyAtScale=2, left=TABLET_LEFT, centerBelow=768, heroDrop=20,
                        images=dict(hero=heroes['hero-small'], heroNight=heroes['hero-small-night'], static=statics['tablet'])),
            phone=set_entry('phone', phone, 'hero-small', [0, 0, 390, 844]),
        ),
        sky=dict(
            dither=[list(r) for r in night.BAYER], dayStep=scene.DAY_STEP, nightStep=night.NIGHT_STEP,
            glowRadius=scene.GLOW_RADIUS,
            seasons={s: dict(day=[list(hexa(c)) for c in PAL[s]['sky']],
                             night=[list(night.ZENITH[s]), list(night.HORIZON[s])],
                             sunlight=list(scene.SUNLIGHT[s])) for s in SEASONS},
            moonlight=list(night.MOONLIGHT),
        ),
        night=dict(
            gamma=night.GAMMA, selfMultiply=.55, gain=1.018, offset=-.008,
            seasons={s: dict(scale=list(night.TONE[s][0]), add=list(night.TONE[s][1])) for s in SEASONS},
            haze=night.HAZE, hero=dict(scale=list(night.HERO_TONE[0]), add=list(night.HERO_TONE[1])),
        ),
        veil=dict(day=[255,253,242], night=[14,20,18], opacity=.24, fadeFromWidth=1024, solidHalfWidth=440, clearHalfWidth=630),
    )
    text = json.dumps(manifest, ensure_ascii=False, indent=2)+'\n'
    (OUT/'home-scene.json').write_text(text, encoding='utf-8', newline='\n')

    total = lambda *items: sum(i['bytes'] for i in items)/1024
    for name in ('desktop', 'tablet', 'phone'):
        src = desktop['images'] if name != 'phone' else phone['images']
        h = heroes['hero-large' if name == 'desktop' else 'hero-small']
        hn = heroes[('hero-large' if name == 'desktop' else 'hero-small')+'-night']
        day = [src[s] for s in SEASONS]
        print(f'{name}: 白天 {total(*day, h):.1f} KB, 晚自习 {total(*day, src["lights"], hn):.1f} KB, '
              f'没有脚本 {total(statics[name], hn):.1f} KB')

if __name__ == '__main__':
    main()
