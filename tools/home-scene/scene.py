"""远看整个校园的背景图层：八栋楼、三块场地，四季，白天。夜间由 night.py 换色。
坐标：图层按逻辑像素画；屏幕纵坐标 = 图层纵坐标*k - D*u（u 为整页滚动进度 0..1）。
建筑用“设计单位”（电脑版屏幕像素）描述：横向相对中轴，纵向相对地面、向上为负。"""
import math, random
import numpy as np
from paint import P, mix, bez
from figures import STUDENTS, figure

LAYERS = ('mtn', 'far', 'mid', 'near', 'fore')
# 天空：太阳的位置和大小是画面宽、高的比例。网页照这些数画渐变，这里只画云
DAY_LIMIT = .7
DAY_STEP = 4
GLOW_RADIUS = 40      # 定稿脚本不截断光晕；取值要盖过整张画布
SUN = dict(x=.86, y=.17, r=.038, falloff=.09, amount=.8)
SUNLIGHT = dict(spring=(255,250,214), summer=(255,250,214), autumn=(255,250,214), winter=(255,254,240))
SEASONS = ('spring', 'summer', 'autumn', 'winter')
def hexa(s): return tuple(int(s[i:i+2], 16) for i in (0, 2, 4))
# 每季：天空上下、远山、三层坡(上,下)、树(亮,中,暗) 两组、花点
PAL = dict(
 spring=dict(sky=('bfe3ee','fdf3df'), mtn=('c3dcd4','d8e8d2'),
    h=[('d3e6bc','e2ecc4'), ('c2df9c','d9eab2'), ('b2d684','d2e8a4')],
    t=[('ffe3e4','f8c4cc','dfa3b2'), ('d6eeac','aed485','86b46a')], dot=('fff6f8','ffd1dc','ffe58c'), road='f8ecc4'),
 summer=dict(sky=('a9dcf0','eef8e6'), mtn=('aed3cc','cbe5cf'),
    h=[('bfe0ae','d6eabb'), ('a6d58a','c8e6a2'), ('93cc72','bfe292')],
    t=[('c4e896','8ecb72','69a75e'), ('dcf0a0','acd476','80b060')], dot=('ffffff','ffe27a','bfe6f4'), road='f6ebc0'),
 autumn=dict(sky=('cfe4e4','fff0cc'), mtn=('ddd6b4','eee3bc'),
    h=[('ebdc9c','f4e6ae'), ('ecd07e','f5e09c'), ('e9c465','f4da88')],
    t=[('ffe88a','f6c64e','d29b3e'), ('ffd59a','f4ab5e','d08648')], dot=('fff2b0','f9b95c','fffbe6'), road='fbeec2'),
 winter=dict(sky=('c3daf0','f4f7fa'), mtn=('cbdcea','e2ebf1'),
    h=[('e0ebf2','eef4f4'), ('e8f1f6','f7f8f2'), ('eef5f8','fbf9ee')],
    t=[('ffffff','d8e8f0','acc6d8'), ('eef7f6','bcd8d4','92b6ba')], dot=('ffffff','dcecf8','ffffff'), road='ebe6d8'),
)

TRIM=(255,253,244); INKG=(104,118,112); GLASS=(128,172,188); GLASSHI=(196,226,228)

class Pen:
    """把设计单位换成图层逻辑像素。"""
    def __init__(s, p, cx, g, f): s.p, s.cx, s.g, s.f = p, cx, g, f
    def q(s, x, y): return (s.cx+x*s.f, s.g+y*s.f)
    def poly(s, pts, col): return s.p.poly([s.q(*a) for a in pts], col)
    def rect(s, x0, y0, x1, y1, col):
        a, b = s.q(x0, y0); c, d = s.q(x1, y1)
        return s.p.rect(a, b, max(a, c-1), max(b, d-1), col)
    def ell(s, x, y, rx, ry, col): a, b = s.q(x, y); return s.p.ell(a, b, rx*s.f, ry*s.f, col)
    def line(s, pts, col, w=1): return s.p.line([s.q(*a) for a in pts], col, max(1, w*s.f))
    def grad(s, m, x0, x1, stops):
        """圆柱 / 墙面的横向明暗。stops = [(起点 0..1, 颜色)]"""
        a = s.cx+x0*s.f; b = s.cx+x1*s.f
        t = (np.mgrid[0:s.p.h, 0:s.p.w][1]-s.p.ox-a)/max(1, b-a)
        for lim, col in stops: s.p.a[m & (t >= lim), :3] = col
    def win(s, x, y, w, h, frame=TRIM, arch=False):
        """远看的窗：深框、玻璃、一道斜光、窗台和影子。y 为上沿。"""
        def shape(g):
            if not arch: return [(x-w/2-g, y-g), (x+w/2+g, y-g), (x+w/2+g, y+h+g), (x-w/2-g, y+h+g)]
            r = w/2+g
            return [(x-r, y+h+g)] + [(x-r*math.cos(a), y+w/2-r*math.sin(a)) for a in np.linspace(0, math.pi, 14)] + [(x+r, y+h+g)]
        s.poly(shape(3), frame)
        m = s.poly(shape(0), GLASS)
        yy, xx = np.mgrid[0:s.p.h, 0:s.p.w]
        a, b = s.q(x, y)
        s.p.a[m & ((xx-s.p.ox-a)+(yy-s.p.oy-b) < h*s.f*.12), :3] = GLASSHI
        if w >= 16: s.line([(x, y+2), (x, y+h-1)], frame, 2)
        s.rect(x-w/2-5, y+h+3, x+w/2+5, y+h+7, frame)
        s.rect(x-w/2-3, y+h+7, x+w/2+5, y+h+10, (178,170,150))
    def box(s, x0, y0, x1, y1, face, side, depth=0, rise=.45):
        """有侧面的体块：正面在左受光，右侧面背光。"""
        s.rect(x0, y0, x1, y1, face)
        if depth:
            s.poly([(x1, y0), (x1+depth, y0-depth*rise), (x1+depth, y1-depth*rise*.4), (x1, y1)], side)
        s.line([(x0+1, y0), (x0+1, y1)], mix(face, (255,255,255), .5), 2)
    def eave(s, x0, x1, y, h, col, under):
        s.rect(x0, y, x1, y+h, col); s.line([(x0, y+1), (x1, y+1)], mix(col, (255,255,255), .55), 2)
        s.rect(x0+4, y+h, x1-4, y+h+5, under)
        a, b = s.q(x0+6, y+h+5); c, _ = s.q(x1-6, 0)
        s.p.shade(a, b, c, b+14*s.f, .3)

