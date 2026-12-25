"""画布和曲线：首页校园背景的基础画法。所有坐标是逻辑像素。"""
import numpy as np
from PIL import Image, ImageDraw

def mix(a, b, t): return tuple(int(round(x+(y-x)*t)) for x, y in zip(a, b))

class P:
    """w、h 是整张画布；ox、oy 是定稿坐标原点在画布里的位置（加宽版用，定稿版为 0）。"""
    def __init__(s, w, h, ox=0, oy=0):
        s.w, s.h, s.ox, s.oy = w, h, ox, oy
        s.a = np.zeros((h, w, 4), np.uint8)
        s.build = np.zeros((h, w), bool)      # 只记楼体，用来量遮挡
        s.is_build = False
    def mask(s, pts=None, ell=None, line=None, width=1):
        im = Image.new('L', (s.w, s.h), 0); d = ImageDraw.Draw(im)
        move = lambda q: [(x+s.ox, y+s.oy) for x, y in q]
        if pts is not None: pts = move(pts)
        if ell is not None: ell = (ell[0]+s.ox, ell[1]+s.oy, ell[2]+s.ox, ell[3]+s.oy)
        if line is not None: line = move(line)
        if pts is not None: d.polygon([(round(x), round(y)) for x, y in pts], fill=255)
        if ell is not None: d.ellipse([round(v) for v in ell], fill=255)
        if line is not None: d.line([(round(x), round(y)) for x, y in line], fill=255, width=max(1, round(width)), joint='curve')
        return np.array(im) > 0
    def fill(s, m, col):
        s.a[m, :3] = col; s.a[m, 3] = 255
        if s.is_build: s.build |= m
        else: s.build &= ~m
    def poly(s, pts, col): m = s.mask(pts=pts); s.fill(m, col); return m
    def rect(s, x0, y0, x1, y1, col):
        x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
        x0 += s.ox; x1 += s.ox; y0 += s.oy; y1 += s.oy
        m = np.zeros((s.h, s.w), bool)
        if x1 >= x0 and y1 >= y0: m[max(0,y0):max(0,y1+1), max(0,x0):max(0,x1+1)] = True
        s.fill(m, col); return m
    def ell(s, cx, cy, rx, ry, col): m = s.mask(ell=(cx-rx, cy-ry, cx+rx, cy+ry)); s.fill(m, col); return m
    def line(s, pts, col, width=1): m = s.mask(line=pts, width=width); s.fill(m, col); return m
    def vgrad(s, m, y0, y1, c0, c1, steps=28):
        yy = np.mgrid[0:s.h, 0:s.w][0]
        t = np.floor(np.clip((yy-y0)/max(1, y1-y0), 0, 1)*steps)/steps
        col = np.array(c0, float)+(np.array(c1, float)-np.array(c0, float))*t[..., None]
        s.a[m, :3] = col[m]; s.a[m, 3] = 255
        if s.is_build: s.build |= m
        else: s.build &= ~m
    def shade(s, x0, y0, x1, y1, amt=.34, col=(96,104,96), clip=None):
        """檐下、窗台下的柔和阴影：上浓下淡，只落在已画的东西上。"""
        x0, y0, x1, y1 = x0+s.ox, y0+s.oy, x1+s.ox, y1+s.oy
        x0, y0, x1, y1 = (int(round(v)) for v in (x0, y0, x1, y1))
        x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(s.w, x1+1), min(s.h, y1+1)
        if x1 <= x0 or y1 <= y0: return
        n = y1-y0
        t = amt*(1-np.arange(n)/n)[:, None, None]
        reg = s.a[y0:y1, x0:x1, :3].astype(float)
        out = reg+(np.array(col, float)-reg)*t
        keep = s.a[y0:y1, x0:x1, 3] > 0
        s.a[y0:y1, x0:x1, :3][keep] = out[keep].astype(np.uint8)
    def soft(s, cx, cy, rx, ry, amt=.28, col=(70,96,70)):
        """接地软影，边缘连续淡出。"""
        cx, cy = cx+s.ox, cy+s.oy
        yy, xx = np.mgrid[0:s.h, 0:s.w]
        d = ((xx-cx)/rx)**2+((yy-cy)/ry)**2
        f = np.clip(1-d, 0, 1)**1.3*amt*(s.a[..., 3] > 0)
        s.a[..., :3] = (s.a[..., :3]+(np.array(col, float)-s.a[..., :3])*f[..., None]).astype(np.uint8)
    def image(s): return Image.fromarray(s.a, 'RGBA')

def bez(p, n=24):
    out = []
    for i in range(n+1):
        t = i/n; q = list(p)
        while len(q) > 1:
            q = [(q[j][0]*(1-t)+q[j+1][0]*t, q[j][1]*(1-t)+q[j+1][1]*t) for j in range(len(q)-1)]
        out.append(q[0])
    return out
