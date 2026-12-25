"""晚自习：夜空、换色和灯光。白天图层逐层换色，再叠一层独立灯光。"""
import random
import cv2
import numpy as np
from PIL import Image
from paint import P
from scene import CFG, cloud_parts

# 换色：out = 底色 + 系数 * 255 * (白天/255)^GAMMA，逐通道
GAMMA = 1.45
TONE = dict(spring=((.23,.32,.44), (11,16,33)), summer=((.15,.31,.45), (7,15,34)),
            autumn=((.32,.29,.27), (11,13,28)), winter=((.36,.44,.58), (10,17,36)))
HERO_TONE = ((.19,.28,.40), (8,13,28))
HORIZON = dict(spring=(58,80,118), summer=(44,82,122), autumn=(78,74,106), winter=(90,114,154))
ZENITH = dict(spring=(17,27,60), summer=(12,28,62), autumn=(24,24,56), winter=(30,44,82))
HAZE = dict(mtn=.50, far=.22, mid=.09, near=0, fore=0)     # 越远越融进天色
MOONLIGHT = (150,180,232)
# 月亮在左上，与各楼左侧受光一致。位置和半径是画面宽、高的比例
MOON = dict(desktop=dict(x=.075, y=.22, r=.030), phone=dict(x=.12, y=.135, r=.020))
MOON_GLOW = dict(falloff=.075, amount=.55)
NIGHT_LIMIT = .72
NIGHT_STEP = 3
BAYER = ((0,8,2,10), (12,4,14,6), (3,11,1,9), (15,7,13,5))

def lut(tone, toward=(0,0,0), h=0):
    a, b = tone
    x = (np.arange(256)/255.0)**GAMMA*255
    return np.stack([np.clip((b[i]+a[i]*x)*(1-h)+toward[i]*h, 0, 255) for i in range(3)], 1).round().astype(np.uint8)

def recolor(rgba, table):
    out = rgba.copy()
    for i in range(3): out[..., i] = table[rgba[..., i], i]
    return out

