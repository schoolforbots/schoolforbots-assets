"""主角：左下角悬崖上的家长和孩子背影。"""
import random
import numpy as np
from PIL import Image
from paint import P, mix, bez

def cliff(dev):
    """主角：家长、孩子和脚下的悬崖。固定在屏幕左下角。返回屏幕像素 RGBA。"""
    if dev == 'desktop': w, h, k, ph, ch = 98, 128, 2, 74, 45
    else: w, h, k, ph, ch = 66, 104, 1, 56, 34
    p = P(w, h); rnd = random.Random(5)
    top = h-(42 if dev == 'desktop' else 32)
    edge = [(0, top-4), (w*.28, top-6), (w*.62, top-1), (w*.84, top+2), (w-2, top+9), (w-8, top+17), (w*.76, top+22), (w*.66, h), (0, h)]
    p.poly([(x+4, y+2) for x, y in edge], (112,128,88))
    p.poly(edge, (164,142,104))
    p.poly([(0, top+8), (w*.3, top+6), (w*.5, top+20), (w*.42, h), (0, h)], (188,168,126))
    p.poly([(w*.56, top+10), (w*.84, top+14), (w*.76, top+22), (w*.66, h), (w*.54, h)], (128,108,80))
    for _ in range(46):
        x = rnd.uniform(2, w*.6); y = rnd.uniform(top+8, h-3)
        p.line([(x, y), (x+rnd.randint(3,8), y+rnd.randint(-1,1))], rnd.choice([(146,126,94), (206,188,144)]))
    grass = [(0, top-5), (w*.28, top-7), (w*.62, top-2), (w*.84, top+1), (w-1, top+9)]
    p.line(grass+[(q[0], q[1]+4) for q in grass[::-1]], (128,174,100), 4)
    p.line(grass, (204,230,146), 2)
    for _ in range(40):
        x = rnd.uniform(1, w-6); y = np.interp(x, [q[0] for q in grass], [q[1] for q in grass])
        p.line([(x, y+2), (x+rnd.choice([-1,0,1]), y-rnd.randint(2,5))], rnd.choice([(150,192,108), (204,230,146)]))
    D, D2, rim = (64,82,76), (48,62,60), (255,232,158)
    def person(x, g, hh, coat, scarf, long_hair):
        r = hh*.135
        for d in (-1, 1):
            p.line([(x+d*hh*.07, g-hh*.34), (x+d*hh*.085, g-2)], D2, max(3, hh*.1))
            p.line([(x+d*hh*.085-2, g-1), (x+d*hh*.085+3, g-1)], D2, 3)
        body = [(x-hh*.15, g-hh*.68), (x+hh*.15, g-hh*.68), (x+hh*.2, g-hh*.3), (x-hh*.2, g-hh*.3)]
        p.poly(body, coat)
        p.line([body[0], body[3]], rim, 1); p.line([(x, g-hh*.6), (x, g-hh*.32)], mix(coat, D2, .35))
        for d in (-1, 1):
            p.line([(x+d*hh*.15, g-hh*.65), (x+d*hh*.2, g-hh*.37)], mix(coat, D2, .2), max(2, hh*.075))
        p.ell(x, g-hh*.82, r, r*1.06, D)
        if long_hair: p.poly([(x-r, g-hh*.82), (x+r, g-hh*.82), (x+r*.8, g-hh*.62), (x-r*.8, g-hh*.62)], D)
        p.line(bez([(x-r, g-hh*.8), (x-r, g-hh*.82-r*1.1), (x+r*.2, g-hh*.82-r*1.04)]), rim, 1)
        p.rect(x-hh*.11, g-hh*.7, x+hh*.11, g-hh*.65, scarf)
    person(w*.3, top-3, ph, (104,132,112), (255,214,104), True)
    person(w*.62, top+1, ch, (214,178,100), (156,206,178), False)
    p.line([(w*.3+ph*.19, top-3-ph*.38), (w*.62-ch*.18, top+1-ch*.42)], D, 3)
    im = p.image()
    return im.resize((w*k, h*k), Image.NEAREST) if k > 1 else im