# ---------------- 五栋楼 ----------------
def senior(T):
    """高中部：左端细高钟楼 + 一长条平顶教学楼，屋顶一排斜置太阳能板。轮廓：高塔 + 锯齿。"""
    W, WS, BL, RED = (253,250,238), (205,208,196), (112,160,204), (236,128,96)
    T.box(-60, -130, 170, 0, W, WS, 34)
    for y in (-108, -64):
        T.rect(-52, y, 166, y+26, BL)
        for x in range(-52, 166, 24): T.rect(x, y, x+4, y+26, TRIM)
        T.rect(-56, y+26, 170, y+31, TRIM)
    T.eave(-66, 178, -144, 12, (236,238,226), WS)
    for i in range(6):
        x = -54+i*37
        T.poly([(x, -146), (x+32, -172), (x+32, -146)], (84,128,160))
        T.line([(x, -146), (x+32, -172)], (206,232,240), 4); T.line([(x+32, -172), (x+32, -146)], (150,156,150), 3)
    T.box(100, -52, 196, 0, (238,244,240), (190,200,196), 20); T.eave(94, 204, -62, 9, BL, (82,116,150))
    for x in (122, 154, 180): T.win(x, -40, 18, 30)
    # 钟楼
    T.box(-140, -268, -72, 0, W, WS, 24)
    for y in range(-176, -20, 46): T.win(-106, y, 18, 26)
    T.ell(-106, -226, 23, 23, INKG); T.ell(-106, -226, 18, 18, TRIM)
    T.line([(-106, -226), (-106, -240)], INKG, 4); T.line([(-106, -226), (-96, -221)], INKG, 4)
    T.eave(-150, -52, -280, 10, (236,238,226), WS)
    T.poly([(-150, -279), (-101, -340), (-52, -279)], BL); T.poly([(-101, -340), (-52, -279), (-80, -279)], (84,122,166))
    T.line([(-148, -281), (-101, -340)], (178,214,236), 4)
    T.line([(-101, -338), (-101, -376)], (130,136,130), 4)
    T.poly([(-99, -376), (-63, -366), (-99, -354)], RED)
    T.rect(-14, -40, 22, 0, (150,116,88)); T.eave(-22, 30, -52, 9, BL, (82,116,150))

def activity(T):
    """社团活动中心：一高一矮两座青色塔楼，中间一道拱形长廊桥，桥下镂空。"""
    C1, C2, C3, W = (146,206,204), (104,170,174), (188,230,224), (253,248,232)
    # 长廊桥（先画，两端插进塔身）
    top = bez([(-80, -128), (10, -176), (100, -120)], 30); bot = bez([(100, -86), (10, -134), (-80, -94)], 30)
    T.poly(top+bot, W); T.line(top, C2, 9)
    T.line([(x, y+2) for x, y in top], C3, 3); T.line(bot, (196,188,162), 5)
    for x, y in top[3:-2:3]: T.rect(x-6, y+12, x+6, y+30, GLASS)
    T.line(bez([(-62, 0), (10, -150), (86, 0)], 30), (214,208,184), 9)
    for x0, x1, h in ((-140, -66, 222), (80, 142, 164)):
        m = T.rect(x0, -h, x1, 0, W)
        T.grad(m, x0, x1, ((0, (255,252,240)), (.3, W), (.66, (226,222,200)), (.86, (204,202,182))))
        for y in range(-h+22, -36, 40): T.win((x0+x1)/2-6, y, 22, 22, arch=True)
        T.eave(x0-10, x1+10, -h-10, 10, C2, (84,138,142))
        mx = (x0+x1)/2
        roof = bez([(x0-12, -h-10), (mx-6, -h-30), (mx, -h-78)], 16)+bez([(mx, -h-78), (mx+6, -h-30), (x1+12, -h-10)], 16)
        T.poly(roof, C1); T.poly(bez([(mx, -h-78), (mx+6, -h-30), (x1+12, -h-10)], 16)+[(mx+8, -h-10)], C2)
        T.line(roof[:17], C3, 4); T.ell(mx, -h-82, 6, 6, (255,214,104))
        T.rect(mx-13, -34, mx+13, 0, (150,116,88))

def library(T):
    """图书馆：层层收小的圆形书塔，每层一圈绿檐，顶上小圆亭。轮廓：蜂巢状叠层。"""
    W, G, GD, GL = (252,244,214), (150,196,128), (104,154,100), (196,228,164)
    tiers = ((128, 0, 92, 0), (106, -100, 76, 8), (84, -184, 68, -6), (60, -260, 58, 5))
    for i, (r, base, h, off) in enumerate(tiers):
        m = T.rect(off-r, base-h, off+r, base, W)
        T.grad(m, off-r, off+r, ((0, (240,228,190)), (.1, W), (.24, (255,251,230)), (.46, W), (.68, (232,216,172)), (.86, (206,188,146))))
        n = (6, 5, 4, 3)[i]
        for j in range(n):
            a = (j-(n-1)/2)/n*2.5
            T.win(off+r*math.sin(a)*.93, base-h*.74, 22*max(.45, math.cos(a)), h*.46, arch=True)
        ey, er = base-h-8, r+24
        lip = bez([(off-er, ey-2), (off, ey+22), (off+er, ey-2)], 24)
        cap = bez([(off+er, ey-2), (off+r*.5, ey-22), (off, ey-22), (off-r*.5, ey-22), (off-er, ey-2)], 30)
        T.poly(lip+cap, G)
        T.grad(T.p.mask(pts=[T.q(*a) for a in lip+cap]), off-er, off+er, ((0, GL), (.24, G), (.68, GD)))
        roofm = T.p.mask(pts=[T.q(*a) for a in lip+cap])
        ribs = np.zeros_like(roofm)
        for j in range(-4, 5):
            x = off+j*er/5
            ribs |= T.p.mask(line=[T.q(off+(x-off)*.55, ey-20), T.q(x, ey+20)], width=max(1, 2*T.f))
        T.p.a[ribs & roofm, :3] = (112,160,108)
        T.line(lip, (86,132,86), 5); T.line(cap, GL, 4)
    T.rect(-22, -372, 30, -346, W)
    for x in (-12, 4, 20): T.rect(x-4, -368, x+4, -350, GLASS)
    dome = [(4-36*math.cos(a), -372-34*math.sin(a)) for a in np.linspace(0, math.pi, 24)]
    T.poly(dome, (255,214,104)); T.line(dome[:10], (255,240,176), 5); T.line(dome[14:], (220,166,70), 5)
    T.line([(4, -404), (4, -428)], (150,140,110), 4); T.ell(4, -430, 6, 6, (255,214,104))
    T.ell(0, -30, 26, 26, TRIM); T.rect(-26, -30, 26, 0, TRIM); T.ell(0, -28, 19, 19, (146,112,84)); T.rect(-19, -28, 19, 0, (146,112,84))

def theatre(T):
    """剧院：一大一小两个玻璃穹顶坐在拱廊上。轮廓：两个气泡。"""
    W, WS, GL, GS, GH = (253,246,224), (222,210,180), (170,218,222), (122,180,194), (222,246,242)
    def dome(cx, base, rx, ry):
        pts = [(cx-rx*math.cos(a), base-ry*math.sin(a)) for a in np.linspace(0, math.pi, 48)]
        m = T.poly(pts, GL)
        T.grad(m, cx-rx, cx+rx, ((0, GH), (.2, GL), (.68, GS)))
        for fx in (-.78, -.46, 0, .46, .78):
            T.line([(cx+fx*rx*math.sin(a), base-ry*math.cos(a)) for a in np.linspace(0, math.pi/2, 20)], TRIM, 3)
        for fy in (.34, .68):
            r = rx*math.sqrt(1-fy*fy)
            T.line(bez([(cx-r, base-ry*fy), (cx, base-ry*fy+16), (cx+r, base-ry*fy)], 20), TRIM, 3)
        T.line(pts, TRIM, 6)
        T.ell(cx, base-ry-6, 13, 8, (255,214,104)); T.line([(cx, base-ry-10), (cx, base-ry-30)], (150,140,110), 4)
    T.box(-190, -92, 92, 0, W, WS, 0)
    dome(-52, -104, 126, 140)
    T.eave(-198, 100, -108, 14, (244,190,138), (198,140,104))
    T.box(70, -64, 196, 0, W, WS, 18)
    dome(132, -76, 60, 64)
    T.eave(64, 206, -78, 11, (244,190,138), (198,140,104))
    for x, w, h, n in ((-180, 36, 64, 6), (80, 26, 42, 3)):
        for i in range(n):
            c = x+i*(w+9 if n == 6 else w+11)+w/2
            T.ell(c, -h+w/2, w/2, w/2, (132,128,120)); T.rect(c-w/2, -h+w/2, c+w/2, 0, (132,128,120))
            T.ell(c+3, -h+w/2+4, w/2-5, w/2-5, (168,190,188)); T.rect(c-w/2+8, -h+w/2+4, c+w/2-2, 0, (168,190,188))

