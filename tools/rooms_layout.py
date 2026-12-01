"""室内场景的布局：教室（阶梯教室）、斗地主社大厅（6 张牌桌）、牌桌近景、古诗词社活动室、广场近景、图书馆、绘画社活动室。等距视角，和校园全景一致。

  python tools/rooms_layout.py diagram [场景...]   白模示意图 -> sources/layouts/<场景>-diagram.png
  python tools/rooms_layout.py check [场景...]     检查座位和区域有没有出画面、有没有被挡住
  python tools/rooms_layout.py i2i 场景 0.7 [种子...]   按草图出图（图生图）
  python tools/rooms_layout.py decorate 场景 [种子...]  在定稿上局部加东西（斗地主社的墙面装饰、广场的公告栏、图书馆的书架），见 EDITS
  python tools/rooms_layout.py night [场景...]      在定稿上改颜色和灯光，做晚上的图 -> sources/raw/<场景>-night.png
  python tools/rooms_layout.py publish             导出 rooms/*.webp（含晚上的 *-night.webp）、检查用的叠图，写进清单的 rooms

房间在平面上是 0–1 的正方形。u 往屏幕右下走，v 往屏幕左下走，(0, 0) 是房间最里面的墙角。
两面后墙沿 u=0（左后墙）和 v=0（右后墙）立起来。
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "sources" / "layouts"
W, H = 1664, 1040
A = 780  # 平面边长 1 投影后的半宽
CX, Y0 = W / 2, 250  # 房间最里面墙角（地面）的位置
WALL = 220  # 墙上东西（黑板、窗户、牌匾）按这个高度摆（像素）
WALL_DRAW = 720  # 墙实际画多高：一直伸出画面顶上，不留白
EXT = 0.62  # 地板和墙往画面外多铺这么多（平面坐标），左右两角和下边都不留白
STEP = 7  # 阶梯教室每升一排的高度（像素）
FONT = "C:/Windows/Fonts/msyh.ttc"


def iso(u, v, z=0.0):
    return (CX + (u - v) * A, Y0 + (u + v) * A / 2 - z)


def rect(u, v, du, dv):
    return [(u, v), (u + du, v), (u + du, v + dv), (u, v + dv)]


def ellipse(u, v, r, n=36):
    return [(u + r * math.cos(t), v + r * math.sin(t)) for t in (2 * math.pi * i / n for i in range(n))]


# ---------------------------------------------------------------- 三个场景

def classroom():
    """阶梯教室：黑板在右后墙（v=0），讲台在黑板前，8 排长桌朝向黑板，越往后越高，中间一条过道。"""
    rows = []
    blocks = [(rect(0.38, 0.07, 0.24, 0.07), 0, 12, "#B98B5E")]  # 讲台
    halves = [(0.07, 0.46), (0.54, 0.93)]  # 过道左右两半
    for i in range(8):
        v = 0.30 + i * 0.085
        z = i * STEP
        if i:
            blocks.append((rect(0.03, v - 0.035, 0.94, 0.085), 0, z, "#CFC6B6"))  # 这一排的台阶（从地面砌上来，侧面看得见）
        blocks.append((rect(0.46, v - 0.035, 0.08, 0.085), z, 0.5, "#B5525A"))  # 这一排的过道红地毯
        for u0, u1 in halves:
            blocks.append((rect(u0, v, u1 - u0, 0.024), z, 11, "#C8915A"))  # 长桌
            n = 8 if u0 < 0.5 else 7  # 每排 15 个座位：左 8 右 7
            for k in range(n):
                cu = u0 + (u1 - u0) * (k + 0.5) / n
                blocks.append((rect(cu - 0.016, v + 0.036, 0.032, 0.028), z, 7, "#3F6FB5"))  # 椅子
            # 学生坐在桌子后面，头像底边落在这条线上；左右两半各一段
            a, b = iso(u0 + 0.01, v + 0.05, z + 6), iso(u1 - 0.01, v + 0.05, z + 6)
            rows.append([round(a[0]), round(a[1]), round(b[0]), round(b[1]), n])
    return {
        "label": "教室（阶梯教室）",
        "walls": {"left": "#EFE7DA", "right": "#F5EFE5"},
        "floor": "#C9A57E",
        "wallItems": [
            ("right", 0.24, 0.76, 0.22, 0.70, "#2F5D46"),  # 黑板
            ("right", 0.30, 0.70, 0.76, 0.98, "#F7F7F7"),  # 黑板上方卷起来的投影幕
            ("right", 0.84, 0.90, 0.60, 0.80, "#333333"),  # 挂钟
            ("right", 0.04, 0.16, 0.80, 0.95, "#E3E3E3"),  # 空调
        ],
        "windows": [("left", 0.12, 0.88)],
        "blocks": blocks,
        "ordered": True,  # 按加进去的顺序画（一排一排从后往前），不按远近排序
        "points": {"teacher": iso(0.50, 0.17, 0)},
        "rows": rows,
        "capacity": "8 排，每排左 8 右 7，共 120 个座位",
    }


def inv(x, y, z=0.0):
    """屏幕坐标 + 高度 -> 平面坐标。"""
    y = y + z
    d, s_ = (x - CX) / A, (y - Y0) * 2 / A
    return ((s_ + d) / 2, (s_ - d) / 2)


def chairs(seats, height, size=0.045):
    """在每个座位下面放一把椅子（草图里画出来，模型就不会自己多补椅子）。"""
    out = []
    for x, y in seats:
        u, v = inv(x, y, height)
        out.append((rect(u - size / 2, v - size / 2, size, size), 0, 9, "#8B5A2B"))
    return out


def _table(u, v, r, height, k=1.45):
    """圆牌桌的三个座位，按画面上的角度绕桌子放：0 左前、1 后、2 右前，相隔 120°。
    观战区在桌子正前方（画面下方）。返回（座位的屏幕坐标, 观战区的屏幕矩形）。"""
    cx, cy = iso(u, v, height)
    rx, ry = r * A * math.sqrt(2) * k, r * A * math.sqrt(2) / 2 * k
    seats = [(cx + rx * math.cos(math.radians(t)), cy - ry * math.sin(math.radians(t))) for t in (210, 90, 330)]
    w, h = rx * 1.3, ry * 0.7
    spect = (cx - w / 2, cy + ry * 1.25, w, h)
    return seats, spect


def club_hall():
    """社团活动中心里的斗地主活动室：6 张圆牌桌，2 排 × 3。"""
    blocks, seats, spectators = [], [], []
    r = 0.065
    for v in (0.32, 0.68):
        for u in (0.22, 0.50, 0.78):
            blocks.append((ellipse(u, v, r), 0, 14, "#2E7D4F"))
            s, sp = _table(u, v, r, 14)
            blocks += chairs(s, 14, 0.035)
            seats.append([[round(x), round(y)] for x, y in s])
            spectators.append(sp)
    return {
        "label": "斗地主社大厅（6 张牌桌）",
        "walls": {"left": "#EFE6D8", "right": "#F5EDE0"},
        "floor": "#D8B98F",
        "wallItems": [("right", 0.35, 0.65, 0.55, 0.80, "#D9B44A")],  # 社团牌匾
        "windows": [("left", 0.15, 0.85)],
        "blocks": blocks,
        "tables": seats,
        "spectatorAreas": spectators,
    }


def club_table():
    """斗地主牌桌近景：一张大圆桌，三个座位，桌前一块观战区。"""
    u, v, r = 0.50, 0.50, 0.20
    seats, spect = _table(u, v, r, 24, k=1.35)
    return {
        "label": "牌桌近景",
        "walls": {"left": "#EFE6D8", "right": "#F5EDE0"},
        "floor": "#D8B98F",
        "wallItems": [],
        "windows": [("left", 0.20, 0.80)],
        "blocks": [(ellipse(u, v, r), 0, 24, "#2E7D4F")] + chairs(seats, 24, 0.08),
        "points": {"pile": iso(u, v, 24)},
        "tables": [[[round(x), round(y)] for x, y in seats]],
        "spectatorAreas": [spect],
    }


def poetry_hall():
    """古诗词社的活动室：右后墙一块 Poemle 黑板，前面站着猜谜的；屋子中间一张长书案铺着长卷宣纸，后面一排人轮流往上写。"""
    blocks = []
    # 书案（沿 u 方向的长桌）和桌上的长卷宣纸
    blocks.append((rect(0.20, 0.52, 0.66, 0.12), 0, 26, "#7A4E2D"))
    blocks.append((rect(0.24, 0.545, 0.52, 0.07), 26, 1, "#FAF6EC"))
    blocks.append((rect(0.79, 0.55, 0.04, 0.04), 26, 4, "#333333"))  # 砚台
    # 书架、花架、盆栽
    blocks.insert(0, (rect(0.01, 0.80, 0.07, 0.16), 0, 140, "#9A6B3F"))
    blocks.insert(0, (rect(0.88, 0.02, 0.07, 0.05), 0, 26, "#5E8C4A"))
    blocks.insert(0, (rect(0.02, 0.05, 0.05, 0.05), 0, 30, "#5E8C4A"))
    blocks.insert(0, (rect(0.04, 0.24, 0.06, 0.20), 0, 18, "#6B4A2E"))  # 靠窗的琴桌
    blocks.insert(0, (rect(0.02, 0.62, 0.02, 0.16), 0, 120, "#C9B48A"))  # 靠墙的折屏
    blocks.append((rect(0.90, 0.80, 0.05, 0.05), 0, 60, "#4F7FA8"))  # 前右角的大青花瓷瓶
    # 黑板：右后墙 u 0.26–0.80；上面画一格一格的字格，示意 Poemle 的猜测
    board = ("right", 0.26, 0.80, 0.22, 0.95, "#2F5D50")
    cells = []
    cols, rows_ = 7, 5
    for r_ in range(rows_):
        for c in range(cols):
            a = 0.30 + c * 0.066
            z0 = 0.84 - (r_ + 1) * 0.13
            color = ["#6AAA64", "#C9B458", "#787C7E", "#E9E4D4"][(r_ * 3 + c * 5) % 4] if r_ < 3 else "#E9E4D4"
            cells.append(("right", a, a + 0.05, z0 + 0.02, z0 + 0.12, color))
    # 猜谜的站在黑板前；写字的站在书案后面一排
    guess = [iso(0.28, 0.07), iso(0.80, 0.07), iso(0.80, 0.30), iso(0.28, 0.30)]
    a, b = iso(0.25, 0.46), iso(0.83, 0.46)
    watch = [iso(0.30, 0.74), iso(0.80, 0.74), iso(0.80, 0.94), iso(0.30, 0.94)]
    return {
        "label": "古诗词社（Poemle 黑板 + 接龙写诗）",
        "walls": {"left": "#EFE6D8", "right": "#F5EDE0"},
        "floor": "#D8B98F",
        "wallItems": [board] + cells + [("left", 0.62, 0.70, 0.25, 1.0, "#F3EBD6"), ("left", 0.72, 0.80, 0.25, 1.0, "#F3EBD6")],  # 两幅挂轴
        "windows": [("left", 0.08, 0.56)],
        "blocks": blocks,
        "ordered": True,
        "rows": [[round(a[0]), round(a[1]), round(b[0]), round(b[1]), 8]],
        "areas": [guess],
        "watchAreas": [watch],
    }


def plaza():
    """广场近景（室外）：和校园全景里的广场一样，圆形铺装加同心圆纹，四条步道通出去，边上长椅、路灯和树（公告栏不进近景）。
    铺装几乎占满画面，草地只露出四个角。"""
    c, R = 0.37, 0.64  # 圆心（平面坐标，u = v = c）和半径
    blocks = []
    for k in range(8):  # 长椅，摆在铺装边上，避开四条步道
        t = math.radians(22.5 + k * 45)
        u, v = c + (R + 0.04) * math.cos(t), c + (R + 0.04) * math.sin(t)
        blocks.append((rect(u - 0.035, v - 0.017, 0.07, 0.034), 0, 12, "#9A6B3F"))
    for k in (1, 2, 3):  # 路灯：左、后、右三盏；正前方不放，免得挡住广场
        t = math.radians(45 + k * 90)
        u, v = c + (R + 0.08) * math.cos(t), c + (R + 0.08) * math.sin(t)
        blocks.append((rect(u - 0.007, v - 0.007, 0.014, 0.014), 0, 150, "#3B4250"))
    for t in (0, 90, 180, 270):  # 树，只在画面边上露一点
        for dt in (-28, 28):
            a = math.radians(45 + t + dt)
            u, v = c + (R + 0.22) * math.cos(a), c + (R + 0.22) * math.sin(a)
            blocks.append((ellipse(u, v, 0.05, 10), 0, 110, "#5E9C4A"))
    ring = lambda r: [iso(*p) for p in ellipse(c, c, r, 64)]
    area = [iso(*p) for p in ellipse(c, c, R * 0.9, 12)]
    w = 0.12  # 步道宽
    return {
        "label": "广场近景",
        "outdoor": True,
        "ground": "#9CCB6B",
        "paths": [rect(-2.0, c - w / 2, 5.0, w), rect(c - w / 2, -2.0, w, 5.0)],
        "disc": (ring(R), [ring(R * 0.66), ring(R * 0.40), ring(R * 0.14)]),
        "blocks": blocks,
        "areas": [area],
    }


def library():
    """图书馆：两面墙边是书架，后面两排独立书架；左前是阅览区（两张长桌，每张 6 把椅子），
    右边是咖啡区（右墙边吧台 + 4 张小圆咖啡桌，每张 2 把椅子，下面铺一块地毯）。"""
    blocks = []
    blocks.append((rect(0.03, 0.01, 0.52, 0.07), 0, 170, "#8A5A34"))  # 右后墙的靠墙书架
    blocks.append((rect(0.01, 0.60, 0.06, 0.38), 0, 150, "#8A5A34"))  # 左墙前半段的靠墙书架
    for v in (0.14, 0.27):  # 后面两排独立书架（沿 u 方向）
        blocks.append((rect(0.10, v, 0.30, 0.05), 0, 95, "#9A6B3F"))
    blocks.append((rect(0.64, 0.02, 0.33, 0.10), 0, 34, "#6B4A2E"))  # 咖啡吧台
    blocks.append((rect(0.70, 0.04, 0.05, 0.05), 34, 20, "#4A4A4A"))  # 咖啡机
    reading, cafe = [], []
    for u0 in (0.15, 0.40):  # 阅览长桌（沿 v 方向），两边各 3 把椅子
        blocks.append((rect(u0, 0.50, 0.10, 0.44), 0, 22, "#C8915A"))
        for v in (0.58, 0.72, 0.86):
            for cu in (u0 - 0.035, u0 + 0.135):
                blocks.append((rect(cu - 0.022, v - 0.022, 0.044, 0.044), 0, 10, "#3F6FB5"))
                reading.append(iso(cu, v, 30))
    for u, v in ((0.70, 0.34), (0.90, 0.50), (0.70, 0.66), (0.90, 0.82)):  # 小圆咖啡桌，每张 3 把椅子：后、左前、右前
        blocks.append((ellipse(u, v, 0.045), 0, 20, "#E8D2A8"))
        seats, _ = _table(u, v, 0.045, 0, k=1.6)
        for x, y in seats:
            cu, cv = inv(x, y)
            blocks.append((ellipse(cu, cv, 0.025, 12), 0, 10, "#B5525A"))
            cafe.append(iso(cu, cv, 28))
    rug = [(0.60, 0.22), (1.02, 0.22), (1.02, 0.96), (0.60, 0.96)]
    return {
        "label": "图书馆（阅览区 12 座 + 咖啡区 12 座）",
        "walls": {"left": "#EFE6D8", "right": "#F5EDE0"},
        "floor": "#C9A57E",
        "aisle": (rug, "#D8C3A0"),
        "wallItems": [("right", 0.66, 0.94, 0.45, 0.85, "#3B3B3B")],  # 吧台上方的菜单黑板（不写字）
        "windows": [("left", 0.08, 0.52)],
        "blocks": blocks,
        "seatGroups": {"reading": reading, "cafe": cafe},
    }


def art_room():
    """绘画社活动室，两块活动区：
    - 写生区：静物台靠左，画架排成两道弧面朝它，每个画架后面一张小凳，学生坐凳子上，画布朝着学生（也朝着看图的人）。
    - 赏画区：右后墙正中挂一幅大画，画前铺一块地毯，学生站着看画、点评。"""
    c = (0.22, 0.44)
    blocks = [(ellipse(*c, 0.08), 0, 30, "#E9E1D2"), (ellipse(*c, 0.025, 12), 30, 26, "#4F7FA8")]  # 静物台和花瓶
    blocks.append((rect(0.01, 0.02, 0.07, 0.20), 0, 90, "#9A6B3F"))  # 左后角的颜料柜
    blocks.append((rect(0.88, 0.02, 0.10, 0.08), 0, 36, "#A7B4BE"))  # 右墙前头的洗笔池
    gallery = [(0.36, 0.06), (0.80, 0.06), (0.80, 0.24), (0.36, 0.24)]  # 赏画区的地毯
    seats, canvases = [], []
    for r, n in ((0.26, 5), (0.52, 10)):
        for k in range(n):
            t = math.radians(-10 + 112 * (k + 0.5) / n)
            du, dv = math.cos(t), math.sin(t)
            eu, ev = c[0] + r * du, c[1] + r * dv  # 画架
            tu, tv = -dv, du  # 画布的横向
            w, d = 0.035, 0.006
            panel = [(eu + s * w * tu + q * d * du, ev + s * w * tv + q * d * dv) for s, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            blocks.append((panel, 22, 46, "#FAFAF5"))
            blocks.append((rect(eu - 0.006, ev - 0.006, 0.012, 0.012), 0, 22, "#9A6B3F"))  # 画架腿
            su, sv = eu + 0.055 * du + 0.04 * tu, ev + 0.055 * dv + 0.04 * tv  # 小凳，在画架后面偏一点，人不挡画布
            blocks.append((ellipse(su, sv, 0.018, 10), 0, 14, "#C8915A"))
            seats.append(iso(su, sv, 30))
            face = [iso(eu + s * w * tu + d * du, ev + s * w * tv + d * dv, z) for s, z in ((-1, 68), (1, 68), (1, 22), (-1, 22))]
            canvases.append(face)
    return {
        "label": "绘画社（写生区 15 个画架 + 赏画区）",
        "walls": {"left": "#A9C2A8", "right": "#C9785A"},  # 左墙灰绿色，右墙红砖
        "floor": "#CBB08A",
        "wallItems": [
            ("right", 0.36, 0.80, 0.28, 0.92, "#B8893E"), ("right", 0.38, 0.78, 0.62, 0.88, "#9FD0EE"),  # 画框和一幅挂起来的大画：天、
            ("right", 0.38, 0.78, 0.46, 0.62, "#5E8C6A"), ("right", 0.38, 0.78, 0.32, 0.46, "#4F8FC0"),  # 远山、湖水
            ("right", 0.66, 0.74, 0.32, 0.66, "#E79AB8"),  # 湖边开花的树
            ("left", 0.03, 0.25, 0.50, 0.95, "#C49A6C"),  # 颜料柜上方的软木板，钉着学生的小画
        ],
        "aisle": (gallery, "#4F6E9A"),
        "watchAreas": [[iso(u, v) for u, v in gallery]],
        "windows": [("left", 0.30, 0.80)],
        "blocks": blocks,
        "seatGroups": {"easels": seats},
        "canvases": canvases,
        "canvasArt": canvases,
    }


def screen_box(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


SCENES = {"classroom": classroom, "ddz-hall": club_hall, "ddz-table": club_table, "poetry-hall": poetry_hall, "plaza": plaza, "library": library, "art-room": art_room}


# ---------------------------------------------------------------- 画图

def wall_poly(side, a, b, z0, z1):
    if side == "right":  # 沿 v=0，u 从 a 到 b
        return [iso(a, 0, z0), iso(b, 0, z0), iso(b, 0, z1), iso(a, 0, z1)]
    return [iso(0, a, z0), iso(0, b, z0), iso(0, b, z1), iso(0, a, z1)]  # 沿 u=0


def prism(g, poly, base, height, color):
    bottom = [iso(u, v, base) for u, v in poly]
    top = [iso(u, v, base + height) for u, v in poly]
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        g.polygon([bottom[i], bottom[j], top[j], top[i]], fill=shade(color), outline="#8C8C8C")
    g.polygon(top, fill=color, outline="#8C8C8C")


def shade(hex_color, k=0.82):
    r, gg, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"#{int(r * k):02X}{int(gg * k):02X}{int(b * k):02X}"


def screen_rect(poly):
    pts = [iso(u, v) for u, v in poly]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w, h = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2
    return (cx - w / 2, cy - h / 2, w, h)


def draw(name, d, labels=True, markers=True):
    img = Image.new("RGB", (W, H), "#FFFFFF")
    g = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 22)
    e = 1 + EXT
    if d.get("outdoor"):
        g.rectangle([0, 0, W, H], fill=d["ground"])
        for p in d["paths"]:
            g.polygon([iso(u, v) for u, v in p], fill="#E8DCC0")
        outer, inner = d["disc"]
        g.polygon(outer, fill="#EFE3C8", outline="#B9A887")
        for r_ in inner:
            g.polygon(r_, outline="#B9A887")
        return draw_rest(name, d, g, img, font, labels, markers)
    g.polygon(wall_poly("left", 0, e, 0, WALL_DRAW), fill=d["walls"]["left"])
    g.polygon(wall_poly("right", 0, e, 0, WALL_DRAW), fill=d["walls"]["right"])
    g.line([iso(0, 0), iso(0, 0, WALL_DRAW)], fill="#C9C2B6", width=2)  # 墙角
    g.polygon([iso(0, 0), iso(e, 0), iso(e, e), iso(0, e)], fill=d["floor"])
    for side in ("left", "right"):  # 踢脚线
        g.polygon(wall_poly(side, 0, e, 0, 8), fill=shade(d["walls"][side], 0.85))
    if "aisle" in d:
        poly, color = d["aisle"]
        g.polygon([iso(u, v) for u, v in poly], fill=color)
    for side, a, b in d.get("windows", []):
        n = 3
        for k in range(n):
            s = a + (b - a) * k / n + 0.03
            e = a + (b - a) * (k + 1) / n - 0.03
            g.polygon(wall_poly(side, s, e, WALL * 0.3, WALL * 0.85), fill="#BFE3F5", outline="#8FB8CC")
    for side, a, b, z0, z1, color in d.get("wallItems", []):
        g.polygon(wall_poly(side, a, b, WALL * z0, WALL * z1), fill=color, outline="#555555")
    return draw_rest(name, d, g, img, font, labels, markers)


def draw_rest(name, d, g, img, font, labels, markers):
    order = d["blocks"] if d.get("ordered") else sorted(d["blocks"], key=lambda b: sum(u + v for u, v in b[0]) / len(b[0]))
    for poly, base, height, color in order:
        prism(g, poly, base, height, color)
    for k, face in enumerate(d.get("canvasArt", [])):  # 画布上画了一半的画：上半截天色、下半截地色，中间一团花或水果
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = face  # 左上、右上、右下、左下
        lerp = lambda s_, t: (x0 + (x1 - x0) * s_ + (x3 - x0) * t, y0 + (y1 - y0) * s_ + (y3 - y0) * t)
        sky, ground, blob_ = [("#8EC5E8", "#7DB65A", "#E85A4F"), ("#F2C14E", "#6A4C9C", "#3E8EDE"), ("#F4A261", "#2A9D8F", "#E76F51")][k % 3]
        done = 0.55 + 0.35 * ((k * 7) % 5) / 4  # 画到哪儿了：右边留一截白底
        quad = lambda s0, s1, t0, t1: [lerp(s0, t0), lerp(s1, t0), lerp(s1, t1), lerp(s0, t1)]
        g.polygon(quad(0.06, done, 0.08, 0.55), fill=sky)
        g.polygon(quad(0.06, done, 0.55, 0.92), fill=ground)
        g.polygon(quad(0.25, 0.45, 0.30, 0.70), fill=blob_)
    if not markers:
        return img
    red = "#E5484D"
    for row in d.get("rows", []):
        g.line(row[:4], fill=red, width=4)
    for seats in d.get("tables", []):
        for i, (x, y) in enumerate(seats):
            rr = 16 if name == "ddz-hall" else 34
            g.ellipse([x - rr, y - rr, x + rr, y + rr], outline=red, width=3)
            if labels:
                g.text((x - 6, y - 14), str(i), font=font, fill=red)
    for sp in d.get("spectatorAreas", []):
        x, y, w, h = sp
        g.rectangle([x, y, x + w, y + h], outline="#2B7FFF", width=3)
    for poly in d.get("areas", []):
        g.line(poly + poly[:1], fill=red, width=4)
    for poly in d.get("watchAreas", []):
        g.line(poly + poly[:1], fill="#2B7FFF", width=4)
    for i, (group, seats) in enumerate(d.get("seatGroups", {}).items()):
        color = (red, "#2B7FFF")[i % 2]
        for x, y in seats:
            g.ellipse([x - 20, y - 20, x + 20, y + 20], outline=color, width=3)
    for face in d.get("canvases", []):
        g.line(face + face[:1], fill="#2B7FFF", width=2)
    for key, (x, y) in d.get("points", {}).items():
        rr = 30 if key == "teacher" else 18
        g.ellipse([x - rr, y - rr * 2, x + rr, y], outline=red if key == "teacher" else "#2B7FFF", width=4)
    if labels:
        g.rounded_rectangle([20, 20, 20 + g.textlength(d["label"], font=font) + 24, 56], radius=16, fill="#1F2937")
        g.text((32, 24), d["label"], font=font, fill="#FFFFFF")
    return img


def diagram(names):
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        out = OUT / f"{name}-diagram.png"
        draw(name, SCENES[name]()).save(out)
        print(out.relative_to(ROOT))


def check(names):
    bad = []
    for name in names:
        d = SCENES[name]()
        pts = [(x, y) for row in d.get("rows", []) for x, y in (row[0:2], row[2:4])]
        pts += [tuple(p) for seats in d.get("tables", []) for p in seats]
        pts += list(d.get("points", {}).values())
        pts += [p for seats in d.get("seatGroups", {}).values() for p in seats]
        for x, y in pts:
            if not (30 <= x <= W - 30 and 30 <= y <= H - 30):
                bad.append(f"{name}: 点 ({x:.0f}, {y:.0f}) 太靠近画面边缘")
        for sp in d.get("spectatorAreas", []):
            x, y, w, h = sp
            if x < 0 or y < 0 or x + w > W or y + h > H:
                bad.append(f"{name}: 观战区出了画面")
        img = draw(name, d, labels=False)
        white = sum(1 for p in img.get_flattened_data() if p == (255, 255, 255))
        if white:
            bad.append(f"{name}: 画面里还有 {white} 个空白像素")
    print("\n".join(bad) or "全部在画面里，画面也没有留白")
    return not bad


# ---------------------------------------------------------------- 出图

STYLE = (
    "画风是商业图库里常见的等距扁平矢量插画（和学校全景图同一个风格）：色块干净平整，物体有清晰的明暗两个侧面，"
    "小细节丰富，配色清新明亮，室内光线柔和温暖。画面里没有任何人物，没有任何文字、字母和数字。"
)
KEEP = (
    "请严格按照这张等距草图的构图画：墙、地板、每件家具的位置、大小、形状和朝向都和草图完全一样，视角也一样（等距 45 度俯视），"
    "房间要和草图一样大：两面墙一直延伸到画面最上边，地板一直铺到画面的左边、右边和下边，画面四个角都是墙或地板，"
    "绝对不要把房间画小，不要画房间外面的空白、底色或地基边缘。"
)
PROMPTS = {
    "classroom": (
        "把这张草图画成一间温馨明亮的大学阶梯教室。右边那面墙上深绿色的是一块大黑板（黑板上空白，不写字），黑板上方是卷起来的白色投影幕，"
        "黑板右边有一个挂钟，墙角上方有一台空调。黑板前棕色的是老师的木制讲台，讲台上有一台笔记本电脑、一个话筒和一个水杯。"
        "左边那面墙上浅蓝色的是三扇大窗户，窗外是蓝天和绿树，阳光斜斜地照进来，窗台上有小盆栽。"
        "地面是一级一级往后升高的阶梯，每一级的侧面清楚可见；每一级上有一排长长的木制课桌，课桌后面是一排蓝色的座椅，座椅上是空的。"
        "中间一条铺着红地毯的过道把每排分成左右两半。课桌上零星放着书、笔记本和笔。墙上挂着几张彩色的学科海报（海报上不写字），屋顶有一排排吸顶灯。"
    ),
    "ddz-hall": (
        "把这张草图画成学校社团活动中心里一间温馨的棋牌活动室。右边那面墙上金色的是一块空白的木牌匾（牌匾上不写字），"
        "墙边有书架、桌游柜和绿植。左边那面墙上浅蓝色的是三扇大窗户。"
        "地上六个深绿色的圆形是六张铺着绿色绒布的圆牌桌，每张桌上放着几叠扑克牌和筹码。每张桌子周围只有三把空着的木椅：左边一把、后面一把、右边一把，"
        "桌子正前方（靠近画面下方的一侧）没有椅子，空着留给观战的人站。木地板，屋顶有暖色的吊灯。"
    ),
    "poetry-hall": (
        "把这张草图画成学校社团活动中心里一间古色古香的古诗词社活动室，处处是笔墨和古风的装饰。"
        "右边那面墙上深绿色的是一块大黑板，黑板上画着一格一格的方格，像一个猜诗句的字谜游戏：前三行的方格分别涂成绿色、黄色和灰色，下面两行是空的白格子，格子里都不写字。"
        "黑板上沿挂一条红色的中式流苏装饰，黑板槽里放着粉笔。"
        "屋子中间棕色的长条是一张红木长书案，桌面上铺开一长卷白色宣纸，宣纸上已经写了几列淡淡的、看不清的墨迹，像大家轮流往上接着写诗；"
        "书案右端放着砚台、墨锭、笔架（上面挂着几支毛笔）和一个笔洗，书案上还压着铜镇纸。"
        "左边那面墙上浅蓝色的是三扇中式木格花窗，窗下一张矮琴桌上放着一张古琴和一个小香炉；"
        "窗户右边挂着两幅竖长的山水画和书法挂轴（只画墨色的山水和看不清的墨迹）。前面靠墙立着一扇画着水墨山水的折屏。"
        "左后角是一个装满线装书和卷轴的木书架；墙角有文竹、兰花和一盆小松树盆景；前右角立着一个大青花瓷瓶，里面插着卷轴。"
        "屋顶挂着几盏暖色的中式宫灯，地上是木地板，靠墙铺一块素色地毯。"
    ),
    "plaza": (
        "把这张草图画成一所学校校园中心的圆形广场，晴天白天，阳光明亮。中间浅米色的大椭圆是圆形石材铺装广场，"
        "地面上有一圈圈同心圆的浅色石缝纹样和放射状的分格线，像校园全景图里的广场一样，地面干净空旷。"
        "四条浅色的步道从广场斜着通向画面四个方向。广场边缘一圈棕色的小块是木制长椅，深色细柱是黑色的复古路灯，"
        "绿色的圆柱是修剪整齐的圆冠小树，周围是平整的绿色草坪，草坪上点缀几簇小花丛。"
    ),
    "library": (
        "把这张草图画成学校里一间温馨明亮的图书馆。右后墙左半段和左墙前半段棕色的高块是很高的开放式木书架，没有柜门，从上到下每一层都塞满五颜六色的书；"
        "后面两排矮一些的棕色长块是双面的开放式独立书架，每一层也都塞满了书，书架侧面靠着小梯子。左边墙上浅蓝色的是三扇大窗户，窗外是蓝天和绿树，阳光照进来。"
        "左前方两张浅棕色的长条是木制阅览长桌，桌上有绿色的台灯、摊开的书和几摞书，每张桌子两边各三把蓝色软垫木椅（每张桌子一共六把），椅子上是空的。"
        "右边是咖啡角：右墙边深棕色的长块是咖啡吧台，台上有一台咖啡机、几个杯子和一小盘点心，吧台上方的墙上挂着一块空白的小黑板菜单（不写字）；"
        "浅色地毯上是四张浅色的小圆咖啡桌，桌上放着咖啡杯，每张桌子周围三把红色的圆软椅，椅子上是空的。"
        "角落里有绿植，屋顶挂着暖色的吊灯，木地板。"
    ),
    "art-room": (
        "把这张草图画成学校社团活动中心里一间明亮的绘画社活动室。"
        "左边那片是写生区：中间偏左浅色的圆台是静物台，上面铺着白色桌布，放着一个蓝色花瓶插着鲜花、一盘苹果和橙子、一个白色石膏几何体。"
        "静物台周围白色的方块是十五个木画架，每个画架上夹着一块画布，每块画布上都已经画了一半的彩色写生：鲜艳的颜料笔触画出花瓶、鲜花和水果的轮廓，"
        "每块画的颜色和进度都不一样；画架的横档上放着调色板和几支画笔，有的凳子旁边放着颜料管；每个画架旁边放着一张空着的圆木凳。"
        "右边那面墙是暖红色的砖墙，正中金色的长框是一幅已经完成的、色彩鲜艳的风景油画（蓝天白云、远山、湖水和岸边开花的树），"
        "用两根细挂绳从墙顶的黑色挂画轨上挂下来，画框上方有一盏小射灯照着它；"
        "大画前面的地上铺着一块深蓝色的长方形地毯，和木地板明显区分开，是站着看画的地方，地毯上什么都不放。"
        "左边那面墙刷成柔和的灰绿色，下半截是浅色木护墙板，墙上浅蓝色的是三扇大窗户，阳光照进来；"
        "左后角棕色的柜子是颜料柜，上面摆着颜料管、调色盘、笔筒和石膏像，柜子上方的墙上是一块软木板，钉满了学生画的小幅彩色画和速写；"
        "墙上还零星挂着几幅小画，墙顶拉着一串彩色小旗。右边墙角灰色的是洗笔池，上面插着刷子。"
        "地板上有几点颜料的痕迹，屋顶有明亮的吸顶灯。"
    ),
    "ddz-table": (
        "把这张草图画成学校棋牌活动室里一张斗地主牌桌的近景。中间深绿色的大圆是一张铺着绿色绒布的圆牌桌，"
        "桌面正中间摊开一小叠扑克牌，桌边放着几摞彩色筹码和一个计分小本子。桌子周围一共只有三把空着的木椅：左边一把、后面一把、右边一把，"
        "桌子正前方（靠近画面下方的一侧）没有椅子，一共只有三把椅子，不要画第四把，前面空着留给观战的人站。左边墙上浅蓝色的是三扇窗户，墙边有绿植和小柜子，木地板，桌子正上方有一盏暖色的吊灯。"
    ),
}


def sketch(name):
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{name}-sketch.png"
    draw(name, SCENES[name](), labels=False, markers=False).save(out)
    return out


def render(name, seeds):
    sys.path.insert(0, str(Path(__file__).parent))
    import scenes

    sk = sketch(name)
    image = f"sfb_room_{name}.png"
    scenes.COMFY_INPUT.mkdir(parents=True, exist_ok=True)
    (scenes.COMFY_INPUT / image).write_bytes(sk.read_bytes())
    raw = ROOT / "sources" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    prompt = KEEP + PROMPTS[name] + (STYLE.replace("室内光线柔和温暖", "阳光明亮") if name == "plaza" else STYLE)
    for seed in seeds:
        out = raw / f"{name}-flat-{seed}.png"
        out.write_bytes(scenes.comfy(image, prompt, seed))
        print(out.relative_to(ROOT), flush=True)


def render_i2i(name, seeds, denoise):
    """从草图本身出发重画（图生图）：铺色和构图跟着草图走，房间不会被画小。"""
    sys.path.insert(0, str(Path(__file__).parent))
    import scenes

    sk = sketch(name)
    image = f"sfb_room_{name}.png"
    (scenes.COMFY_INPUT / image).write_bytes(sk.read_bytes())
    prompt = PROMPTS[name].replace("把这张草图画成", "") + (STYLE.replace("室内光线柔和温暖", "阳光明亮") if name == "plaza" else STYLE)
    raw = ROOT / "sources" / "raw"
    for seed in seeds:
        out = raw / f"{name}-i2i{int(denoise * 100)}-{seed}.png"
        out.write_bytes(scenes.comfy(image, prompt, seed, scenes.refine_workflow(image, prompt, seed, denoise)))
        print(out.relative_to(ROOT), flush=True)


# ---------------------------------------------------------------- 在定稿上局部加东西

# 只改画面的一块：把这一块（16:10）放大交给 Qwen-Image-Edit，按没改的地方校正颜色，再只把 mask 里的部分贴回去。
# 牌桌、椅子、座位都在 mask 外面，所以清单坐标不用重量。
# mask 是贴回去的范围（整张图的像素坐标），墙上的装饰就是“墙和地板交界线以上”。
EDITS = {
    "library": {
        "base": "sources/raw/library-i2i70-6.png",
        "crop": (0, 0, 1664, 1040),
        "mask": [(785, 85), (1265, 285), (1265, 500), (1205, 500), (1025, 410), (790, 300)],  # 右后墙的大柜子
        # 只贴回书架（提示词里第二处改动没用上）。最里面那张咖啡桌只有两把椅子：模型补的那把颜色不对，改成把中间那张桌子后面的椅子原样复制过去（同样在桌子后面）。
        # (源框 x0, y0, x1, y1), 平移 (dx, dy), 保留目标原样的框（前面那把椅子）
        "clone": [((1128, 712, 1186, 792), (43, -160), (1187, 618, 1245, 698))],
        "prompt": (
            "这是学校图书馆的等距扁平插画。请只改两处："
            "一、右后墙那排关着柜门的高大木柜，改成没有柜门的开放式书架，从上到下每一层都塞满五颜六色的书，书架的位置、大小和轮廓不变；"
            "二、右边地毯上最里面那张小圆咖啡桌现在只有两把红色圆软椅，在桌子后面再加一把一样的红色圆软椅，让这张桌子一共有三把椅子。"
            "其它所有东西（阅览桌、蓝色椅子、窗户、独立书架、吧台、别的咖啡桌和椅子、地毯、吊灯）保持完全不变，画面不要缩放和移动，画风与原图一致。"
        ),
    },
    "plaza": {
        "base": "sources/raw/plaza-i2i70-1.png",
        "crop": (1248, 0, 1664, 260),
        "feather": 10,
        "mask": [(1375, 0), (1664, 0), (1664, 76), (1545, 138), (1375, 222)],  # 只到步道上沿，左边让开树影
        "prompt": (
            "在这张等距扁平插画的草地正中间加一块学校的公告栏：两根木头立柱撑着一块带木框的白色展板，展板上钉着几张彩色的通知纸"
            "（红、黄、蓝、绿的小方块，纸上不写字），公告栏在草地上投下一点影子。公告栏立在草地上，不要压到步道。"
            "其它部分（草地、步道、花丛、广场铺装）保持完全不变，画风、线条和配色与原图一致，画面不要缩放和移动。"
        ),
    },
    "ddz-hall": {
        "base": "sources/raw/club-hall-i2i70-1.png",
        "crop": (0, 0, 1664, 1040),
        "mask": [(0, 0), (1664, 0), (1664, 655), (830, 244), (0, 655)],
        "prompt": (
            "这是学校斗地主社的牌桌活动室。请只在两面墙上增加斗地主和扑克牌风格的装饰："
            "左边墙上三扇窗户之间和上方，挂几幅放大的扑克牌装饰画（牌面只画大大的黑桃、红心、梅花、方块花色和一张小丑牌的图案），"
            "墙的上沿拉一串三角彩旗，彩旗上印着黑桃、红心、梅花、方块；右边墙上金色牌匾的两侧挂几个扑克筹码造型的圆形挂饰和扇形展开的一手牌装饰。"
            "牌上和墙上不写任何字母、数字和文字。地板、牌桌、椅子、窗户、书架、柜子、绿植、吊灯和牌匾都保持完全不变，画面不要缩放和移动，画风与原图一致。"
        ),
    },
    "ddz-table": {
        "base": "sources/raw/club-table-i2i70-1-3chairs-2.png",
        "crop": (0, 0, 1664, 1040),
        "mask": [(0, 0), (1664, 0), (1664, 640), (838, 228), (0, 640)],
        "extra": [(1440, 400), (1590, 400), (1590, 610), (1440, 610)],  # 模型在右墙根添了个小柜子，整个留下
        "prompt": (
            "这是学校斗地主社里一张牌桌的近景。请只在两面墙上增加斗地主和扑克牌风格的装饰："
            "左边墙上窗户的上方拉一串三角彩旗，彩旗上印着黑桃、红心、梅花、方块；窗户之间挂两幅放大的扑克牌装饰画（牌面只画大大的花色图案和一张小丑牌）；"
            "右边墙上挂一幅扇形展开的一手牌装饰画、几个扑克筹码造型的圆形挂饰，小柜子上放一副扑克牌和一摞筹码。"
            "牌上和墙上不写任何字母、数字和文字。地板、牌桌、椅子、窗户、绿植、吊灯和小柜子都保持完全不变，画面不要缩放和移动，画风与原图一致。"
        ),
    },
}


def decorate(name, seeds):
    """按 EDITS[name] 在定稿上局部加东西 -> sources/raw/<name>-deco-<种子>.png"""
    import numpy as np
    from PIL import ImageFilter

    sys.path.insert(0, str(Path(__file__).parent))
    import scenes

    e = EDITS[name]
    base = Image.open(ROOT / e["base"]).convert("RGB")
    box = e["crop"]
    crop = base.crop(box)
    image = f"sfb_edit_{name}.png"
    crop.resize((W, H), Image.LANCZOS).save(scenes.COMFY_INPUT / image)
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(e["mask"], fill=255)
    if "extra" in e:
        ImageDraw.Draw(mask).polygon(e["extra"], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(e.get("feather", 3)))
    for seed in seeds:
        raw_path = ROOT / "sources" / "raw" / f"{name}-deco-{seed}-raw.png"
        if not raw_path.exists():  # 模型原样的输出留着，改 mask 时不用重跑
            raw_path.write_bytes(scenes.comfy(image, e["prompt"], seed))
        raw = Image.open(raw_path).convert("RGB")
        patch = raw.resize(crop.size, Image.LANCZOS)
        # 用 mask 外面（没打算改的地方）拟合一个线性颜色校正，让贴回去的部分和原图颜色一致
        a = np.asarray(patch, float).reshape(-1, 3)
        b = np.asarray(crop, float).reshape(-1, 3)
        keep = np.asarray(mask.crop(box), float).reshape(-1) < 8
        X = np.c_[a[keep], np.ones(keep.sum())]
        coef, *_ = np.linalg.lstsq(X, b[keep], rcond=None)
        fixed = np.clip(np.c_[a, np.ones(len(a))] @ coef, 0, 255).reshape(crop.size[1], crop.size[0], 3).astype(np.uint8)
        out = base.copy()
        full = base.copy()
        full.paste(Image.fromarray(fixed), box[:2])
        out = Image.composite(full, base, mask)
        for (x0, y0, x1, y1), (dx, dy), keep in e.get("clone", []):  # 从图上别处原样复制一件东西（只取红色的椅面和深色的椅腿）
            src = np.asarray(out.crop((x0, y0, x1, y1))).astype(int)
            r_, g_, b_ = src[..., 0], src[..., 1], src[..., 2]
            alpha = (r_ - g_ > 60) | ((r_ < 130) & (g_ < 100) & (b_ < 90))
            dst_box = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
            yy, xx = np.mgrid[dst_box[1]:dst_box[3], dst_box[0]:dst_box[2]]
            alpha &= ~((xx >= keep[0]) & (xx < keep[2]) & (yy >= keep[1]) & (yy < keep[3]))
            cur = np.asarray(out.crop(dst_box)).copy()
            cur[alpha] = src[alpha]
            out.paste(Image.fromarray(cur.astype(np.uint8)), dst_box[:2])
        dst = ROOT / "sources" / "raw" / f"{name}-deco-{seed}.png"
        out.save(dst)
        print(dst.relative_to(ROOT), flush=True)


# ---------------------------------------------------------------- 定稿插画上的实测坐标

# 定稿插画（像素坐标，画面 1664×1040）。模型没有完全照草图画，所以清单以这里为准。
FINAL = {
    "classroom": "sources/raw/classroom-i2i70-1.png",
    "ddz-hall": "sources/raw/ddz-hall-deco-2.png",  # club-hall-i2i70-1 加了墙面装饰
    "ddz-table": "sources/raw/ddz-table-deco-2.png",  # club-table-i2i70-1-3chairs-2 加了墙面装饰
    "poetry-hall": "sources/raw/poetry-hall-i2i70-2.png",
    "plaza": "sources/raw/plaza-deco-1.png",  # plaza-i2i70-1 加了公告栏
    "library": "sources/raw/library-deco-2.png",  # library-i2i70-6 右后墙的柜子改成书架，最里面那张咖啡桌补了一把椅子
    "art-room": "sources/raw/art-room-i2i60-26.png",
}

# 教室：每排椅子的中心线（按蓝色椅子自动检测，见 detect_rows），头像中心沿线均匀排开。
CLASSROOM_ROWS = [
        (620, 416, 872, 542, 8),  # 第 1 排左半
        (547, 435, 818, 570, 8),  # 第 2 排左半
        (503, 467, 769, 600, 8),  # 第 3 排左半
        (452, 500, 717, 632, 8),  # 第 4 排左半
        (379, 521, 661, 662, 8),  # 第 5 排左半
        (317, 550, 606, 694, 8),  # 第 6 排左半
        (252, 576, 535, 717, 8),  # 第 7 排左半
        (187, 601, 472, 744, 8),  # 第 8 排左半
        (1016, 590, 1262, 713, 7),  # 第 1 排右半
        (966, 625, 1207, 746, 7),  # 第 2 排右半
        (911, 660, 1149, 778, 7),  # 第 3 排右半
        (852, 692, 1090, 811, 7),  # 第 4 排右半
        (793, 726, 1028, 844, 7),  # 第 5 排右半
        (728, 756, 971, 878, 7),  # 第 6 排右半
        (646, 773, 913, 906, 7),  # 第 7 排右半
        (578, 797, 851, 934, 7),  # 第 8 排右半
]
CLASSROOM_TEACHER = (1130, 400)  # 讲台后面

# 斗地主社大厅：6 张桌子的中心（按绿色桌面检测）。每张桌子的椅子摆法一样：左后、右后、左前，右前方空着给观战的人。
HALL_TABLES = [(750, 434), (963, 548), (480, 579), (1187, 668), (692, 694), (915, 810)]
HALL_SEATS = [(-95, -18), (68, -22), (-90, 50)]  # 相对桌子中心：0 左后、1 右后、2 左前
HALL_SPECTATORS = (20, 62, 80, 34)  # 相对桌子中心的观战区 [dx, dy, 宽, 高]

# 牌桌近景：0 左、1 后、2 右。
TABLE_SEATS = [(555, 630), (835, 470), (1120, 625)]
TABLE_PILE = (835, 590)
TABLE_SPECTATORS = (690, 815, 290, 70)

# 古诗词社：书案后面一条站着轮流写的（接龙写诗），黑板前的地毯上站着猜的（Poemle）。
# 两块都是凸多边形；board 是黑板、paper 是书案上的宣纸（四个角），以后要在上面叠字时用。
POETRY_ZONES = {
    "jielong": [(600, 520), (1000, 700), (1060, 660), (660, 480)],
    "poemle": [(805, 505), (1015, 400), (1330, 558), (1125, 668)],
}
POETRY_BOARD = [(1028, 132), (1460, 343), (1455, 510), (1020, 298)]
POETRY_PAPER = [(570, 548), (898, 672), (880, 700), (560, 575)]

# 广场近景：圆形铺装（中心 833, 537，半轴 706×352）往里收一圈，下沿截在正前方那盏路灯上面。
PLAZA_CENTER, PLAZA_AXES, PLAZA_BOTTOM = (833, 537), (706, 352), 765

# 图书馆：阅览区 11 把蓝椅子（模型少画了一把），咖啡区 3 张小圆桌各 3 把红椅子（模型少画了一张桌子）。头像中心在椅子上。
LIBRARY_SEATS = {
    "reading": [(235, 605), (322, 555), (440, 495), (400, 680), (435, 708), (505, 625), (540, 650), (605, 570), (585, 770), (680, 728), (777, 672)],
    "cafe": [(836, 905), (931, 836), (960, 899), (1064, 791), (1104, 599), (1160, 725), (1192, 789), (1203, 565), (1216, 636)],
}

# 绘画社：写生区 15 张凳子（里圈 5、外圈 10，从左到右），头像中心在凳子上方；赏画区是大画前的地毯；painting 是大画（画框四个角），可以点。
ART_EASELS = [
    (384, 608), (484, 652), (612, 672), (744, 668), (866, 648),
    (138, 672), (214, 720), (314, 764), (418, 792), (546, 812), (664, 812), (786, 812), (910, 792), (1020, 756), (1114, 720),
]
ART_STOOL_UP = 25  # 头像中心比凳面高这么多
ART_GALLERY = [(945, 480), (1068, 422), (1392, 585), (1275, 647)]
ART_PAINTING = [(1115, 187), (1452, 357), (1450, 506), (1117, 322)]


def plaza_area():
    import math

    (cx, cy), (a, b) = PLAZA_CENTER, PLAZA_AXES
    pts = [(cx + 0.9 * a * math.cos(2 * math.pi * k / 24), cy + 0.9 * b * math.sin(2 * math.pi * k / 24)) for k in range(24)]
    out = []
    for i, p in enumerate(pts):  # 用 y = PLAZA_BOTTOM 这条线把多边形截一刀（截完还是凸的）
        q = pts[(i + 1) % len(pts)]
        if p[1] <= PLAZA_BOTTOM:
            out.append(p)
        if (p[1] - PLAZA_BOTTOM) * (q[1] - PLAZA_BOTTOM) < 0:
            t = (PLAZA_BOTTOM - p[1]) / (q[1] - p[1])
            out.append((p[0] + t * (q[0] - p[0]), PLAZA_BOTTOM))
    return [(round(x), round(y)) for x, y in out]


# ---------------------------------------------------------------- 晚上的图

# 晚上的图不用模型，直接在定稿图上改颜色和灯光，每个像素都在原位，坐标和白天共用。
# 广场按校园全景的夜景配色（在 campus/day.webp 和 night.webp 上拟合的颜色映射），路灯照亮附近；
# 室内开着暖光灯，整体只稍微压暗，窗外换成夜空。
NIGHT_M = [[0.219, -0.092, 0.063], [0.009, 0.21, 0.077], [-0.039, 0.082, 0.342]]
NIGHT_B = [1.4, -7.1, 24.2]
NIGHT = {
    # windows：窗玻璃所在的框 (x0, y0, x1, y1) 和挑玻璃像素的条件；
    # 窗外是夜空的渐变；panes 是有树的窗户各自的 x 范围，pots 是窗台上的盆栽。lights：亮的地方 (x, y, 横向半径, 纵向半径, 强度)；glows：灯本身的光晕 (x, y, 半径)。
    "classroom": {
        "windows": [((150, 110, 740, 530), "classroom")],
        "panes": [(150, 330), (355, 530), (555, 740)],
        "pots": [(280, 425, 325, 470), (500, 330, 535, 365), (695, 225, 740, 275)],
        "lights": [(760, 560, 700, 420, 0.5), (1200, 330, 380, 260, 0.35)],
        "glows": [(305, 295, 45), (410, 245, 45), (510, 205, 45), (605, 170, 45), (695, 125, 45)],
    },
    "ddz-hall": {
        "windows": [((185, 130, 710, 530), "teal")],
        "lights": [(860, 600, 620, 360, 0.5), (880, 160, 300, 200, 0.4)],
        "glows": [(750, 125, 50), (843, 75, 50), (908, 110, 50), (985, 165, 50)],
        "moon": (640, 215),
    },
    "ddz-table": {
        "windows": [((225, 140, 685, 500), "blue")],
        "lights": [(840, 600, 480, 280, 0.6), (840, 320, 260, 180, 0.4)],
        "glows": [(840, 305, 75)],
        "moon": (620, 200),
    },
    "library": {
        "windows": [((420, 95, 530, 455), "trees"), ((530, 95, 645, 400), "trees"), ((645, 95, 760, 350), "trees")],  # 窗下沿是斜的，右边那扇下面挨着书架（书脊也是蓝的）
        "panes": [(420, 530), (530, 645), (645, 760)],
        "pots": [],
        "lights": [(500, 640, 480, 300, 0.5), (1100, 720, 420, 280, 0.45), (980, 220, 320, 200, 0.35)],
        "glows": [(900, 110, 45), (1055, 100, 50)],
    },
    "art-room": {
        "windows": [((225, 190, 580, 490), "blue")],
        "lights": [(640, 690, 600, 300, 0.5), (1280, 360, 320, 240, 0.5)],
        "glows": [(1210, 178, 40)],
        "moon": (535, 240),
    },
    "poetry-hall": {
        "windows": [((435, 160, 615, 395), "poetry")],
        "lights": [(820, 120, 700, 520, 0.55), (760, 620, 520, 300, 0.35), (1240, 330, 320, 220, 0.25)],
        "glows": [(795, 55, 60), (840, 30, 70)],
        "moon": (578, 215),
    },
}
PLAZA_LAMPS = [((832, 39), (832, 168)), ((35, 421), (35, 550)), ((1629, 421), (1629, 550)), ((812, 818), (812, 945))]  # 灯罩、灯脚


def hull(pts):
    """凸包（单调链），顶点按顺序。"""
    pts = sorted(set(pts))
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def night(name):
    """做晚上的图：sources/raw/<场景>-night.png。"""
    import numpy as np
    from PIL import ImageFilter

    day = np.asarray(Image.open(ROOT / FINAL[name]).convert("RGB")).astype(np.float32)
    r, g, b = day[..., 0], day[..., 1], day[..., 2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    blob = lambda cx, cy, rx, ry=None: np.exp(-(((xx - cx) / rx) ** 2 + ((yy - cy) / (ry or rx)) ** 2))
    to_night = lambda a: a @ np.array(NIGHT_M, np.float32).T + np.array(NIGHT_B, np.float32)
    warm = np.array([1.0, 0.86, 0.62], np.float32)

    if name == "plaza":
        out = to_night(day) * 1.36
        L = np.zeros((H, W), np.float32)
        halo = np.zeros((H, W), np.float32)
        for (gx, gy), (bx, by) in PLAZA_LAMPS:
            L += 0.85 * blob(bx, by - 10, 210, 105)  # 地上的光圈（等距视角压扁的椭圆）
            L += 0.25 * blob(gx, gy + 40, 100, 120)
            halo += blob(gx, gy, 38)
        L = np.clip(L, 0, 0.8)[..., None]
        lit = (0.55 * day + 0.45 * day.mean(2, keepdims=True)) * warm * 0.82
        out = out * (1 - L) + lit * L + halo[..., None] * np.array([255, 205, 120], np.float32) * 0.55
        glass = np.zeros((H, W), bool)
        for (gx, gy), _ in PLAZA_LAMPS:
            glass |= (abs(xx - gx) < 12) & (abs(yy - gy) < 11) & (r > 200) & (g > 180) & (r - b > 55)
        out[glass] = [255, 236, 170]
    else:
        cfg = NIGHT[name]
        L = np.clip(sum(k * blob(x, y, rx, ry) for x, y, rx, ry, k in cfg["lights"]), 0, 1)
        vign = 1 - 0.22 * np.clip(((xx - 830) / 1000) ** 2 + ((yy - 470) / 700) ** 2, 0, 1)
        out = day * np.array([1.0, 0.93, 0.80], np.float32) * ((0.80 + 0.22 * L) * vign)[..., None]
        rules = {
            "poetry": (b > 170) & (b - r > 25),
            "teal": (g - r > 20) & (b - r > 10) & (r > 120),
            "blue": (b - r > 20) & (g - r > 10),
            "trees": ((b - r > 40) & (b > 200) & (r > 110)) | ((g - r > 15) & (g > b)),
            "classroom": (((b - r > 40) & (b > 200) & (r > 110)) | ((g - r > 15) & (g > b))) & ~((xx > 370) & (yy > 400)),
        }
        sky = np.zeros((H, W), bool)
        for (x0, y0, x1, y1), rule in cfg["windows"]:
            inside = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
            sky |= inside & rules[rule]
        if "panes" in cfg:  # 窗外有树：每扇窗按玻璃像素的凸包补全（天边发白的地方也算），窗台上的盆栽不动
            tree = sky & (g - r > 15) & (g > b)
            fill = Image.new("L", (W, H), 0)
            for x0, x1 in cfg["panes"]:
                ys, xs = np.nonzero(sky & (xx >= x0) & (xx < x1))
                ImageDraw.Draw(fill).polygon(hull(list(zip(xs.tolist(), ys.tolist()))), fill=255)
            pots = np.zeros((H, W), bool)
            for x0, y0, x1, y1 in cfg["pots"]:
                pots |= (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
            plant = pots & ((g - b > 65) | (r >= g))  # 盆栽的叶子偏黄绿、花盆偏红，背后的树偏青
            sky = (np.asarray(fill) > 0) & ~plant
            tree &= ~plant
        soft = Image.fromarray(sky.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
        sa = (np.asarray(soft).astype(np.float32) / 255)[..., None]
        (x0, y0, x1, y1), _ = cfg["windows"][0]
        t = np.clip((yy - y0) / (y1 - y0), 0, 1)[..., None]
        outside = np.array([18, 26, 64], np.float32) * (1 - t) + np.array([40, 56, 110], np.float32) * t
        if "panes" in cfg:  # 窗外的树按全景夜景换色，成了深色的剪影
            outside = np.where(tree[..., None], to_night(day) * 1.1, outside)
        out = out * (1 - sa) + outside * sa
        rng = np.random.default_rng(3)
        clear = sky & ~tree if "panes" in cfg else sky  # 星星只放在天上，不放在树上
        ys, xs = np.nonzero(clear)
        for i in rng.choice(len(ys), size=max(8, len(ys) // 2500), replace=False):
            out[ys[i], xs[i]] = [235, 235, 210]
        if "moon" in cfg:
            out[(blob(*cfg["moon"], 9) > 0.5) & sky] = [250, 240, 200]
        glow = sum(blob(x, y, rr) for x, y, rr in cfg["glows"])
        out += glow[..., None] * np.array([255, 190, 100], np.float32) * 0.45
    path = ROOT / "sources" / "raw" / f"{name}-night.png"
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(path)
    return path


AVATAR = {"classroom": 0.016, "ddz-hall": 0.022, "ddz-table": 0.05, "poetry-hall": 0.03, "plaza": 0.03, "library": 0.026, "art-room": 0.026}  # 建议的头像直径，占图宽的比例
KEYS = {"classroom": "classroom", "ddz-hall": "ddzHall", "ddz-table": "ddzTable", "poetry-hall": "poetryHall", "plaza": "plaza", "library": "library", "art-room": "artRoom"}
TIMES = {"morning": "06:00-12:00", "afternoon": "12:00-18:00", "evening": "18:00-06:00"}


def detect_rows(src):
    """按蓝色椅子找每排的中心线：先按过道的红地毯分成左右两半，再沿排的方向投影找峰。"""
    import numpy as np

    a = np.asarray(Image.open(src).convert("RGB")).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    yy, xx = np.mgrid[0 : a.shape[0], 0 : a.shape[1]]
    blue = (b > 130) & (b - r > 60) & (b - g > 20) & (r < 120) & (yy > 380)
    red = (r > 150) & (r - g > 80) & (r - b > 70) & (yy > 380)
    U = xx + 2 * yy  # 沿过道方向不变
    c = np.median(U[red])
    out = {}
    for side, mask in (("left", blue & (U < c - 20)), ("right", blue & (U > c + 20))):
        ys, xs = np.nonzero(mask)
        p = ys - 0.5 * xs  # 沿排的方向不变
        edges = np.arange(p.min() - 20, p.max() + 22, 2)
        hist, _ = np.histogram(p, bins=edges)
        hs = np.convolve(hist, np.ones(9) / 9, mode="same")
        rows = []
        for i in range(len(hs)):
            if hs[i] == hs[max(0, i - 12) : i + 13].max() and hs[i] > hs.max() * 0.2:
                cc = edges[i] + 1
                X = xs[np.abs(p - cc) < 8]
                x1, x2 = np.percentile(X, 1), np.percentile(X, 99)
                if x2 - x1 > 100:
                    rows.append([int(x1), int(round(cc + 0.5 * x1)), int(x2), int(round(cc + 0.5 * x2))])
        out[side] = rows
    return out


def final_data(name):
    """清单里 rooms.<场景> 的内容，比例坐标。"""
    pt = lambda x, y: [round(x / W, 4), round(y / H, 4)]
    box = lambda x, y, w, h: [round(x / W, 4), round(y / H, 4), round(w / W, 4), round(h / H, 4)]
    image = f"rooms/{name}.webp"
    d = {
        "width": W,
        "height": H,
        "scenes": {t: {"image": f"rooms/{name}-night.webp" if t == "evening" else image, "hours": h} for t, h in TIMES.items()},
        "avatarSize": AVATAR[name],
    }
    if name == "classroom":
        d["teacher"] = pt(*CLASSROOM_TEACHER)
        d["rows"] = [{"from": pt(x1, y1), "to": pt(x2, y2), "seats": n} for x1, y1, x2, y2, n in CLASSROOM_ROWS]
        d["$rows"] = "每段是一排椅子的中心线，学生头像的中心沿线均匀排开（第 k 个在 (k+0.5)/seats 处）。前 8 段是过道左边（每排 8 座），后 8 段是右边（每排 7 座），共 120 座。坐不下的收成 +N。"
    elif name == "ddz-hall":
        d["tables"] = [
            {"center": pt(cx, cy), "seats": [pt(cx + dx, cy + dy) for dx, dy in HALL_SEATS], "spectators": box(cx + HALL_SPECTATORS[0], cy + HALL_SPECTATORS[1], *HALL_SPECTATORS[2:])}
            for cx, cy in HALL_TABLES
        ]
        d["$tables"] = "6 张牌桌，seats 依次是 0 左后、1 右后、2 左前；spectators 是观战区 [x, y, 宽, 高]。桌子多于 6 张时显示“还有 N 桌”。"
    elif name == "ddz-table":
        d["seats"] = [pt(*s) for s in TABLE_SEATS]
        d["pile"] = pt(*TABLE_PILE)
        d["spectators"] = box(*TABLE_SPECTATORS)
        d["$seats"] = "seats 依次是 0 左、1 后、2 右；pile 是桌面中间出牌的位置；spectators 是观战区 [x, y, 宽, 高]。"
    elif name == "poetry-hall":
        d["zones"] = {k: [[pt(*p) for p in poly]] for k, poly in POETRY_ZONES.items()}
        d["board"] = [pt(*p) for p in POETRY_BOARD]
        d["paper"] = [pt(*p) for p in POETRY_PAPER]
        d["$zones"] = "zones 是学生站着活动的地方，每块是一组凸多边形（顶点 [x, y]，首尾不重复）：jielong 是书案后面轮流往宣纸上写的（接龙写诗），poemle 是黑板前地毯上猜谜的。board 是黑板、paper 是书案上的宣纸，都是四个角，图上没写字。"
    elif name == "library":
        d["seats"] = {k: [pt(*p) for p in v] for k, v in LIBRARY_SEATS.items()}
        d["$seats"] = "seats 是头像中心（坐在椅子上），分两块活动区：reading 是阅览长桌（11 座），cafe 是咖啡角的小圆桌（3 张桌子各 3 座）。坐不下的收成 +N。"
    elif name == "art-room":
        d["seats"] = {"easels": [pt(x, y - ART_STOOL_UP) for x, y in ART_EASELS]}
        d["zones"] = {"gallery": [[pt(*p) for p in ART_GALLERY]]}
        d["painting"] = [pt(*p) for p in ART_PAINTING]
        d["$seats"] = "两块活动区：seats.easels 是写生区 15 个画架后面的凳子（头像中心，前 5 个是里圈、后 10 个是外圈，各自从左到右）；zones.gallery 是大画前的地毯，站着看画的地方（凸多边形）。painting 是墙上那幅大画的四个角，可以做成点击区域。"
    else:
        d["polygons"] = [[pt(*p) for p in plaza_area()]]
        d["$polygons"] = "polygons 是广场上放头像的区域（凸多边形），在圆形铺装里面，避开了正前方的路灯。"
    return d


def publish():
    """定稿：导出 rooms/*.webp 和检查用的叠图，把坐标写进清单的 rooms。"""
    import json

    overlay = ROOT / "sources" / "overlay"
    overlay.mkdir(parents=True, exist_ok=True)
    path = ROOT / "manifest.json"
    m = json.loads(path.read_text(encoding="utf8"))
    rooms = {"$comment": m["rooms"]["$comment"]}
    for name in FINAL:
        Image.open(ROOT / FINAL[name]).convert("RGB").save(ROOT / "rooms" / f"{name}.webp", "WEBP", quality=85, method=6)
        Image.open(ROOT / "sources" / "raw" / f"{name}-night.png").convert("RGB").save(ROOT / "rooms" / f"{name}-night.webp", "WEBP", quality=85, method=6)
        final_overlay(name, overlay / f"room-{name}.png")
        final_overlay(name, overlay / f"room-{name}-night.png", night=True)
        rooms[KEYS[name]] = final_data(name)
    m["rooms"] = rooms
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    print("rooms ->", ", ".join(KEYS.values()))


def final_overlay(name, out, night=False):
    """把头像圈按清单坐标叠到定稿图（或晚上的图）上，用来检查对齐。"""
    d = final_data(name)
    im = Image.open(ROOT / "sources" / "raw" / f"{name}-night.png" if night else ROOT / FINAL[name]).convert("RGB")
    g = ImageDraw.Draw(im)
    r = d["avatarSize"] * W / 2
    dot = lambda x, y, color="#FFD166": g.ellipse([x * W - r, y * H - r, x * W + r, y * H + r], fill=color, outline="#333333", width=2)
    rect_ = lambda x, y, w, h: g.rectangle([x * W, y * H, (x + w) * W, (y + h) * H], outline="#2B7FFF", width=3)
    if name == "classroom":
        dot(*d["teacher"], color="#FF6B6B")
        for row in d["rows"]:
            (x1, y1), (x2, y2), n = row["from"], row["to"], row["seats"]
            for k in range(n):
                t = (k + 0.5) / n
                dot(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
    elif name == "ddz-hall":
        for t in d["tables"]:
            for s in t["seats"]:
                dot(*s)
            rect_(*t["spectators"])
    elif name == "ddz-table":
        for s in d["seats"]:
            dot(*s)
        rect_(*d["spectators"])
        x, y = d["pile"]
        g.ellipse([x * W - 8, y * H - 8, x * W + 8, y * H + 8], outline="#2B7FFF", width=3)
    elif name in ("library", "art-room"):
        for k, seats in d["seats"].items():
            for s_ in seats:
                dot(*s_, color="#4ECDC4" if k == "cafe" else "#FFD166")
        for poly in d.get("zones", {}).get("gallery", []):
            g.line([(x * W, y * H) for x, y in poly + poly[:1]], fill="#FF2D55", width=4)
        if "painting" in d:
            g.line([(x * W, y * H) for x, y in d["painting"] + d["painting"][:1]], fill="#2B7FFF", width=3)
    else:
        polys = [p for ps in d.get("zones", {}).values() for p in ps] + d.get("polygons", [])
        for poly in polys:
            g.line([(x * W, y * H) for x, y in poly + poly[:1]], fill="#FF2D55", width=4)
        for key in ("board", "paper"):
            if key in d:
                g.line([(x * W, y * H) for x, y in d[key] + d[key][:1]], fill="#2B7FFF", width=3)
    im.save(out)
    return out


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "i2i":  # i2i 场景 强度 种子...
        render_i2i(args[0], [int(x) for x in args[2:]] or [1, 2, 3], float(args[1]))
    elif cmd == "render":  # render 场景 种子...
        render(args[0], [int(x) for x in args[1:]] or [1, 2, 3])
    elif cmd == "decorate":  # decorate 场景 种子...
        decorate(args[0], [int(x) for x in args[1:]] or [1, 2])
    elif cmd == "night":  # night [场景...]
        for n in args or list(FINAL):
            print(night(n).relative_to(ROOT))
    elif cmd == "sketch":
        for n in args or list(SCENES):
            print(sketch(n).relative_to(ROOT))
    else:
        if cmd == "publish":
            publish()
        else:
            {"diagram": diagram, "check": check}[cmd](args or list(SCENES))
