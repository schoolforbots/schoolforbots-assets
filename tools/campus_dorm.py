"""在定稿的校园图上改一块：去掉校门，换成宿舍楼；小卖部挪到剧院右下方；公告栏放到广场边上。

  python tools/campus_dorm.py sketch    在白天成图上画出改动的草图 -> sources/layouts/campus-dorm-sketch.png
  python tools/campus_dorm.py diagram   草图加名字标签和头像区域     -> sources/layouts/campus-dorm-diagram.png
  python tools/campus_dorm.py edit [种子...]         编辑模型照草图出图
  python tools/campus_dorm.py compose 种子            把模型画的宿舍楼校正颜色后贴进底图，其余用原图像素
  python tools/campus_dorm.py night 种子              由合成好的白天图换色得到夜景（不用模型）
  python tools/campus_dorm.py align 种子              把夜景靠上的几栋楼对齐到白天
  python tools/campus_dorm.py publish 种子            导出 campus/day.webp、night.webp（用对齐后的夜景）和检查用的叠图
  python tools/campus_dorm.py i2i 0.7 [种子...]      图生图，在草图上重画

坐标都是成图上的像素（1664×1040）。楼沿等距方向画：往右下走是 (2, 1)，往左下走是 (-2, 1)。
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import campus_layout as cl  # noqa: E402

ROOT = cl.ROOT
DAY = ROOT / cl.FINAL  # 加宿舍楼之前的白天定稿
GRASS, PATH = "#9BCF61", "#FBF2D6"
NIGHT = ROOT / "sources" / "raw" / "campus-night-1.png"  # 加宿舍楼之前的夜景
NIGHT_GRASS, NIGHT_PATH = "#132D44", "#354473"

SHOP_DX, SHOP_DY = 296, 108  # 小卖部挪到剧院右下方
SHOP_BOX = (940, 780, 1068, 864)  # 成图上小卖部所在的方框

# 六栋宿舍楼，左右各三栋，从后往前排，主路从中间穿过：(正面底边靠路的一头, 方向, 长)
WINGS = [((850 + side * 33, y), side, 162) for y in (806, 879, 952) for side in (-1, 1)]
DEPTH, HEIGHT = 40, 53  # 前后两排正好接上（73 = DEPTH / 2 + HEIGHT），中间不露草地


def wing(g, start, side, length):
    x, y = start
    a, b = (x, y), (x + side * length, y + length / 2)  # 正面的底边
    c, d = (b[0] + side * DEPTH, b[1] - DEPTH / 2), (x + side * DEPTH, y - DEPTH / 2)
    up = lambda p: (p[0], p[1] - HEIGHT)
    g.polygon([a, b, up(b), up(a)], fill="#F4EDE4", outline="#B9AEC9")  # 正面的墙
    g.polygon([b, c, up(c), up(b)], fill="#DDD3E6", outline="#B9AEC9")  # 山墙
    g.polygon([up(a), up(b), up(c), up(d)], fill="#A58BD0", outline="#8467B5")
    for f in range(5):  # 每层一排阳台
        z = 7 + f * 10
        g.line([(a[0] + side * 6, a[1] + 3 - z), (b[0] - side * 6, b[1] - 3 - z)], fill="#8DB8E0", width=3)


SS = 4  # 画新东西时的超采样倍数，缩回来边缘才平滑


def paint(img, draw, box):
    """在 box 范围里放大 SS 倍画，再缩回来贴上，边缘平滑。draw(g, P) 里用 P 换算坐标。"""
    x0, y0, x1, y1 = box
    layer = Image.new("RGBA", ((x1 - x0) * SS, (y1 - y0) * SS), (0, 0, 0, 0))
    draw(ImageDraw.Draw(layer), lambda pts: [((x - x0) * SS, (y - y0) * SS) for x, y in pts])
    small = layer.convert("RGBa").resize((x1 - x0, y1 - y0), Image.BOX).convert("RGBA")
    img.paste(small, (x0, y0), small)


# 河南岸步道的下沿（成图上实测）
BANK = [(543, 704), (560, 706), (600, 710), (660, 716), (700, 714), (760, 711), (930, 702), (960, 700), (1000, 697), (1030, 696), (1080, 693), (1110, 691)]
GROUND_BOX = (520, 680, 1450, 1040)


CLEAR = BANK + [(1117, 712), (1117.5, 790), (1120, 812), (1120, 840), (1130, 844), (1130, 1040), (614, 1040), (614, 835), (543, 820)]


def hexrgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)


def spill(img, before):
    """夜景：剧院的光晕在 x = 1130 被清出来的草地切断了，把边上的光往左延伸、慢慢变暗。"""
    ys, edge = np.arange(842, cl.H), 1130
    strip = before[ys, edge + 2:edge + 22] - hexrgb(NIGHT_GRASS)
    light = np.median(strip, axis=1).clip(0, 80)  # 中位数不受树影响
    light = np.stack([np.convolve(np.pad(light[:, c], 12, "edge"), np.ones(25) / 25, "valid") for c in range(3)], axis=1)
    out = np.asarray(img).astype(np.float64)
    for x in range(1040, edge):
        out[ys, x] += light * np.exp(-(edge - x) / 22)
    for y in range(790, 842):  # 再往上，光同样慢慢变暗
        for x in range(1040, 1119):
            out[y, x] += light[0] * np.exp(-(1119 - x) / 22 - (842 - y) / 40)
    img.paste(Image.fromarray(out.clip(0, 255).astype(np.uint8)))


def base(night=False):
    """去掉校门、小卖部挪好、步道和公告栏画好，还没有宿舍楼的底图。"""
    img = Image.open(NIGHT if night else DAY).convert("RGB")
    grass, path = (NIGHT_GRASS, NIGHT_PATH) if night else (GRASS, PATH)
    shop = img.crop(SHOP_BOX)
    bank = img.getpixel((1000, 691))

    def ground(g, P):
        # 沿河岸下沿往下清成草地；被树梢挡住的河岸补上
        g.polygon(P(CLEAR), fill=grass)
        for x0, x1 in ((760, 930), (930, 1110)):
            edge = [q for q in BANK if x0 <= q[0] <= x1]
            g.polygon(P(edge + [(x, y - 5) for x, y in reversed(edge)]), fill=bank)
        line(g, P, [(530, 787.5), (556, 786), (583, 708)], 18)  # 图书馆 -> 河边步道
        line(g, P, [(1124, 826), (1109, 812), (1107, 692)], 14)  # 剧院 -> 河边步道
        line(g, P, [(1404, 864), (1398, 902), (1345, 928)], 12)  # 剧院 -> 小卖部
        line(g, P, [(842, 707), (846, 740), (851, 775), (851.5, 1000)], 26)  # 主路，过桥后从宿舍楼中间穿过
        for (x, y), side, length in WINGS:  # 每栋楼前的小路，接到主路
            line(g, P, [(850, y - 14), (x + side * length, y + 8 + length / 2)], 8)

    def line(g, P, pts, width):
        g.line(P(pts), fill=path, width=width * SS, joint="curve")

    before = np.asarray(img).astype(np.float64)
    paint(img, ground, GROUND_BOX)
    if night:
        spill(img, before)
    # 小卖部：照原样挪过去（不带底下的草地和步道）
    mask = Image.new("L", (shop.width * SS, shop.height * SS), 0)
    ox, oy = SHOP_BOX[:2]
    pts = [(997, 784), (1064, 819), (1054, 823.5), (1054, 837), (1017, 860), (946.5, 826), (955, 821), (945.5, 811)]
    ImageDraw.Draw(mask).polygon([((x - ox) * SS, (y - oy) * SS) for x, y in pts], fill=255)
    img.paste(shop, (ox + SHOP_DX, oy + SHOP_DY), mask.resize(shop.size, Image.BOX))

    def board(g, P):
        g.polygon(P([(884, 568), (924, 548), (946, 556), (908, 575)]), fill=(70, 130, 50, 90))  # 影子
        for x, y in ((884, 568), (924, 548)):
            g.polygon(P([(x - 2, y - 24), (x + 2, y - 26), (x + 2, y - 1), (x - 2, y + 1)]), fill="#7A5A3A")
        g.polygon(P([(878, 558), (930, 532), (930, 503), (878, 529)]), fill="#8C5A35")  # 木框
        g.polygon(P([(930, 532), (933, 533.5), (933, 504.5), (930, 503)]), fill="#6B4428")
        g.polygon(P([(881, 553), (927, 530), (927, 508), (881, 531)]), fill="#F3E3C0")
        for x, w, dy, h, color in ((884, 10, 4, 12, "#FFFFFF"), (897, 8, 5, 8, "#F2B84B"), (908, 8, 4, 11, "#7EC3E6"), (918, 7, 5, 8, "#F08A8A")):
            t = 531 - (x - 881) / 2 + dy
            g.polygon(P([(x, t), (x + w, t - w / 2), (x + w, t - w / 2 + h), (x, t + h)]), fill=color)

    if night:
        patch = Image.new("RGBA", img.size, (0, 0, 0, 0))
        paint(patch, board, (870, 495, 955, 580))
        a = np.asarray(patch).astype(np.float64)
        a[..., :3] = a[..., :3] * np.array([0.42, 0.40, 0.60])
        patch = Image.fromarray(a.astype(np.uint8), "RGBA")
        img.paste(patch, (0, 0), patch)
    else:
        paint(img, board, (870, 495, 955, 580))
    return img


def sketch():
    img = base()
    g = ImageDraw.Draw(img)
    for w in WINGS:
        wing(g, *w)
    out = cl.OUT / "campus-dorm-sketch.png"
    img.save(out)
    print(out.relative_to(ROOT))
    return img


# 从模型画的图里取的范围：六栋楼、影子和楼间小路
PATCH = [(611, 722), (1097, 722), (1097, 836), (1124, 836), (1124, 1026), (611, 1026)]

DORM = cl.MEASURED["dorm"]["polygons"]  # 定稿上实测的楼体轮廓，左、右各三栋


def front_roads(img, grass, path):
    """最前排楼前的草地和小路、整条主路。"""
    def front(g, P):
        left, right = DORM
        g.polygon(P([(left[2][0] + 1, left[2][1] + 1), (left[3][0], left[3][1] + 1), (left[3][0] - 30, 1040), (right[3][0] + 30, 1040),
                     (right[3][0], right[3][1] + 1), (right[2][0] - 1, right[2][1] + 1)]), fill=grass)
        for poly in (left, right):
            (x0, y0), (x1, y1) = poly[2], poly[3]
            slope = (y1 - y0) / (x1 - x0)
            yc = y0 + slope * (850 - x0)
            g.polygon(P([(850, yc + 1), (x1, y1 + 1.5), (x1, y1 + 10), (850, yc + 11)]), fill=path)
        g.line(P([(842, 709), (846, 740), (851, 775), (851.5, 1006)]), fill=path, width=26 * SS, joint="curve")  # 主路整条重画

    paint(img, front, (600, 700, 1130, 1040))


def tidy(img):
    """贴完楼以后：楼外的路统一成路的颜色，最前排楼前的草地和小路重画干净。"""
    a = np.asarray(img).astype(np.float64)
    houses = Image.new("L", img.size, 0)
    region = Image.new("L", img.size, 0)
    for poly in DORM:
        ImageDraw.Draw(houses).polygon(poly, fill=255)
    houses = np.asarray(houses.filter(ImageFilter.MaxFilter(7))) > 0
    ImageDraw.Draw(region).polygon(PATCH, fill=255)
    region = np.asarray(region.filter(ImageFilter.MaxFilter(5))) > 0
    weight = ((a[..., 2] - 150) / 40).clip(0, 1) * (region & ~houses)  # 越浅越像路
    target = np.array([int(PATH[i:i + 2], 16) for i in (1, 3, 5)], float)
    a = a * (1 - weight[..., None]) + target * weight[..., None]
    img.paste(Image.fromarray(a.clip(0, 255).astype(np.uint8)))

    front_roads(img, GRASS, PATH)


LAMPS = [(606, 770), (876, 990), (1092, 735), (1204, 925)]  # 夜景里补的路灯（灯柱底），不在头像区域里


def night(seed):
    """夜景：底图和楼都由白天图换色得到，位置和白天一样；随机点亮一部分窗户。"""
    day = np.asarray(Image.open(ROOT / "sources" / "raw" / f"campus-dorm-day-{seed}.png").convert("RGB")).astype(np.float64)
    img = base(night=True)
    houses = Image.new("L", img.size, 0)
    for poly in DORM:
        ImageDraw.Draw(houses).polygon(poly, fill=255)
    houses = houses.filter(ImageFilter.MaxFilter(3))
    r, g, b = day[..., 0], day[..., 1], day[..., 2]
    dark = day * np.array([0.44, 0.42, 0.62]) * 0.95
    green = ((g - r - 5) / 10).clip(0, 1) * ((g - b - 25) / 15).clip(0, 1)
    dark = dark * (1 - green[..., None]) + hexrgb(NIGHT_GRASS) * green[..., None]  # 楼之间露出来的草地
    purple = (b - g > 50) & (r - g > 15)
    dark[purple] *= np.array([0.72, 0.72, 0.8])  # 屋顶再暗一些，和别的楼接近
    # 窗户：墙面上的蓝色块，一扇一扇随机点亮
    window = ((b - r > 70) & (b > 120) & (g > 90) & (g - r > 25) & (np.asarray(houses) > 0)).astype(np.uint8)
    count, label, stats, centers = cv2.connectedComponentsWithStats(cv2.morphologyEx(window, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), connectivity=4)
    rnd = np.random.default_rng(7)
    lit = np.zeros(window.shape, bool)
    for i in range(1, count):
        ring = (cv2.dilate((label == i).astype(np.uint8), np.ones((7, 7))) > 0) & (label != i)
        if purple[ring].mean() > 0.15 and 985 < centers[i][0] < 1060 and 840 < centers[i][1] < 885:  # 屋顶上的热水器，不是窗户
            continue
        if stats[i, cv2.CC_STAT_AREA] >= 12 and rnd.random() < 0.5:
            lit |= label == i
    lit = lit & (window > 0)
    shade = (b[lit] / 230).clip(0.75, 1.0)[:, None]
    dark[lit] = np.array([255, 222, 96]) * shade
    out = np.asarray(img).astype(np.float64)
    alpha = np.asarray(houses.filter(ImageFilter.GaussianBlur(0.6))).astype(float)[..., None] / 255
    out = out * (1 - alpha) + dark * alpha
    halo = cv2.GaussianBlur(lit.astype(np.float64), (0, 0), 5)[..., None]
    out += halo * np.array([60, 42, 8])
    img = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    front_roads(img, NIGHT_GRASS, NIGHT_PATH)
    # 路灯
    out = np.asarray(img).astype(np.float64)
    y, x = np.mgrid[:cl.H, :cl.W]
    for lx, ly in LAMPS:
        d = np.hypot(x - lx, (y - (ly - 22)) * 1.05)
        a = (0.72 * np.exp(-(d / 26) ** 2))[..., None]
        out = out * (1 - a) + np.array([235, 165, 75]) * a
    img = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    for lx, ly in LAMPS:
        def lamp(g, P, lx=lx, ly=ly):
            g.polygon(P([(lx - 1, ly - 34), (lx + 1, ly - 34), (lx + 1.3, ly), (lx - 1.3, ly)]), fill="#1B1B2E")
            g.polygon(P([(lx - 5, ly - 42), (lx + 5, ly - 42), (lx + 3, ly - 34), (lx - 3, ly - 34)]), fill="#FFE9A0")
            g.polygon(P([(lx - 6, ly - 42), (lx + 6, ly - 42), (lx, ly - 46)]), fill="#2A2438")
        paint(img, lamp, (lx - 12, ly - 50, lx + 12, ly + 4))
    out = ROOT / "sources" / "raw" / f"campus-dorm-night-{seed}.png"
    img.save(out)
    print(out.relative_to(ROOT), f"亮了 {lit.sum()} 像素")


LAMPS = [(606, 770), (876, 990), (1092, 735), (1204, 925)]  # 夜景里补的路灯（灯柱底），不在头像区域里


def night(seed):
    """夜景：底图和楼都由白天图换色得到，和白天一个像素都不差；随机点亮一部分窗户。"""
    day = np.asarray(Image.open(ROOT / "sources" / "raw" / f"campus-dorm-day-{seed}.png").convert("RGB")).astype(np.float64)
    img = base(night=True)
    houses = Image.new("L", img.size, 0)
    for poly in DORM:
        ImageDraw.Draw(houses).polygon(poly, fill=255)
    houses = houses.filter(ImageFilter.MaxFilter(3))
    r, g, b = day[..., 0], day[..., 1], day[..., 2]
    dark = day * np.array([0.44, 0.42, 0.62]) * 0.95
    green = ((g - r - 5) / 10).clip(0, 1) * ((g - b - 25) / 15).clip(0, 1)
    dark = dark * (1 - green[..., None]) + hexrgb(NIGHT_GRASS) * green[..., None]  # 楼之间露出来的草地
    purple = (b - g > 50) & (r - g > 15)
    dark[purple] *= np.array([0.72, 0.72, 0.8])  # 屋顶再暗一些，和别的楼接近
    # 窗户：墙面上的蓝色块，一扇一扇随机点亮
    window = ((b - r > 70) & (b > 120) & (g > 90) & (g - r > 25) & (np.asarray(houses) > 0)).astype(np.uint8)
    count, label, stats, centers = cv2.connectedComponentsWithStats(cv2.morphologyEx(window, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), connectivity=4)
    rnd = np.random.default_rng(7)
    lit = np.zeros(window.shape, bool)
    for i in range(1, count):
        ring = (cv2.dilate((label == i).astype(np.uint8), np.ones((7, 7))) > 0) & (label != i)
        if purple[ring].mean() > 0.15 and 985 < centers[i][0] < 1060 and 840 < centers[i][1] < 885:  # 屋顶上的热水器，不是窗户
            continue
        if stats[i, cv2.CC_STAT_AREA] >= 12 and rnd.random() < 0.5:
            lit |= label == i
    lit = lit & (window > 0)
    shade = (b[lit] / 230).clip(0.75, 1.0)[:, None]
    dark[lit] = np.array([255, 222, 96]) * shade
    out = np.asarray(img).astype(np.float64)
    alpha = np.asarray(houses.filter(ImageFilter.GaussianBlur(0.6))).astype(float)[..., None] / 255
    out = out * (1 - alpha) + dark * alpha
    halo = cv2.GaussianBlur(lit.astype(np.float64), (0, 0), 5)[..., None]
    out += halo * np.array([60, 42, 8])
    img = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    front_roads(img, NIGHT_GRASS, NIGHT_PATH)
    # 路灯
    out = np.asarray(img).astype(np.float64)
    y, x = np.mgrid[:cl.H, :cl.W]
    for lx, ly in LAMPS:
        d = np.hypot(x - lx, (y - (ly - 22)) * 1.05)
        a = (0.72 * np.exp(-(d / 26) ** 2))[..., None]
        out = out * (1 - a) + np.array([235, 165, 75]) * a
    img = Image.fromarray(out.clip(0, 255).astype(np.uint8))
    for lx, ly in LAMPS:
        def lamp(g, P, lx=lx, ly=ly):
            g.polygon(P([(lx - 1, ly - 34), (lx + 1, ly - 34), (lx + 1.3, ly), (lx - 1.3, ly)]), fill="#1B1B2E")
            g.polygon(P([(lx - 5, ly - 42), (lx + 5, ly - 42), (lx + 3, ly - 34), (lx - 3, ly - 34)]), fill="#FFE9A0")
            g.polygon(P([(lx - 6, ly - 42), (lx + 6, ly - 42), (lx, ly - 46)]), fill="#2A2438")
        paint(img, lamp, (lx - 12, ly - 50, lx + 12, ly + 4))
    out = ROOT / "sources" / "raw" / f"campus-dorm-night-{seed}.png"
    img.save(out)
    print(out.relative_to(ROOT), f"亮了 {lit.sum()} 像素")


def grass_share():
    """定稿上两个多边形里有多少是草地（应该接近 0）。"""
    img = np.asarray(Image.open(ROOT / "campus" / "day.webp").convert("RGB")).astype(int)
    green = (img[..., 1] - img[..., 0] > 30) & (img[..., 1] - img[..., 2] > 60)
    for name, poly in zip(("左", "右"), DORM):
        m = Image.new("L", (cl.W, cl.H), 0)
        ImageDraw.Draw(m).polygon(poly, fill=255)
        m = np.asarray(m) > 0
        print(f"{name}：草地占 {(green & m).sum() / m.sum():.1%}")


def compose(seed):
    img = base()
    raw = Image.open(ROOT / "sources" / "raw" / f"campus-dorm-edit-{seed}.png").convert("RGB")
    cw, ch = CROP[2] - CROP[0], CROP[3] - CROP[1]
    new = np.asarray(raw.resize((cw, ch), Image.LANCZOS)).astype(np.float64)
    old = np.asarray(img.crop(CROP)).astype(np.float64)
    # 颜色校正：用没改过的部分（模糊后，免得受细节影响）拟合一个线性变换
    blur = lambda a: np.asarray(Image.fromarray(a.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float64)
    x, y = np.meshgrid(np.arange(cw) + CROP[0], np.arange(ch) + CROP[1])
    same = (y < 1025) & ~((x > 600) & (x < 1130) & (y > 690))
    a, b = blur(new)[same], blur(old)[same]
    design = lambda v: np.concatenate([v, np.ones(v.shape[:-1] + (1,))], axis=-1)
    keep = np.abs(a - b).max(axis=1) < 60
    m, *_ = np.linalg.lstsq(design(a[keep]), b[keep], rcond=None)
    fixed = design(new) @ m
    # 草地再对齐一次，拼接处才看不出来
    green = lambda v: (v[..., 1] - v[..., 0] > 35) & (v[..., 1] - v[..., 2] > 80)
    patch = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(patch).polygon([(px - CROP[0], py - CROP[1]) for px, py in PATCH], fill=255)
    inside = np.asarray(patch) > 0
    target = np.array([int(GRASS[i:i + 2], 16) for i in (1, 3, 5)], float)
    fixed += target - np.median(fixed[inside & green(fixed)], axis=0)
    img.paste(Image.fromarray(fixed.clip(0, 255).astype(np.uint8)), CROP[:2], patch.filter(ImageFilter.GaussianBlur(1.5)))
    tidy(img)
    out = ROOT / "sources" / "raw" / f"campus-dorm-day-{seed}.png"
    img.save(out)
    print(out.relative_to(ROOT))
    return out


def diagram():
    cl.final_overlay(sketch(), cl.OUT / "campus-dorm-diagram.png")


# 夜景里靠上的几栋楼和白天差了十几像素（夜景是另画的）。在这些控制点把夜景拉回白天的位置，
# 控制点之间按反距离加权平滑过渡；画面边上和下半张（宿舍楼一带本来就对齐）钉住不动。
# 每个点是 (x, y, dx, dy)：白天坐标 (x, y) 处的东西，在夜景里在 (x+dx, y+dy)。偏移是按边缘图逐块匹配量出来的。
NIGHT_SHIFT = [
    (265, 200, 12, 13), (180, 120, 12, 13), (380, 110, 12, 13), (150, 290, 12, 13),  # 高中部主楼
    (535, 330, 5, 5), (420, 400, 4, 4), (650, 260, 5, 5),  # 高中部下面的长楼
    (980, 190, 0, 15), (880, 110, 0, 15), (1100, 220, 0, 15), (930, 280, 0, 15),  # 初中部
    (1310, 205, 1, 17), (1180, 160, 1, 16), (1450, 240, 1, 17), (1400, 110, 0, 14),  # 操场和看台
    (1495, 360, 0, 7),  # 篮球场
    (250, 485, 0, 0), (773, 466, 0, 0), (1245, 420, 0, 0), (700, 120, 0, 0),  # 已经对齐的
]


def align_night(seed):
    """把夜景对齐到白天：-> sources/raw/campus-dorm-night-<种子>-aligned.png"""
    src = ROOT / "sources" / "raw" / f"campus-dorm-night-{seed}.png"
    n = cv2.imread(str(src))
    h, w = n.shape[:2]
    pts = list(NIGHT_SHIFT)
    pts += [(x, y, 0, 0) for x in range(0, w + 1, 208) for y in (0, h, 620)]
    pts += [(x, y, 0, 0) for y in range(0, 621, 155) for x in (0, w)]
    p = np.array(pts, float)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wt = 1 / (np.sqrt((xx[..., None] - p[:, 0]) ** 2 + (yy[..., None] - p[:, 1]) ** 2) + 1e-3) ** 3
    dx = (wt * p[:, 2]).sum(-1) / wt.sum(-1)
    dy = (wt * p[:, 3]).sum(-1) / wt.sum(-1)
    out = cv2.remap(n, (xx + dx).astype(np.float32), (yy + dy).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    dst = src.with_name(f"campus-dorm-night-{seed}-aligned.png")
    cv2.imwrite(str(dst), out)
    print(dst.relative_to(ROOT))


def publish(seed):
    """定稿：把合成好的白天和夜景导出到 campus/，另存叠了框和标签的检查图。"""
    overlay = ROOT / "sources" / "overlay"
    overlay.mkdir(parents=True, exist_ok=True)
    for name in ("day", "night"):
        suffix = "-aligned" if name == "night" else ""
        img = Image.open(ROOT / "sources" / "raw" / f"campus-dorm-{name}-{seed}{suffix}.png").convert("RGB")
        img.save(ROOT / "campus" / f"{name}.webp", "WEBP", quality=85, method=6)
        cl.final_overlay(img, overlay / f"campus-{name}.png")


PROMPT = (
    "这是一张等距 45 度俯视的扁平矢量校园插画的局部，大部分已经画好，只有中间的六栋紫色屋顶的楼还是粗糙的草图。"
    "请把这六栋楼画完整，画风、线条、光影、配色和细节程度与图中其它建筑完全一致；其它部分保持完全不变，画面不要缩放和移动。\n"
    "- 六栋紫色平屋顶的长条楼是学生宿舍，左右各三栋，前后紧挨着排列：5 层，米白色外墙，每层有一排整齐的阳台和蓝色玻璃窗，阳台有浅色栏杆，少数阳台晾着衣服，淡紫色屋顶上有几台太阳能热水器和空调外机。每栋楼的位置、大小、高度、朝向、间距和现在完全一样，楼的数量不多也不少。\n"
    "- 两组宿舍楼中间的浅色直路从木桥一直通到最前面，路上空着。\n"
    "画面里没有任何人物，没有任何文字、字母和数字，没有公告栏。"
)


CROP = (434, 520, 1266, 1040)  # 只让模型画这一块（832×520），放大两倍画，免得它改动别处


def render(mode, seeds, denoise=0.7):
    """edit：编辑模型照草图画；i2i：文生图模型在草图上重画（denoise 越小越贴草图）。"""
    import scenes

    name = "sfb_campus_dorm_sketch.png"
    sketch().crop(CROP).resize((scenes.W, scenes.H), Image.LANCZOS).save(scenes.COMFY_INPUT / name)
    raw = ROOT / "sources" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for seed in seeds:
        graph = scenes.workflow(name, PROMPT, seed) if mode == "edit" else scenes.refine_workflow(name, PROMPT, seed, denoise)
        tag = "edit" if mode == "edit" else f"i2i{round(denoise * 100)}"
        out = raw / f"campus-dorm-{tag}-{seed}.png"
        out.write_bytes(scenes.comfy(name, PROMPT, seed, graph))
        print(out.relative_to(ROOT), flush=True)


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:]
    if cmd == "edit":
        render("edit", [int(x) for x in rest] or [1, 2, 3])
    elif cmd == "compose":
        compose(int(rest[0]))
    elif cmd == "night":
        night(int(rest[0]))
    elif cmd == "align":
        align_night(int(rest[0]))
    elif cmd == "publish":
        publish(int(rest[0]))
    elif cmd == "i2i":
        render("i2i", [int(x) for x in rest[1:]] or [1, 2, 3], float(rest[0]))
    else:
        {"sketch": sketch, "diagram": diagram}[cmd]()