def primary(T):
    """小学部：两片高低不同的陡坡大屋顶 + 尖帽圆塔 + 二楼盘下来的长滑梯。"""
    W, WS, Y, YS, YL, MI, MIS = (255,244,208), (226,204,156), (255,200,84), (226,158,60), (255,230,150), (128,208,184), (82,160,142)
    def gable(x0, x1, eave, px, peak, wall_top):
        T.poly([(x0+18, 0), (x0+18, eave), (px, peak+22), (x1-18, eave), (x1-18, 0)], W)
        left = bez([(x0-16, eave+14), (x0+(px-x0)*.6, eave-(eave-peak)*.28), (px, peak)], 20)
        right = bez([(px, peak), (x1-(x1-px)*.6, eave-(eave-peak)*.28), (x1+16, eave+14)], 20)
        thick = lambda pts, d: pts+[(x, y+d) for x, y in pts[::-1]]
        T.poly(thick(left, 26), Y); T.poly(thick(right, 26), YS)
        for pts in (left, right):
            for x, y in pts[2:-2:2]: T.line([(x, y+8), (x, y+20)], (196,138,70), 2)
        T.line(left, YL, 6); T.line([(x, y+27) for x, y in left], (176,120,60), 5); T.line([(x, y+27) for x, y in right], (156,100,52), 5)
    gable(-40, 190, -118, 92, -250, -118)
    T.win(92, -176, 46, 40, arch=True)
    for x in (30, 156): T.win(x, -88, 30, 40)
    gable(-196, 6, -156, -104, -330, -156)
    T.ell(-104, -224, 25, 25, TRIM); T.ell(-104, -224, 18, 18, GLASS)
    T.line([(-104, -242), (-104, -206)], TRIM, 4); T.line([(-122, -224), (-86, -224)], TRIM, 4)
    for x in (-146, -66): T.win(x, -134, 32, 40, arch=True); T.win(x, -64, 32, 38)
    # 圆塔
    m = T.rect(190, -238, 282, 0, W)
    T.grad(m, 190, 282, ((0, (246,232,190)), (.14, (255,251,230)), (.4, W), (.68, WS), (.86, (204,180,134))))
    for x, y in ((218, -204), (250, -148), (218, -92)): T.win(x, y, 26, 30, arch=True)
    T.eave(178, 294, -250, 12, MI, MIS)
    hat = bez([(174, -250), (226, -282), (236, -384)], 20)+bez([(236, -384), (246, -282), (298, -250)], 20)
    T.poly(hat, (244,152,110)); T.line(hat[:21], (255,200,160), 6)
    T.line([(236, -384), (236, -416)], (150,140,110), 4); T.poly([(238, -416), (274, -405), (238, -394)], MI)
    # 门与门廊
    T.ell(92, -44, 34, 34, TRIM); T.rect(58, -44, 126, 0, TRIM); T.ell(92, -42, 27, 27, (150,112,82)); T.rect(65, -42, 119, 0, (150,112,82))
    T.line([(92, -66), (92, -2)], (112,82,62), 4)
    # 滑梯：左屋二楼盘到草地
    sl = bez([(-176, -112), (-262, -108), (-270, -56), (-196, -50)], 30)+bez([(-196, -50), (-134, -44), (-160, -4), (-262, -4)], 30)
    T.line([(-236, -86), (-236, 0)], (180,172,146), 9)
    T.line([(x, y+9) for x, y in sl], MIS, 24); T.line(sl, MI, 20); T.line([(x, y-9) for x, y in sl], (200,242,224), 6)


# ---------------- v4：细节 ----------------
def plinth(T, x0, x1, col=(214,196,166), h=10):
    """石基：错缝的石块。"""
    T.rect(x0, -h, x1, 0, col); T.line([(x0, -h), (x1, -h)], mix(col, (255,255,255), .55), 2)
    for i, x in enumerate(range(int(x0)+8, int(x1)-6, 17)):
        T.line([(x, -h+2 if i % 2 else -h/2), (x, -h/2 if i % 2 else -1)], mix(col, (120,100,80), .35), 2)
def steps(T, x, w):
    for i, col in enumerate(((236,226,204), (218,206,182), (200,188,166))):
        T.rect(x-w/2-i*7, i*5, x+w/2+i*7, i*5+5, col)
def beds(T, xs):
    for x in xs:
        T.rect(x-16, -9, x+16, 1, (186,138,104))
        for i, c in enumerate(((255,190,196), (255,224,120), (255,255,244), (206,180,240))):
            T.ell(x-11+i*7.4, -12-(i % 2)*3, 4.5, 4.5, (132,176,96)); T.ell(x-11+i*7.4, -15-(i % 2)*3, 2.8, 2.8, c)
def tiles(T, a, b, n, col, d=26):
    """坡屋顶上的瓦缝：沿檐线顺坡排短线。"""
    for i in range(1, n):
        t = i/n; x = a[0]+(b[0]-a[0])*t; y = a[1]+(b[1]-a[1])*t
        T.line([(x, y+7), (x, y+d-6)], col, 2)

def junior(T):
    """初中部：两端橙色圆拱顶的翼楼，中间低一层、开着一个能看穿的大门洞。轮廓：两个拱包夹一道桥。"""
    W, WS, O, OS, OL = (255,246,226), (230,208,176), (255,170,88), (226,130,62), (255,208,140)
    gate = [(-44, 0)] + [(-44*math.cos(a), -46-38*math.sin(a)) for a in np.linspace(0, math.pi, 24)] + [(44, 0)]
    T.poly([(-108, 0), (-108, -118), (108, -118), (108, 0), (44, 0)] + gate[::-1][1:-1] + [(-44, 0)], W)
    T.line(gate[1:-1], O, 9)
    for x in range(-90, 100, 36): T.win(x, -112, 18, 22)
    for x in (-82, 82): T.win(x, -62, 28, 34)
    T.eave(-112, 112, -132, 13, O, OS)
    for i in range(-96, 104, 16): T.line([(i, -131), (i, -122)], OS, 2)
    for sx in (-1, 1):
        x0, x1 = sx*172-64, sx*172+64
        m = T.rect(x0, -156, x1, 0, W)
        T.grad(m, x0, x1, ((0, (255,251,234)), (.18, W), (.8, WS)))
        roof = [(x0-12+(x1-x0+24)*(1-math.cos(a))/2, -158-66*math.sin(a)) for a in np.linspace(0, math.pi, 32)]
        T.poly(roof, O); T.poly(roof[20:]+[(sx*172+18, -158)], OS); T.line(roof[:18], OL, 6)
        for k in (.28, .52, .76):
            T.line([(sx*172+(x-sx*172)*k, -158+(y+158)*1.0) for x, y in roof], OS, 2)
        T.eave(x0-14, x1+14, -166, 10, TRIM, WS)
        T.ell(sx*172, -190, 17, 17, TRIM); T.ell(sx*172, -190, 12, 12, GLASS); T.line([(sx*172, -202), (sx*172, -178)], TRIM, 3)
        T.line([(sx*172, -224), (sx*172, -250)], (150,140,110), 4); T.ell(sx*172, -252, 6, 6, (255,214,104))
        for y in (-140, -90, -44):
            for dx in (-30, 30): T.win(sx*172+dx, y, 24, 28, arch=(y == -140))
        T.rect(x0, -100, x1, -95, OL)
        plinth(T, x0-4, x1+4)
    plinth(T, -108, -52); plinth(T, 52, 108)
    beds(T, (-84, 84))