def sky(dev, season, ox=0, oy=0):
    """返回 (合成好的夜空, 星月云贴图)。渐变和月晕由网页代码画，贴图四季共用一张。"""
    c = CFG[dev]; W, VH = c['VW']//c['k'], c['VH']//c['k']; H = VH+4
    yy, xx = np.mgrid[0:H+oy, 0:W+2*ox]; yy = yy-oy; xx = xx-ox
    t = np.clip(yy/(VH*NIGHT_LIMIT), 0, 1)[..., None]
    col = np.array(ZENITH[season], float)+(np.array(HORIZON[season], float)-ZENITH[season])*t
    mx, my, r = W*MOON[dev]['x'], VH*MOON[dev]['y'], VH*MOON[dev]['r']
    d = np.hypot(xx-mx, yy-my)
    col += (np.array(MOONLIGHT, float)-col)*(MOON_GLOW['amount']*np.exp(-d/(VH*MOON_GLOW['falloff'])))[..., None]
    bay = (np.array(BAYER)+.5)/16
    col = np.clip(np.floor(col/NIGHT_STEP+bay[yy % 4, xx % 4][..., None])*NIGHT_STEP, 0, 255)
    base = Image.fromarray(col.astype(np.uint8)).convert('RGBA')

    p = P(W+2*ox, H+oy, ox, oy)                               # 云的位置与白天相同
    for sc, parts in cloud_parts(dev, W, VH):
        for x, y, r_ in parts: p.ell(x, y+3*sc, r_, r_*.66, (44,62,104))
        for x, y, r_ in parts: p.ell(x, y, r_, r_*.62, (92,116,164))
    over = np.array(p.image()); over[..., 3] = (over[..., 3]*.55).astype(np.uint8)

    st = np.zeros((H+oy, W+2*ox, 4), np.uint8)
    def star(x, y, b):                                        # x、y 是定稿坐标
        X, Y = x+ox, y+oy
        st[Y, X] = (232,240,255, int(255*(.2+.6*b*b)))
        if b > .965:
            for dx, dy in ((1,0), (-1,0), (0,1), (0,-1)):
                if 0 <= X+dx < W+2*ox and 0 <= Y+dy < H+oy: st[Y+dy, X+dx] = (200,214,250,90)
    rnd = random.Random(41)
    for _ in range(W*H//520): x, y = rnd.randrange(W), int(rnd.random()**1.5*VH*.62); star(x, y, rnd.random())
    if ox or oy:                                              # 加宽版只在定稿范围外补星星
        r2 = random.Random(43)
        for _ in range(W*H//1300):
            x, y = r2.randrange(-ox, W+ox), r2.randrange(-oy, int(VH*.62))
            if not (0 <= x < W and y >= 0): star(x, y, r2.random())
    st[d < r+.6] = (240,244,232,255)
    for dx, dy, rr in ((-.3,-.2,.24), (.32,.3,.19), (.12,-.42,.13)):
        st[np.hypot(xx-mx-dx*r, yy-my-dy*r) < rr*r] = (214,222,226,255)
    st = Image.fromarray(st); st.alpha_composite(Image.fromarray(over))   # 云在星月前面
    base.alpha_composite(st)
    return base, st

def lights(items, day):
    """返回 (光晕, 窗芯) 两张图。光晕用滤色叠，窗芯直接盖上。day = 这一层春季白天图层。"""
    H, W = day.shape[:2]
    add = np.zeros((H, W, 3), np.float32); core = np.zeros((H, W, 3), np.float32); cm = np.zeros((H, W), bool)
    rnd = random.Random(73)
    yy, xx = np.mgrid[0:H, 0:W]
    for it in items:
        same = (day[..., :3] == it['snap']).all(-1)            # 被后面的树、灌木、学生挡住的窗不亮
        dim = 1-it['haze']*.7
        f = max(.35, it['fsc'])
        lit = np.zeros((H, W), np.float32)
        wm = (it['win'] & same).astype(np.uint8)
        # 同一扇窗被窗棂分成几块，先并起来再决定亮不亮
        n, lab = cv2.connectedComponents(cv2.dilate(wm, np.ones((3,3), np.uint8)))
        for i in range(1, n):
            m = (lab == i) & (wm > 0)
            if not m.any(): continue
            v = rnd.random()
            if v < .2 and it['bn'] != 'shop': continue           # 留几扇没开灯
            ys = yy[m]; t = ((ys-ys.min())/max(1, ys.max()-ys.min()))[:, None]
            warm = np.array((255,232,164), np.float32)*(1-t)+np.array((246,176,92), np.float32)*t
            core[m] = warm*(1 if v > .4 else .86); cm |= m; lit[m] = 1
        dm = it['dome'] & same
        if dm.any():                                               # 剧院穹顶：里面开着灯，下亮上暗
            ys = yy[dm]; t = ((ys-ys.min())/max(1, ys.max()-ys.min()))[:, None]
            src = day[..., :3][dm].astype(np.float32)/255
            glow = np.array((150,150,150), np.float32)*(1-t)+np.array((250,190,110), np.float32)*t
            core[dm] = glow*(src*.5+.5); cm |= dm; lit[dm] = .25
        if lit.any():
            near = cv2.GaussianBlur(lit, (0,0), 5*f)               # 窗边墙面
            wide = cv2.GaussianBlur(lit, (0,0), 17*f)
            drop = np.roll(lit, int(round(34*f)), 0); drop[:int(round(34*f))] = 0
            ground = cv2.GaussianBlur(drop, (0,0), sigmaX=22*f, sigmaY=8*f)   # 楼前地面
            amt = 1-np.exp(-(near*1.35+wide*1.5+ground*1.9))
            add += amt[..., None]*np.array((112,70,22), np.float32)*dim
        for lx, ly, lf in it['lamps']:                             # 广场两盏路灯：灯头 + 地面光斑
            head = ((np.abs(xx-lx) <= 7*lf) & (yy >= ly-7*lf) & (yy <= ly+7*lf)) & same
            core[head] = (255,236,170); cm |= head
            d = np.hypot(xx-lx, yy-ly)/(30*lf)
            q = np.hypot((xx-lx)/(62*lf), (yy-(ly+54*lf))/(30*lf))
            amt = .75*np.exp(-d*d)+.95*np.exp(-q*q*1.4)
            add += np.clip(amt, 0, 1)[..., None]*np.array((126,88,32), np.float32)
    add[day[..., 3] == 0] = 0                                      # 光只落在这一层的实体上
    glow = (np.round(add/4)*4).clip(0, 255).astype(np.uint8)
    g = np.dstack([glow, np.where(glow.any(-1), 255, 0).astype(np.uint8)])
    c = np.zeros((H, W, 4), np.uint8)
    c[cm, :3] = np.clip(core[cm], 0, 255).astype(np.uint8); c[cm, 3] = 255
    return g, c

def apply(base, glow, core):
    out = base.copy()
    rgb = base[..., :3].astype(np.float32); g = glow[..., :3].astype(np.float32)
    rgb = rgb+g*(1-rgb/255)
    m = core[..., 3] > 0
    rgb[m] = core[m, :3]
    out[..., :3] = np.clip(rgb+.5, 0, 255).astype(np.uint8)
    return out