def dorm(T):
    """宿舍楼：三栋窄长的紫顶楼阶梯状排开，层层阳台，屋顶有太阳能热水罐。轮廓：三级台阶加圆罐。"""
    W, WS, V, VS, VL = (253,246,232), (214,204,202), (186,164,226), (142,120,188), (220,204,246)
    for i, (x0, h) in enumerate(((-156, 232), (-50, 184), (56, 136))):
        x1 = x0+92
        T.box(x0, -h, x1, 0, W, WS, 16)
        for y in range(-h+18, -26, 44):
            for x in (x0+24, x0+66): T.win(x, y, 20, 24)
            T.rect(x0+4, y+30, x1-4, y+36, VL)
            for x in range(x0+8, x1-4, 10): T.line([(x, y+22), (x, y+31)], (150,140,160), 2)
            T.line([(x0+6, y+22), (x1-6, y+22)], (150,140,160), 2)
            c = ((255,170,150), (150,206,190), (255,214,120))[(i+y//44) % 3]
            T.rect(x0+16+(y % 3)*9, y+22, x0+34+(y % 3)*9, y+30, c)
        T.eave(x0-9, x1+12, -h-14, 14, V, VS)
        T.line([(x0-6, -h-12), (x1+10, -h-12)], VL, 4)
        x = x0+46
        T.rect(x-30, -h-17, x+30, -h-13, (130,136,140))
        for dx in (-24, 24): T.line([(x+dx, -h-14), (x+dx, -h-40)], (130,136,140), 4)
        T.poly([(x-22, -h-16), (x+22, -h-16), (x+18, -h-32), (x-18, -h-32)], (90,128,166))
        T.line([(x-19, -h-24), (x+19, -h-24)], (200,228,240), 2)
        T.line([(x, -h-31), (x, -h-17)], (200,228,240), 2)
        T.rect(x-24, -h-44, x+24, -h-32, (236,240,240)); T.ell(x-24, -h-38, 4, 6, (236,240,240)); T.ell(x+24, -h-38, 4, 6, (188,198,204))
        T.rect(x0+34, -30, x0+58, 0, (150,116,88)); T.eave(x0+28, x0+64, -40, 8, V, VS)
    plinth(T, -160, 152)

def shop(T):
    """小卖部：一顶很大的红色四角尖顶压着小屋，条纹雨棚，门口摆着箱子。"""
    R, RS, RL, W = (242,128,104), (206,96,84), (255,174,146), (255,244,214)
    T.box(-74, -86, 74, 0, W, (226,208,170), 18)
    T.rect(-56, -70, 40, -30, (120,104,92))
    for x in range(-48, 40, 18):
        for y, c in ((-60, (255,214,104)), (-42, (150,206,190))): T.rect(x, y, x+10, y+10, c)
    T.rect(-64, -30, 48, -22, (206,166,120))
    T.rect(48, -62, 68, 0, (150,116,88))
    for i in range(8):
        x = -82+i*19
        col = R if i % 2 == 0 else TRIM
        T.poly([(x, -90), (x+19, -90), (x+22, -70), (x-3, -70)], col); T.ell(x+9.5, -70, 12, 7, col)
    roof = [(-106, -88)] + bez([(-106, -88), (-40, -108), (0, -186)], 16) + bez([(0, -186), (40, -108), (106, -88)], 16)
    T.poly(roof, R); T.poly(bez([(0, -186), (40, -108), (106, -88)], 16)+[(12, -92)], RS); T.line(roof[1:17], RL, 6)
    roofm = T.p.mask(pts=[T.q(*a) for a in roof])
    for i in range(1, 6): T.p.a[T.p.mask(line=[T.q(-106+i*35, -90), T.q(0, -184)], width=max(1, 2*T.f)) & roofm, :3] = RS
    T.eave(-110, 110, -96, 8, TRIM, (206,180,150))
    T.ell(0, -190, 8, 8, (255,214,104))
    for x, y, c in ((-102, -22, (214,170,110)), (-78, -18, (190,146,96)), (-92, -42, (226,188,128))):
        T.rect(x-11, y, x+11, y+20, c); T.line([(x-9, y+9), (x+9, y+9)], (140,104,72), 2)

# ---------------- v5：三块场地，同一套俯视投影 ----------------
# 场地坐标 X 向右、Z 向远处、Y 向上（设计单位）。三块场地共用俯角和消失点：远处收窄、纵向压扁。
SIN, COS, FOC = .58, .815, 2600.0
class Iso:
    def __init__(v, T): v.T, v.off = T, T.off
    def pt(v, X, Z, Y=0):
        k = FOC/(FOC+Z)
        return ((v.off+X)*k-v.off, -(Z*SIN+Y*COS)*k)
    def poly(v, pts, col): return v.T.poly([v.pt(*a) for a in pts], col)
    def line(v, pts, col, w=1): return v.T.line([v.pt(*a) for a in pts], col, w)
    def quad(v, x0, x1, z0, z1, col, y=0): return v.poly([(x0,z0,y),(x1,z0,y),(x1,z1,y),(x0,z1,y)], col)
    def ring(v, r, y=0, x=0, z=0, n=48): return [(x+r*math.cos(a), z+r*math.sin(a), y) for a in np.linspace(0, 2*math.pi, n)]
    def box(v, x0, x1, z0, z1, y0, y1, top, front, side):
        if v.off+x0 > 0: v.poly([(x0,z0,y0),(x0,z1,y0),(x0,z1,y1),(x0,z0,y1)], side)
        elif v.off+x1 < 0: v.poly([(x1,z0,y0),(x1,z1,y0),(x1,z1,y1),(x1,z0,y1)], side)
        v.poly([(x0,z0,y0),(x1,z0,y0),(x1,z0,y1),(x0,z0,y1)], front)
        v.quad(x0, x1, z0, z1, top, y1)
    def pad(v, hx, hz, top, x1=None):
        """山坡上的一级平台：台面 + 朝下坡一侧的土坎。"""
        x1 = hx if x1 is None else x1
        v.quad(-hx, x1, -hz, hz, (176,150,108), -16)
        v.poly([(-hx,-hz,0),(x1,-hz,0),(x1,-hz,-16),(-hx,-hz,-16)], (196,168,122))
        for x in range(int(-hx)+12, int(x1)-6, 26): v.line([(x,-hz,-4),(x+9,-hz,-12)], (164,138,100), 2)
        v.quad(-hx, x1, -hz, hz, top)
        v.line([(-hx,-hz,0),(-hx,hz,0),(x1,hz,0),(x1,-hz,0),(-hx,-hz,0)], mix(top,(255,255,255),.55), 2)

def plaza(T):
    """广场：圆形石铺地，喷水池、两盏灯、四张长椅和一块立着的展板。"""
    v = Iso(T); S0, S1 = (250,240,208), (222,206,164)
    v.pad(106, 104, (196,220,146))
    v.poly(v.ring(96), (196,184,142)); v.poly(v.ring(90), S0)
    for r in (70, 48): v.line(v.ring(r), S1, 2)
    for a in np.linspace(0, 2*math.pi, 13)[:-1]:
        v.line([(24*math.cos(a), 24*math.sin(a), 0), (89*math.cos(a), 89*math.sin(a), 0)], S1, 2)
    # 展板（远端）：两根立柱、有厚度的板、伸出的小顶
    for x in (-28, 28): v.box(x-3, x+3, 72, 78, 0, 24, (170,140,110), (140,108,84), (112,86,68))
    v.box(-38, 38, 70, 78, 22, 54, (214,170,128), (176,128,92), (140,100,74))
    v.quad(-33, 33, 69.5, 69.5, TRIM)
    v.poly([(-33,70,26),(33,70,26),(33,70,50),(-33,70,50)], TRIM)
    for x, c in ((-27,(255,214,120)), (-8,(150,206,190)), (11,(255,170,150))):
        v.poly([(x,69,30),(x+15,69,30),(x+15,69,46),(x,69,46)], c)
    v.box(-44, 44, 66, 82, 54, 59, (255,190,130), (226,140,92), (200,120,80))
    def bench(x, z, back):
        for dx in (-13, 13): v.line([(x+dx,z,0),(x+dx,z,9)], (110,100,96), 3)
        if back > 0: v.box(x-18, x+18, z+5, z+8, 11, 23, (232,184,138), (204,150,108), (166,118,84))
        v.box(x-18, x+18, z-6, z+6, 8, 12, (232,184,138), (188,134,96), (156,110,80))
        if back < 0: v.box(x-18, x+18, z-8, z-5, 11, 20, (232,184,138), (204,150,108), (166,118,84))
    def lamp(x, z):
        v.poly(v.ring(8, 0, x, z, 20), (150,150,136))
        v.line([(x,z,0),(x,z,58)], (96,110,112), 4)
        v.box(x-7, x+7, z-6, z+6, 56, 70, (255,240,170), (255,222,120), (230,190,96))
        v.box(x-10, x+10, z-9, z+9, 70, 74, (130,144,146), (96,110,112), (80,92,96))
    bench(-46, 44, 1); bench(46, 44, 1)
    lamp(-84, 8); lamp(84, 8)
    v.poly(v.ring(24), (168,160,140)); v.poly(v.ring(23, 8), (232,230,222)); v.poly(v.ring(17, 8), (150,206,226))
    v.box(-4, 4, -4, 4, 8, 28, (240,238,230), (214,210,200), (186,184,176))
    v.poly(v.ring(10, 28, n=24), (232,230,222)); v.poly(v.ring(7, 29, n=24), (170,218,232))
    bench(-52, -46, -1); bench(52, -46, -1)

def track(T):
    """操场：跑道长边朝里延伸，两端各一个球门，看台沿右侧长边摆。"""
    v = Iso(T); RD, G, G2, W = (236,142,112), (170,212,128), (186,222,142), (250,255,240)
    def stad(rx, rz):
        r = rx; st = rz-rx
        return [(r*math.cos(a), st+r*math.sin(a), 0) for a in np.linspace(0, math.pi, 30)] + \
               [(r*math.cos(a), -st+r*math.sin(a), 0) for a in np.linspace(math.pi, 2*math.pi, 30)]
    v.pad(108, 176, (196,220,146), x1=160)
    def oval(d, col): v.poly(stad(96-d, 164-d), col)
    oval(-3, (182,104,84)); oval(0, RD)
    for k in (7, 15): oval(k, (255,240,226)); oval(k+2, RD)
    oval(24, G)
    for z in range(-84, 85, 42): v.quad(-66, 66, z, z+20, G2)
    v.line([(-72,0,0),(72,0,0)], W, 2); v.line(v.ring(20), W, 2)
    def goal(z, d):
        net, post = (214,228,226), (255,255,255)
        back = z+d*16
        for x in range(-26, 27, 9): v.line([(x,back,0),(x,back,24),(x,z,32)], net, 1)
        for y in (8, 16, 24): v.line([(-26,back,y),(26,back,y)], net, 1)
        for x in (-26, 26): v.line([(x,z,0),(x,back,0),(x,back,24),(x,z,32)], net, 2)
        v.line([(-26,z,0),(-26,z,32),(26,z,32),(26,z,0)], post, 4)
    goal(100, 1); goal(-100, -1)
    for i in range(3):
        x0 = 104+i*17
        v.box(x0, x0+17, -92, 92, 0, 11+i*11, (255,236,204), (222,188,146), (206,164,124))
        for z in range(-76, 90, 22): v.line([(x0+2,z,11+i*11),(x0+15,z,11+i*11)], (232,150,116) if i % 2 else (120,170,200), 4)
    for z in (-92, 0, 92): v.line([(154,z,33),(154,z,54)], (150,120,100), 3)
    v.line([(154,-92,54),(154,92,54)], (150,120,100), 3)

def court(T):
    """篮球场：场地两端各一个篮架，远端和两条长边围铁丝网。"""
    v = Iso(T); O, L, F = (246,164,92), (255,242,220), (96,132,124)
    v.pad(86, 140, (196,220,146))
    v.quad(-72, 72, -128, 128, (204,118,72)); v.quad(-66, 66, -120, 120, O)
    v.line([(-58,-110,0),(58,-110,0),(58,110,0),(-58,110,0),(-58,-110,0)], L, 3)
    v.line([(-58,0,0),(58,0,0)], L, 3); v.line(v.ring(20), L, 3)
    for d in (-1, 1):
        v.line([(-22,d*110,0),(-22,d*68,0),(22,d*68,0),(22,d*110,0)], L, 3)
        v.line([(50*math.cos(a), d*(110-64*math.sin(a)), 0) for a in np.linspace(0, math.pi, 24)], L, 2)
    def fence(a, b, n):
        P0 = lambda t, y: (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, y)
        for i in range(n+1): v.line([P0(i/n,0), P0(i/n,34)], F, 2)
        for y in (18, 34): v.line([P0(0,y), P0(1,y)], F, 2)
        for i in range(n): v.line([P0(i/n,0), P0((i+1)/n,34)], (150,178,170), 1)
    fence((-78,134), (78,134), 8); fence((-78,-118), (-78,134), 11); fence((78,-118), (78,134), 11)
    def hoop(z, d):
        v.line([(0,z+d*13,0),(0,z+d*13,56),(0,z,56)], (110,120,128), 5)
        rim = v.ring(9, 46, 0, z-d*11, 24)
        def draw_rim():
            v.line(rim, (232,108,80), 3)
            for x in (-6, 0, 6): v.line([(x,z-d*11,45),(x*.5,z-d*11,32)], (255,255,255), 1)
        if d < 0: draw_rim()
        v.box(-20, 20, z-2, z+2, 42, 68, (230,236,236), (255,255,255) if d > 0 else (190,204,208), (160,176,180))
        if d > 0:
            v.line([(-8,z-2,46),(-8,z-2,58),(8,z-2,58),(8,z-2,46),(-8,z-2,46)], (242,128,104), 2)
            draw_rim()
    hoop(108, 1)
    v.poly(v.ring(7, 7, -26, -18, 20), (214,108,56))
    hoop(-108, -1)

# 原有五栋楼补细节
_senior, _activity, _library, _theatre, _primary = senior, activity, library, theatre, primary
def senior(T):
    _senior(T)
    for x in (-60, 98): T.line([(x+3, -128), (x+3, -4)], (170,176,170), 3)
    for x in (-132, -82): T.rect(x-4, -262, x+4, -4, (226,230,220))
    for y in (-190, -96): T.rect(-144, y, -68, y+5, (230,232,222))
    T.rect(163, -164, 176, -144, (214,220,214)); T.ell(170, -154, 5, 5, (120,130,130))
    T.ell(-106, -226, 23, 23, INKG); T.ell(-106, -226, 18, 18, TRIM)
    T.line([(-106, -226), (-106, -240)], INKG, 4); T.line([(-106, -226), (-96, -221)], INKG, 4)
    plinth(T, -144, -68); plinth(T, -62, -18); plinth(T, 26, 198); steps(T, 4, 40); beds(T, (60, 150))
def activity(T):
    _activity(T)
    for x0, x1, h in ((-140, -66, 222), (80, 142, 164)):
        for y in range(-h+54, -30, 40): T.rect(x0, y-4, x1, y, (206,232,224))
        plinth(T, x0-4, x1+4, (198,214,204)); steps(T, (x0+x1)/2, 30)
    beds(T, (-28, 40))
def library(T):
    _library(T)
    plinth(T, -132, 132); steps(T, 0, 56); beds(T, (-84, 84))
def theatre(T):
    _theatre(T)
    for x0, x1 in ((-188, 92), (70, 196)):
        y = -92 if x0 < 0 else -64
        for x in range(x0+8, x1-4, 14): T.rect(x, y+2, x+5, y+7, (214,194,160))
    plinth(T, -194, 100, h=8); plinth(T, 96, 202, h=8); steps(T, -44, 250)
    for x in (-184, -86, 12): T.line([(x, -84), (x, -100)], (150,140,110), 3); T.poly([(x, -100), (x+16, -94), (x, -88)], (244,152,110))
def primary(T):
    _primary(T)
    # 烟囱立在左屋右坡上，底边沿屋面斜切
    slope = bez([(-104, -330), (-104+(22+104)*.4, -330+188*.72), (22, -142)], 80)
    yy = lambda x: float(np.interp(x, [a for a, _ in slope], [b for _, b in slope]))
    T.poly([(-40, -266), (-14, -266), (-14, yy(-14)+4), (-40, yy(-40)+4)], (222,140,108))
    T.poly([(-23, -266), (-14, -266), (-14, yy(-14)+4), (-23, yy(-23)+4)], (198,116,92))
    T.rect(-44, -276, -10, -266, (188,106,86))
    T.line([(-42, yy(-42)+3), (-12, yy(-12)+3)], (156,100,52), 3)
    for x, y in ((30, -44), (156, -44), (-146, -20), (-66, -20), (92, -126)):
        T.rect(x-20, y-2, x+20, y+5, (186,138,104))
        for i, c in enumerate(((255,170,180), (255,255,244), (255,190,110), (255,170,180))): T.ell(x-13+i*9, y-5, 4, 4, c)
    plinth(T, -180, -12); plinth(T, -24, 56); plinth(T, 128, 284); steps(T, 92, 70)

# ---------------- 地形与植物 ----------------
def snowcap(p, mask, n):
    """冬天：楼体每一列朝天的边上盖 n 像素雪。"""
    up = np.zeros_like(mask); up[1:] = mask[:-1]
    top = mask & ~up
    for i in range(n):
        m = np.zeros_like(mask); m[i:] = top[:p.h-i]; m &= mask
        p.a[m, :3] = (255,255,255) if i < n-1 else (208,226,240)

def tree(p, x, base, h, rnd, col, kind=0):
    lit, mid, dk = col
    p.line([(x, base), (x, base-h*.45)], (170,140,108), max(1, h*.07))
    if kind:                                   # 松树：三层尖塔
        for i, (w, y) in enumerate(((.34, .2), (.28, .44), (.2, .68))):
            top = base-h*(y+.34)
            p.poly([(x-h*w, base-h*y), (x, top), (x+h*w, base-h*y)], mid)
            p.poly([(x, top), (x+h*w, base-h*y), (x+h*w*.2, base-h*y)], dk)
            p.line([(x-h*w, base-h*y), (x, top)], lit, max(1, h*.035))
        return
    blobs = [(-.18,.55,.2), (.18,.55,.19), (0,.66,.27), (-.08,.82,.17), (.12,.78,.16)]
    for dx, dy, r in blobs: p.ell(x+dx*h+h*.03, base-dy*h+h*.04, r*h, r*h*.9, dk)
    for dx, dy, r in blobs: p.ell(x+dx*h, base-dy*h, r*h*.92, r*h*.84, mid)
    for dx, dy, r in blobs: p.ell(x+dx*h-r*h*.25, base-dy*h-r*h*.3, r*h*.45, r*h*.36, lit)
    for _ in range(int(h*.5)):
        a = rnd.uniform(0, 6.28); q = rnd.uniform(0, .34)*h
        px, py = x+math.cos(a)*q, base-h*.66+math.sin(a)*q*.8
        p.rect(px, py, px+1, py, lit if a > 2.5 else dk)

def hill(p, fn, c0, c1, depth, rim=True):
    """山坡铺到画布两边；渐变仍按定稿范围算。返回定稿范围内的坡顶。"""
    W, H = p.w-2*p.ox, p.h-p.oy
    ys = [fn(x) for x in range(W)]
    ext = [(x, fn(x)) for x in range(-p.ox, W+p.ox)]
    m = p.mask(pts=ext+[(W+p.ox, H), (-p.ox, H)])
    p.vgrad(m, min(ys)+p.oy, min(ys)+depth+p.oy, c0, c1, 36)
    if rim: p.line(ext, mix(c0, (255,255,255), .5), 2)
    return ys

def curve(pts, f):
    """按设计单位给出的控制点连成平滑的坡顶线。"""
    xs = [a*f for a, _ in pts]; ys = [b*f for _, b in pts]
    def fn(x):
        i = max(0, min(len(xs)-2, int(np.searchsorted(xs, x))-1))
        t = max(0, min(1, (x-xs[i])/(xs[i+1]-xs[i]))); t = t*t*(3-2*t)
        return ys[i]+(ys[i+1]-ys[i])*t+1.6*math.sin(x/13)
    return fn

def student(p, i, x, g, h):
    figure(p, STUDENTS[i], x, g, h)

# ---------------- 版面 ----------------
# k 放大倍数；f 设计单位→逻辑像素；D 整页滚动中该层上移的屏幕像素
# 楼的位置 (屏幕 x, u=0 时地面屏幕 y, 缩放)
CFG = {
 'desktop': dict(k=2, VW=1440, VH=900, D=dict(mtn=50, far=120, mid=205, near=430, fore=700),
    senior=(262, 478, .78), activity=(716, 500, .74), dorm=(1064, 486, .74),
    theatre=(372, 738, .98), library=(1306, 708, .98), junior=(650, 668, .74),
    primary=(972, 1035, 1.22),
    shop=(370, 1350, .95), court=(122, 1262, .92), plaza=(1322, 1262, .96), track=(1262, 1452, 1.0)),
 'phone': dict(k=1, VW=390, VH=844, D=dict(mtn=40, far=110, mid=200, near=420, fore=520),
    senior=(98, 428, .46), activity=(258, 456, .42), dorm=(352, 432, .36),
    theatre=(96, 640, .48), library=(330, 628, .46), junior=(222, 610, .34),
    primary=(206, 912, .6),
    shop=(152, 1088, .5), plaza=(300, 1094, .5), court=(70, 1188, .54), track=(232, 1296, .6)),
}
CREST = dict(   # (屏幕 x, u=0 时屏幕 y)
 desktop=dict(
    far=[(0,455),(140,462),(400,475),(590,540),(760,505),(1040,490),(1230,440),(1440,480)],
    mid=[(0,705),(200,740),(470,730),(650,668),(860,600),(990,590),(1100,690),(1220,705),(1440,690)],
    near=[(0,1000),(250,1045),(520,985),(700,1030),(1180,1040),(1330,960),(1440,990)],
    fore=[(0,1160),(205,1172),(320,1270),(520,1286),(760,1336),(960,1292),(1150,1270),(1230,1190),(1440,1180)]),
 phone=dict(
    far=[(0,420),(100,426),(200,490),(300,440),(390,436)],
    mid=[(0,636),(110,642),(222,608),(260,598),(320,630),(390,622)],
    near=[(0,882),(90,866),(130,916),(300,914),(390,870)],
    fore=[(0,1100),(130,1085),(230,1080),(270,1045),(390,1040)]),
)
GROUNDS = ('plaza', 'track', 'court')       # 平铺的场地：不做楼影、不通小路

BUILDINGS = {f.__name__: f for f in (senior, activity, library, theatre, primary, junior, dorm, shop, plaza, track, court)}

# 加宽版把四条坡顶线向两侧续出去
EXTEND = dict(
    far=([(-200,448),(-90,424)], [(1530,452),(1660,470)]),
    mid=([(-200,702),(-100,668)], [(1540,718),(1660,688)]),
    near=([(-200,1008),(-90,964)], [(1540,1022),(1660,980)]),
    fore=([(-200,1178),(-90,1136)], [(1540,1158),(1660,1196)]),
)

def side_trees(p, W, crest, th, col, haze, fade, seed):
    """两侧坡后树丛，离定稿边缘留一点距离，避免压进中间。"""
    r2 = random.Random(seed)
    for a, b in ((-p.ox-6, -th*.6), (W+th*.6, W+p.ox+8)):
        x = a
        while x < b:
            tc = tuple(fade(v, haze) for v in col[r2.random() < .7])
            tree(p, x, crest(x)+th*.3, th*r2.uniform(.6, 1.2), r2, tc, r2.random() < .35)
            x += th*r2.uniform(.5, 1.2)
def side_detail(p, W, H, VH, crest, th, col, haze, fade, pal, season, li, seed):
    """两侧的草丛、花点和散树。"""
    r2 = random.Random(seed+1)
    for a, b in ((-p.ox, -2), (W+2, W+p.ox)):
        for _ in range(p.ox*H//700):
            x = r2.uniform(a, b); y = crest(x)+r2.randint(4, H)
            if y < H-3:
                cc = mix(pal['h'][li][0], (110,140,100), .2) if season != 'winter' else (206,220,232)
                p.line([(x-2, y-2), (x, y)], cc); p.line([(x, y), (x+1, y-3)], cc)
                if r2.random() < .22: p.rect(x+4, y, x+5, y+1, pal['dot'][r2.randrange(3)])
        inner = a+th*.6 if a > 0 else a
        outer = b if a > 0 else b-th*.6
        for i in range((3, 3, 4)[li]):
            x = r2.uniform(inner, outer); y = crest(x)+VH*(.1+.17*i)+r2.uniform(-10, 14)
            tc = tuple(fade(v, haze) for v in col[r2.random() < .6])
            p.soft(x+4, y, th*.4, th*.1, .24)
            tree(p, x, y, th*r2.uniform(.7, 1.15), r2, tc, r2.random() < .4)

CLOUDS = ((.08,.14,1.0), (.4,.09,.62), (.66,.22,.8), (.95,.34,.56), (.24,.33,.5))
CLOUD_PUFFS = ((-30,4,11),(-14,-3,17),(5,-7,20),(24,0,14),(39,5,9))

def cloud_parts(dev, W, VH):
    for fx, fy, sc in CLOUDS:
        sc *= VH/450*(.7 if dev == 'phone' else 1)
        yield sc, [(W*fx+dx*sc, VH*fy+dy*sc, r*sc) for dx, dy, r in CLOUD_PUFFS]

def clouds(dev, season, ox=0, oy=0):
    """白天的云单独一张（天空渐变由网页画）。"""
    c = CFG[dev]; W, VH = c['VW']//c['k'], c['VH']//c['k']
    sky0, sky1 = map(hexa, PAL[season]['sky'])
    p = P(W+2*ox, VH+4+oy, ox, oy)
    for sc, parts in cloud_parts(dev, W, VH):
        for x, y, r in parts: p.ell(x, y+3*sc, r, r*.66, mix(sky1, sky0, .35))
        for x, y, r in parts: p.ell(x, y, r, r*.62, mix((255,255,255), sky1, .12))
    return p.image()

def build(dev, ox=0, oy=0):
    """画一套白天图层。ox、oy 非 0 时是两侧各加 ox、顶部加 oy 的加宽版。
    返回 ({(层, 季): 图}, {层: 春季会发光的位置})。"""
    wide = bool(ox or oy)
    c = CFG[dev]; k = c['k']; D = c['D']
    W, VH = c['VW']//k, c['VH']//k
    out = {}; lit = {}
    for name in LAYERS:
        for si, season in enumerate(SEASONS):
            pal = {key: ([tuple(map(hexa, v)) for v in val] if key in ('h', 't') else
                         (tuple(map(hexa, val)) if isinstance(val, tuple) else hexa(val)))
                   for key, val in PAL[season].items()}
            H = VH + (D.get(name, 0))//k + 4
            p = P(W+2*ox, H+oy, ox, oy); rnd = random.Random(sum(map(ord, name))*7)
            sky0, sky1 = pal['sky']
            fade = lambda col, t: mix(col, sky1, t)
            if name == 'mtn':
                for base, amp, ph, tone in ((388, 92, 1.1, .34), (432, 58, 3.3, 0)):
                    b = base*(1 if dev == 'desktop' else .9); sc = c['VH']/900
                    fn = lambda x: (b*sc-amp*sc*abs(math.sin(x*k/233+ph))-amp*sc*.4*abs(math.sin(x*k/91+ph*2)))/k
                    hill(p, fn, fade(pal['mtn'][0], tone), pal['mtn'][1], VH*.3, False)
            else:
                li = min(2, ('far', 'mid', 'near', 'fore').index(name))
                f_scale = 1.0/k
                pts = CREST[dev][name]
                if wide: pts = EXTEND[name][0]+pts+EXTEND[name][1]
                crest = curve(pts, f_scale)
                col = pal['t']
                # 坡后树丛
                th = (34, 52, 74)[li]*(1 if dev == 'desktop' else .55)/k*(.8 if name == 'fore' else 1)
                haze = (.38, .16, 0)[li]
                x = -6.0
                while x < W+8:
                    tc = tuple(fade(v, haze) for v in col[rnd.random() < .7])
                    tree(p, x, crest(min(W-1, max(0, x)))+th*.3, th*rnd.uniform(.6, 1.15), rnd, tc, rnd.random() < .3)
                    x += th*rnd.uniform(.5, 1.5)
                if wide: side_trees(p, W, crest, th, col, haze, fade, len(name)*31+li)
                ys = hill(p, crest, pal['h'][li][0], pal['h'][li][1], VH*.55)
                for _ in range(W*H//700):
                    x = rnd.randrange(2, W-2); y = int(ys[x])+rnd.randint(4, H)
                    if y < H-3:
                        cc = mix(pal['h'][li][0], (110,140,100), .2) if season != 'winter' else (206,220,232)
                        p.line([(x-2, y-2), (x, y)], cc); p.line([(x, y), (x+1, y-3)], cc)
                        if rnd.random() < .22: p.rect(x+4, y, x+5, y+1, pal['dot'][rnd.randrange(3)])
                if wide: side_detail(p, W, H, VH, crest, th, col, haze, fade, pal, season, li, len(name)*57+li)
                names = dict(far=('senior', 'activity', 'dorm'), mid=('junior', 'theatre', 'library'), near=('primary',), fore=('shop', 'plaza', 'court', 'track'))[name]
                for bn in names:
                    sx, gy, sc = c[bn]; cx, g = sx/k, gy/k; fsc = sc/k
                    # 楼前小路通到坡下
                    w0, w1 = 16*fsc, 60*fsc
                    path = bez([(cx, g), (cx-90*fsc, g+70*fsc), (cx+110*fsc, g+190*fsc), (cx-40*fsc, g+430*fsc)], 40)
                    if bn == 'shop' and dev == 'phone':       # 手机上小路拐向左下，绕开篮球场
                        path = bez([(cx, g), (cx-14, g+55), (cx+4, g+190), (-40, g+200)], 40); w1 = w0*2
                    m = p.mask(pts=[(x-w0-(w1-w0)*j/40, y) for j, (x, y) in enumerate(path)]+[(x+w0+(w1-w0)*j/40, y) for j, (x, y) in enumerate(path)][::-1])
                    if bn not in GROUNDS: p.fill(m, tuple(int(v) for v in mix(pal['road'], pal['h'][li][1], haze)))
                    bp = P(W+2*ox, H+oy, ox, oy); bp.is_build = True
                    pen = Pen(bp, cx, g, fsc); pen.off = (sx-c['VW']/2)/sc
                    BUILDINGS[bn](pen)
                    bm = bp.a[..., 3] > 0
                    if season == 'spring':              # 夜间版：只记下哪些像素会发光，不改任何画面
                        rgb = bp.a[..., :3]
                        cols = [GLASS, GLASSHI] + ([(120,104,92)] if bn == 'shop' else [])
                        wm = bm & np.logical_or.reduce([(rgb == c_).all(-1) for c_ in cols])
                        dm = bm & np.logical_or.reduce([(rgb == c_).all(-1) for c_ in ((170,218,222), (222,246,242), (122,180,194))]) if bn == 'theatre' else np.zeros_like(bm)
                        lamps = []
                        if bn == 'plaza':
                            for lx in (-84, 84):
                                px, py = Iso(pen).pt(lx, 8, 63); lamps.append((cx+px*fsc+ox, g+py*fsc+oy, fsc))
                    if season == 'winter':
                        if bn in GROUNDS: bp.a[bm, :3] = (bp.a[bm, :3]*.74+np.array((244,248,252))*.26).astype(np.uint8)
                        snowcap(bp, bm, max(2, int(round(9*fsc))))
                    if haze:
                        bp.a[bm, :3] = (bp.a[bm, :3]*(1-haze*.55)+np.array(sky1, float)*haze*.55).astype(np.uint8)
                    if bn not in GROUNDS: p.soft(cx+20*fsc, g+3, 230*fsc, 20*fsc, .26)
                    p.a[bm] = bp.a[bm]; p.build |= bm
                    if season == 'spring':
                        lit.setdefault(name, []).append(dict(bn=bn, win=wm, dome=dm, snap=p.a[..., :3].copy(), lamps=lamps, haze=haze, fsc=fsc))
                    # 楼脚灌木，左右不对称
                    for dx in (() if bn in GROUNDS else (-150, -118, 8, 40, 300) if bn == 'primary' else (-205, -176, 150, 178, 214)):
                        x, y, r = cx+dx*fsc, g+rnd.randint(-1, 3), 24*fsc*rnd.uniform(.7, 1.15)
                        tc = tuple(fade(v, haze) for v in col[1])
                        p.ell(x, y, r, r*.72, tc[2]); p.ell(x-r*.15, y-r*.18, r*.8, r*.56, tc[1]); p.ell(x-r*.35, y-r*.34, r*.34, r*.24, tc[0])
                    # 学生：门高约 1.25 倍身高
                    door = dict(senior=40, activity=36, theatre=64, library=50, primary=76, junior=50, dorm=36, shop=62, plaza=50, track=50, court=56)[bn]*fsc
                    who = dict(senior=(0, 3), activity=(5,), theatre=(1, 4), library=(2,), primary=(0, 1, 2), junior=(4, 3), dorm=(5,), shop=(2,), plaza=(1, 5), track=(3, 4), court=(0,))[bn]
                    at = dict(senior=(30, 62), activity=(14,), theatre=(-30, 34), library=(52,), primary=(20, 160, 205), junior=(-14, 20), dorm=(30,), shop=(96,), plaza=((-44,-12), (46,8)), track=((-30,36), (28,-44)), court=((22,30),))[bn]
                    for who_i, dx in zip(who, at):
                        if bn in GROUNDS:
                            X, Z = dx; px, py = Iso(pen).pt(X, Z); x, y = cx+px*fsc, g+py*fsc
                        else: x, y = cx+dx*fsc, g+door*.45
                        p.soft(x+2, y, door*.3, door*.07, .34)
                        student(p, who_i, x+ox, y+1+oy, door/1.25)
                # 坡上散树（避开楼）
                # 两侧大树种在近景和最前的坡上，树根落在坡顶线以下
                big = dict(near=((34, 225, 0), (1420, 205, 1)), fore=((600, 80, 0), (872, 80, 1))) if dev == 'desktop' else \
                      dict(near=((6, 120, 0), (386, 112, 1)), fore=())
                for n, (sx, hh, kind) in enumerate(big.get(name, ())):
                    x = min(W-1, sx/k); y = ys[int(x)]+34/k
                    p.soft(x+4, y, hh*.2/k, hh*.05/k, .3)
                    tree(p, x, y, hh/k, rnd, col[n % 2], kind)
                for _ in range(int((10, 12, 16)[li]*(1 if dev == 'desktop' else .6))):
                    x = rnd.uniform(0, W); y = ys[int(x)]+rnd.uniform(.14, .62)*VH
                    r = th*.9
                    x0, x1, y0, y1 = int(max(0, x-r)), int(min(W, x+r)), int(max(0, y-r*1.2)), int(min(H, y+4))
                    if y > H or (x1 > x0 and y1 > y0 and p.build[y0+oy:y1+oy, x0+ox:x1+ox].any()): continue
                    tc = tuple(fade(v, haze) for v in col[rnd.random() < .6])
                    p.soft(x+4, y, th*.4, th*.1, .24)
                    tree(p, x, y, th*rnd.uniform(.7, 1.1), rnd, tc, rnd.random() < .35)
            out[(name, season)] = p.image()
    return out, lit
