# -*- coding: utf-8 -*-
"""Declarative background painter.  paint(name, spec) -> assets/backgrounds/NAME.png (+ NAME_fg.png)

    paint("et_hills", dict(sky="day", ground="grass", far="hills",
                           items=[("tree", 120), ("hut", 520), ("fence", 300, 460)], fg="grass"))
    paint("my_cafe", dict(indoor="cafe", items=[("plant", 80)]))
    from_image("my_photo", "C:/path/pic.jpg")

CLI:  python studio/paint.py NAME '{"sky":"dusk","ground":"sand","far":"dunes"}'
      python studio/paint.py --demo          (demo_* backgrounds + studio/out/paint_demo.png)
      python studio/paint.py --image NAME PATH
Item x = SCREEN x (0..720, video pixels); items sit on the back ground line behind the actors
(actors' feet are at screen y 990). Keep x 230..490 empty if you want the middle clean.
"""
import os, sys, json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "engine"))
from scenery import W, H, grad, glow, ridge, clouds, _rng, shade, palm as _palm  # noqa: E402
sys.path.insert(0, HERE)
import style as ST  # noqa: E402
import kit_home as KH  # noqa: E402
import kit_study as KS  # noqa: E402

OUT = os.path.join(ROOT, "assets", "backgrounds")
OL = (28, 22, 24)
GL = 1300            # back ground line (canvas px); feet of actors at 1485
S = 1.5              # screen -> canvas scale

SKIES = {  # top, bottom, sun/moon colour, cloud colour
    "day": ((70, 140, 214), (206, 232, 244), (255, 246, 210), (255, 255, 255)),
    "dusk": ((64, 46, 104), (238, 150, 110), (255, 200, 150), (240, 160, 150)),
    "sunset": ((210, 92, 70), (255, 206, 120), (255, 236, 170), (255, 180, 140)),
    "night": ((10, 14, 40), (46, 56, 104), (240, 238, 210), (90, 96, 140)),
}
GROUNDS = {  # top, bottom, texture
    "grass": ((122, 182, 84), (70, 128, 56), "grass"),
    "sand": ((238, 206, 146), (204, 160, 100), "sand"),
    "dirt": ((176, 132, 90), (124, 88, 60), "speck"),
    "stone": ((186, 180, 172), (132, 126, 122), "tiles"),
    "snow": ((244, 248, 252), (200, 214, 232), "snow"),
    "floor_wood": ((196, 140, 88), (140, 92, 56), "planks"),
    "road": ((120, 120, 128), (84, 84, 92), "road"),
}
INDOOR = {  # wall, wall2 (lower band), floor kind, default furniture
    "room": ((236, 214, 180), (196, 150, 110), "floor_wood", [("window", 150), ("shelf", 560), ("picture", 360), ("plant", 60), ("lamp_floor", 660)]),
    "cafe": ((120, 74, 56), (70, 44, 36), "floor_tiles", [("window", 140), ("menu", 470), ("counter", 600), ("table", 120), ("lamp_hang", 260), ("lamp_hang", 460)]),
    "shop": ((230, 220, 196), (150, 120, 90), "floor_wood", [("shelf", 110), ("shelf", 620), ("sign", 360), ("counter", 360), ("lamp_hang", 360)]),
    "apartment": ((234, 226, 204), (222, 212, 186), "floor_wood", [("kitchen_run", 150, .66), ("cabinets_up", 150, .66), ("pendant", 270, .9),
                                                                    ("door", 395, .78), ("frame_art", 395, .55), ("wshelf", 610, .8), ("fridge", 612, .86)]),
    "bedroom": ((26, 36, 72), (22, 30, 60), "floor_wood", [("bed", 100, .9), ("corkboard", 150), ("window", 575, .8), ("chair_back", 360), ("bin", 650, .8), ("desk_top", 360)]),
    "study": ((126, 150, 166), (110, 134, 150), "floor_wood", [("corkboard", 120), ("window", 575, .8), ("chair_back", 360), ("bin", 650, .8), ("desk_top", 360)]),
    "lab": ((200, 222, 226), (120, 150, 160), "floor_tiles", [("board", 360), ("shelf", 610), ("bench", 120), ("lamp_hang", 360)]),
    "classroom": ((222, 214, 170), (140, 110, 80), "floor_wood", [("board", 360), ("window", 90), ("window", 630), ("desk", 140), ("desk", 580)]),
    "temple": ((150, 44, 40), (90, 28, 30), "floor_stone", [("column", 70), ("column", 650), ("banner", 230), ("banner", 490), ("throne", 360), ("lantern", 150), ("lantern", 570)]),
    "palace": ((226, 210, 170), (160, 120, 70), "floor_stone", [("column", 70), ("column", 650), ("arch", 360), ("banner", 210), ("banner", 510), ("throne", 360)]),
}


def L():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def C(c):
    return tuple(c) if isinstance(c, (list, tuple)) else c


def fill_rect(im, box, top, bot):
    g = grad(top, bot, box[1], box[3])
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rectangle(box, fill=255)
    im.paste(g, (0, 0), m)


# ---------------------------------------------------------------- sky / far layers
def draw_sky(im, sky, pal, seed):
    top, bot, sunc, cloudc = SKIES[sky]
    top, bot = pal.get("sky_top", top), pal.get("sky_bot", bot)
    im.alpha_composite(grad(C(top), C(bot), 0, GL))
    r = _rng(seed)
    if sky == "night":
        d = ImageDraw.Draw(im)
        for _ in range(170):
            x, y, s = r.randint(0, W), r.randint(0, GL - 250), r.rand()
            rr = 1 + s * 2.3
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 250, 230, int(110 + 140 * s)))
        mx = 760 if r.rand() > .5 else 300
        glow(im, mx, 300, 150, (180, 190, 255), .35)
        d.ellipse([mx - 60, 240, mx + 60, 360], fill=sunc)
        d.ellipse([mx - 25, 270, mx - 5, 290], fill=mix(sunc, (150, 150, 160), .3))
        d.ellipse([mx + 15, 310, mx + 40, 335], fill=mix(sunc, (150, 150, 160), .3))
    else:
        sx = 790 if sky == "day" else 540
        sy = 330 if sky == "day" else GL - 330
        glow(im, sx, sy, 340, mix(sunc, bot, .2), .45)
        glow(im, sx, sy, 160, sunc, .6)
        ImageDraw.Draw(im).ellipse([sx - 80, sy - 80, sx + 80, sy + 80], fill=sunc)
    clouds(im, seed + 3, 140, 700, C(pal.get("cloud", cloudc)), n=5, a=110 if sky == "night" else 150)


def haze_of(sky):
    return SKIES[sky][1]


def draw_far(im, far, sky, pal, seed):
    hz = haze_of(sky)
    nite = sky == "night"
    if far in (None, "none"):
        return
    if far == "hills":
        c1, c2 = C(pal.get("far", (110, 168, 110))), (84, 140, 84)
        if nite:
            c1, c2 = (40, 60, 80), (30, 48, 64)
        ridge(im, seed, GL - 150, 120, mix(c1, hz, .45), 420)
        ridge(im, seed + 1, GL - 40, 90, mix(c2, hz, .15), 300)
    elif far == "mountains":
        c = C(pal.get("far", (110, 120, 150)))
        if nite:
            c = (40, 46, 76)
        for k, (base, amp, hzk) in enumerate([(GL - 260, 380, .55), (GL - 90, 260, .25)]):
            r = _rng(seed + k)
            g = L()
            d = ImageDraw.Draw(g)
            pts, x = [(0, GL + 10)], -100
            while x < W + 200:
                pk = base - amp * (.55 + .45 * r.rand())
                w = 180 + r.rand() * 200
                pts += [(x + w * .5, pk), (x + w, base)]
                if not nite and k == 0:
                    d.polygon([(x + w * .5, pk), (x + w * .5 - w * .14, pk + amp * .25), (x + w * .5 + w * .14, pk + amp * .25)], fill=(250, 250, 255, 255))
                x += w * .75
            pts.append((W, GL + 10))
            col = mix(c, hz, hzk)
            g2 = L()
            ImageDraw.Draw(g2).polygon(pts, fill=col + (255,))
            g2.alpha_composite(g, (0, 0))
            # snow caps only where mountain exists
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).polygon(pts, fill=255)
            g3 = L()
            g3.paste(g2, (0, 0), m)
            im.alpha_composite(g3)
    elif far == "dunes":
        c = C(pal.get("far", (226, 186, 120)))
        if nite:
            c = (70, 70, 100)
        ridge(im, seed, GL - 90, 70, mix(c, hz, .4), 460)
        ridge(im, seed + 1, GL - 20, 50, mix(c, hz, .15), 340)
    elif far == "sea":
        c = C(pal.get("far", (50, 130, 190)))
        if nite:
            c = (20, 40, 80)
        fill_rect(im, [0, GL - 140, W, GL + 20], mix(c, hz, .3), c)
        d = ImageDraw.Draw(im)
        r = _rng(seed)
        for _ in range(60):
            x, y = r.randint(0, W), r.randint(GL - 130, GL + 10)
            d.line([(x, y), (x + 30 + r.randint(0, 40), y)], fill=(255, 255, 255, 120), width=3)
    elif far == "forest":
        c = C(pal.get("far", (60, 120, 80)))
        if nite:
            c = (24, 44, 50)
        for k, (base, hzk, sz) in enumerate([(GL - 70, .5, 70), (GL, .2, 100)]):
            r = _rng(seed + k)
            d = ImageDraw.Draw(im)
            col = mix(c, hz, hzk)
            x = -40
            while x < W + 60:
                h = sz * (1.4 + r.rand())
                d.polygon([(x - sz * .55, base), (x, base - h * 1.8), (x + sz * .55, base)], fill=col)
                x += sz * (.5 + r.rand() * .4)
            d.rectangle([0, base - 6, W, GL + 20], fill=col)
    elif far == "city":
        r = _rng(seed)
        for k, (hzk, hmin, hmax) in enumerate([(.55, 260, 560), (.2, 160, 380)]):
            d = ImageDraw.Draw(im)
            base = C(pal.get("far", (110, 116, 140) if not nite else (34, 38, 64)))
            col = mix(base, hz, hzk)
            x = -30 + k * 40
            while x < W:
                w, h = r.randint(90, 170), r.randint(hmin, hmax)
                d.rectangle([x, GL - h, x + w, GL + 20], fill=col, outline=mix(col, OL, .3) if k else None, width=3)
                if k:
                    for wy in range(GL - h + 24, GL - 20, 46):
                        for wx in range(int(x) + 14, int(x + w) - 20, 34):
                            lit = r.rand() < (.45 if nite else .0)
                            d.rectangle([wx, wy, wx + 16, wy + 24], fill=(255, 220, 120) if lit else mix(col, (255, 255, 255) if not nite else OL, .25))
                x += w + r.randint(4, 30)


# ---------------------------------------------------------------- ground
def draw_ground(im, kind, pal, seed, y0=GL):
    top, bot, tex = GROUNDS.get(kind, GROUNDS["grass"]) if kind in GROUNDS else (None, None, kind)
    if kind == "floor_tiles":
        top, bot, tex = (214, 206, 196), (160, 150, 142), "tiles"
    if kind == "floor_stone":
        top, bot, tex = (196, 176, 150), (140, 120, 100), "tiles"
    top, bot = C(pal.get("ground_top", top)), C(pal.get("ground_bot", bot))
    fill_rect(im, [0, y0, W, H], top, bot)
    d = ImageDraw.Draw(im)
    r = _rng(seed + 7)
    dk = mix(bot, OL, .35)
    if tex == "grass":
        for _ in range(420):
            y = y0 + (H - y0) * r.rand() ** 1.3
            x = r.randint(0, W)
            s = 6 + (y - y0) * .03
            d.line([(x, y), (x - s * .4, y - s)], fill=mix(top, (40, 90, 40), .5) + (170,), width=2)
            d.line([(x, y), (x + s * .3, y - s * 1.1)], fill=mix(top, (40, 90, 40), .4) + (170,), width=2)
    elif tex == "sand":
        for _ in range(240):
            y = y0 + (H - y0) * r.rand() ** 1.4
            x = r.randint(-40, W)
            Ln = 20 + (y - y0) * .09
            d.arc([x, y - 8, x + Ln, y + 8], 200, 340, fill=dk + (110,), width=2)
    elif tex in ("speck", "snow"):
        for _ in range(260):
            y = y0 + (H - y0) * r.rand() ** 1.3
            x = r.randint(0, W)
            s = 2 + (y - y0) * .012
            c = dk if tex == "speck" else (255, 255, 255)
            d.ellipse([x - s * 1.6, y - s, x + s * 1.6, y + s], fill=c + (130,))
    elif tex in ("tiles", "planks", "road"):
        vx = W / 2
        rows = 9 if tex != "planks" else 0
        for i in range(1, rows + 1):  # horizontal joints, perspective spaced
            y = y0 + (H - y0) * (i / rows) ** 1.7
            d.line([(0, y), (W, y)], fill=dk + (150,), width=3)
        n = 12 if tex == "tiles" else 16
        if tex != "road":
            for i in range(-n, n + 1):  # converging lines
                xb = vx + i * 170
                xt = vx + i * 170 * .35
                d.line([(xt, y0), (xb, H)], fill=dk + (150,), width=3)
        if tex == "planks":
            for i in range(-n, n + 1):
                for k in range(6):
                    t = r.rand()
                    y = y0 + (H - y0) * t ** 1.3
                    xa = vx + (i + .5) * 170 * (.35 + .65 * (y - y0) / (H - y0))
                    d.line([(xa - 30, y), (xa + 30, y)], fill=dk + (110,), width=2)
        if tex == "road":
            for i in range(6):
                y = y0 + 60 + (H - y0 - 60) * (i / 6) ** 1.5
                w = 20 + 60 * (y - y0) / (H - y0)
                d.rectangle([vx - w, y, vx + w, y + 6 + (y - y0) * .02], fill=(240, 220, 120))
    d.line([(0, y0), (W, y0)], fill=OL, width=4)


# ---------------------------------------------------------------- outdoor items (bx = canvas x, by = base y, s = scale)
def it_tree(d, im, bx, by, s, nite, seed):
    r = _rng(seed)
    d.polygon([(bx - 22 * s, by), (bx - 12 * s, by - 260 * s), (bx + 12 * s, by - 260 * s), (bx + 22 * s, by)], fill=(120, 80, 50), outline=OL)
    g = (70, 140, 70) if not nite else (30, 66, 56)
    for k in range(6):
        a = k / 6 * 6.28
        cx, cy = bx + math.cos(a) * 80 * s, by - 330 * s + math.sin(a) * 60 * s
        rr = (80 + r.rand() * 30) * s
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=g, outline=OL, width=4)
    d.ellipse([bx - 100 * s, by - 420 * s, bx + 100 * s, by - 240 * s], fill=mix(g, (255, 255, 200), .12))


def it_pine(d, im, bx, by, s, nite, seed):
    g = (50, 110, 70) if not nite else (24, 54, 50)
    d.rectangle([bx - 14 * s, by - 60 * s, bx + 14 * s, by], fill=(110, 74, 46), outline=OL, width=4)
    for k in range(3):
        y = by - 60 * s - k * 110 * s
        w = (150 - k * 35) * s
        d.polygon([(bx - w, y), (bx, y - 190 * s), (bx + w, y)], fill=mix(g, (255, 255, 255), k * .05), outline=OL)


def it_bush(d, im, bx, by, s, nite, seed):
    g = (80, 150, 70) if not nite else (30, 66, 56)
    for dx, rr in ((-55, 50), (0, 66), (55, 50)):
        d.ellipse([bx + (dx - rr) * s, by - 2 * rr * s, bx + (dx + rr) * s, by + 4], fill=g, outline=OL, width=4)


def it_rock(d, im, bx, by, s, nite, seed):
    c = (150, 146, 140) if not nite else (70, 74, 96)
    pts = [(bx - 90 * s, by), (bx - 70 * s, by - 70 * s), (bx - 10 * s, by - 100 * s), (bx + 60 * s, by - 70 * s), (bx + 90 * s, by)]
    d.polygon(pts, fill=c, outline=OL)
    d.line(pts, fill=OL, width=4)
    d.polygon([(bx - 10 * s, by - 100 * s), (bx + 60 * s, by - 70 * s), (bx + 90 * s, by), (bx + 20 * s, by)], fill=mix(c, OL, .2))


def it_palm(d, im, bx, by, s, nite, seed):
    _palm(im, bx, by, 520 * s, lean=.15 if seed % 2 else -.15, col=(60, 130, 70) if not nite else (30, 60, 50))


def house_body(d, bx, by, s, w, h, wall, roof, nite, door=True):
    d.rectangle([bx - w * s, by - h * s, bx + w * s, by], fill=wall, outline=OL, width=5)
    d.polygon([(bx - (w + 30) * s, by - h * s), (bx, by - (h + 150) * s), (bx + (w + 30) * s, by - h * s)], fill=roof, outline=OL)
    d.line([(bx - (w + 30) * s, by - h * s), (bx, by - (h + 150) * s), (bx + (w + 30) * s, by - h * s), (bx - (w + 30) * s, by - h * s)], fill=OL, width=5)
    win = (255, 214, 120) if nite else (170, 210, 236)
    if door:
        d.rectangle([bx - 30 * s, by - 130 * s, bx + 30 * s, by], fill=mix(roof, OL, .3), outline=OL, width=4)
    for dx in (-w * .62, w * .62):
        d.rectangle([bx + (dx - 26) * s, by - (h - 40) * s, bx + (dx + 26) * s, by - (h - 100) * s], fill=win, outline=OL, width=4)


def it_house(d, im, bx, by, s, nite, seed):
    house_body(d, bx, by, s, 140, 230, (236, 222, 196) if not nite else (110, 104, 120), (190, 70, 56) if not nite else (90, 40, 50), nite)


def it_hut(d, im, bx, by, s, nite, seed):
    wall, roof = (196, 150, 96), (214, 180, 96)
    if nite:
        wall, roof = (90, 74, 70), (100, 90, 70)
    d.rectangle([bx - 110 * s, by - 150 * s, bx + 110 * s, by], fill=wall, outline=OL, width=5)
    d.polygon([(bx - 160 * s, by - 140 * s), (bx, by - 300 * s), (bx + 160 * s, by - 140 * s)], fill=roof, outline=OL)
    for k in range(-6, 7):
        d.line([(bx, by - 300 * s), (bx + k * 26 * s, by - 140 * s)], fill=mix(roof, OL, .3), width=2)
    d.rectangle([bx - 30 * s, by - 110 * s, bx + 30 * s, by], fill=mix(wall, OL, .5), outline=OL, width=4)


def it_tent(d, im, bx, by, s, nite, seed):
    c = (210, 120, 60) if not nite else (110, 70, 60)
    d.polygon([(bx - 150 * s, by), (bx, by - 220 * s), (bx + 150 * s, by)], fill=c, outline=OL)
    d.line([(bx - 150 * s, by), (bx, by - 220 * s), (bx + 150 * s, by)], fill=OL, width=5)
    d.polygon([(bx - 40 * s, by), (bx, by - 150 * s), (bx + 40 * s, by)], fill=mix(c, OL, .5))
    d.line([(bx, by - 220 * s), (bx, by - 250 * s)], fill=OL, width=4)


def it_lamp(d, im, bx, by, s, nite, seed):
    d.rectangle([bx - 8 * s, by - 380 * s, bx + 8 * s, by], fill=(60, 64, 76), outline=OL, width=3)
    d.rectangle([bx - 24 * s, by - 20 * s, bx + 24 * s, by], fill=(60, 64, 76))
    if nite:
        glow(im, int(bx), int(by - 400 * s), int(170 * s), (255, 210, 120), .55)
        d = ImageDraw.Draw(im)
    d.polygon([(bx - 34 * s, by - 380 * s), (bx + 34 * s, by - 380 * s), (bx + 20 * s, by - 430 * s), (bx - 20 * s, by - 430 * s)], fill=(255, 226, 140) if nite else (230, 230, 210), outline=OL)
    d.polygon([(bx - 30 * s, by - 430 * s), (bx + 30 * s, by - 430 * s), (bx, by - 455 * s)], fill=(60, 64, 76), outline=OL)


def it_fence(d, im, x0, x1, by, s, nite):
    c = (226, 204, 168) if not nite else (110, 100, 100)
    for y in (by - 90 * s, by - 50 * s):
        d.rectangle([x0, y, x1, y + 14 * s], fill=c, outline=OL, width=3)
    x = x0
    while x <= x1:
        d.polygon([(x - 12 * s, by), (x - 12 * s, by - 120 * s), (x, by - 136 * s), (x + 12 * s, by - 120 * s), (x + 12 * s, by)], fill=c, outline=OL)
        d.line([(x - 12 * s, by), (x - 12 * s, by - 120 * s), (x, by - 136 * s), (x + 12 * s, by - 120 * s), (x + 12 * s, by)], fill=OL, width=3)
        x += 60 * s


def it_cactus(d, im, bx, by, s, nite, seed):
    g = (90, 150, 80) if not nite else (40, 70, 60)
    d.rounded_rectangle([bx - 26 * s, by - 280 * s, bx + 26 * s, by], 26 * s, fill=g, outline=OL, width=4)
    d.rounded_rectangle([bx - 90 * s, by - 200 * s, bx - 60 * s, by - 110 * s], 15 * s, fill=g, outline=OL, width=4)
    d.rectangle([bx - 74 * s, by - 126 * s, bx - 24 * s, by - 100 * s], fill=g)
    d.rounded_rectangle([bx + 60 * s, by - 240 * s, bx + 90 * s, by - 150 * s], 15 * s, fill=g, outline=OL, width=4)
    d.rectangle([bx + 24 * s, by - 166 * s, bx + 74 * s, by - 140 * s], fill=g)


def it_well(d, im, bx, by, s, nite, seed):
    st = (160, 150, 140) if not nite else (80, 80, 100)
    d.rectangle([bx - 80 * s, by - 90 * s, bx + 80 * s, by], fill=st, outline=OL, width=5)
    for k in range(3):
        d.line([(bx - 80 * s, by - 30 * (k + 1) * s), (bx + 80 * s, by - 30 * (k + 1) * s)], fill=OL, width=2)
    for dx in (-70, 70):
        d.rectangle([bx + (dx - 6) * s, by - 220 * s, bx + (dx + 6) * s, by - 90 * s], fill=(120, 80, 50), outline=OL, width=3)
    d.polygon([(bx - 110 * s, by - 210 * s), (bx, by - 280 * s), (bx + 110 * s, by - 210 * s)], fill=(170, 70, 50), outline=OL)


def it_sign(d, im, bx, by, s, nite, seed, text=None):
    d.rectangle([bx - 6 * s, by - 200 * s, bx + 6 * s, by], fill=(120, 80, 50), outline=OL, width=3)
    d.rectangle([bx - 80 * s, by - 230 * s, bx + 80 * s, by - 150 * s], fill=(226, 196, 140), outline=OL, width=4)
    for k in range(3):
        d.line([(bx - 60 * s, by - (210 - k * 20) * s), (bx + (40 - k * 20) * s, by - (210 - k * 20) * s)], fill=mix((226, 196, 140), OL, .5), width=3)


OUT_ITEMS = dict(tree=it_tree, pine=it_pine, bush=it_bush, rock=it_rock, palm=it_palm, house=it_house, hut=it_hut,
                 tent=it_tent, lamp=it_lamp, cactus=it_cactus, well=it_well, sign=it_sign)


# ---------------------------------------------------------------- indoor
def draw_indoor(im, kind, pal, seed):
    wall, low, floor, furn = INDOOR[kind]
    if kind == "apartment":
        KH.draw_apartment(im, pal, seed, GL, W, H, C, fill_rect)
        return furn
    if kind in ("bedroom", "study"):
        KS.draw_study(im, pal, seed, GL, W, H, C, fill_rect, kind == "bedroom")
        return furn
    wall, low = C(pal.get("wall", wall)), C(pal.get("wall2", low))
    fill_rect(im, [0, 0, W, GL], mix(wall, OL, .18), wall)
    d = ImageDraw.Draw(im)
    if kind in ("temple", "palace"):
        # coffered ceiling beams
        for y in (0, 90, 170):
            d.rectangle([0, y, W, y + 50], fill=mix(low, OL, .2), outline=OL, width=3)
    else:
        # wainscot band + skirting
        fill_rect(im, [0, GL - 300, W, GL], low, mix(low, OL, .15))
        d.line([(0, GL - 300), (W, GL - 300)], fill=OL, width=4)
        d.rectangle([0, GL - 310, W, GL - 300], fill=mix(low, (255, 255, 255), .3))
        if kind == "cafe":
            for x in range(0, W, 60):
                d.line([(x, GL - 300), (x, GL)], fill=mix(low, OL, .3), width=2)
        if kind in ("lab",):
            for y in range(40, GL - 300, 70):
                d.line([(0, y), (W, y)], fill=mix(wall, OL, .08), width=2)
            for y in range(40, GL - 300, 140):
                for x in range(0, W, 70):
                    d.line([(x, y), (x, y + 70)], fill=mix(wall, OL, .08), width=2)
    draw_ground(im, pal.get("floor", floor), pal, seed)
    return furn


def in_window(d, im, bx, by, s, kind, seed, sky):
    top, bot = SKIES[sky][:2]
    x0, x1, y0, y1 = bx - 120 * s, bx + 120 * s, 360, 360 + 340 * s
    im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, 0)))
    g = grad(top, bot, y0, y1)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rectangle([x0, y0, x1, y1], fill=255)
    im.paste(g, (0, 0), m)
    if sky == "night":
        ImageDraw.Draw(im).ellipse([bx + 30 * s, y0 + 50, bx + 80 * s, y0 + 50 + 50 * s], fill=(240, 238, 210))
    else:
        ridge_y = y1 - 60 * s
        ImageDraw.Draw(im).polygon([(x0, y1), (x0, ridge_y), (bx, ridge_y - 40 * s), (x1, ridge_y + 10), (x1, y1)], fill=(110, 170, 110))
    d = ImageDraw.Draw(im)
    fr = (250, 246, 236)
    d.rectangle([x0, y0, x1, y1], outline=fr, width=int(16 * s))
    d.line([(bx, y0), (bx, y1)], fill=fr, width=int(10 * s))
    d.line([(x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)], fill=fr, width=int(10 * s))
    d.rectangle([x0 - 8, y0 - 8, x1 + 8, y1 + 8], outline=OL, width=4)
    d.rectangle([x0 - 24, y1 + 4, x1 + 24, y1 + 26], fill=fr, outline=OL, width=4)


def in_shelf(d, im, bx, by, s, seed):
    r = _rng(seed)
    wd = (150, 100, 64)
    x0, x1 = bx - 130 * s, bx + 130 * s
    top = by - 640 * s
    d.rectangle([x0, top, x1, by], fill=mix(wd, OL, .35), outline=OL, width=5)
    cols = [(200, 70, 60), (60, 110, 180), (230, 190, 80), (90, 160, 100), (160, 90, 160), (240, 240, 230)]
    for k in range(4):
        y = top + (k + 1) * 150 * s
        d.rectangle([x0, y, x1, y + 14 * s], fill=wd, outline=OL, width=3)
        x = x0 + 14 * s
        while x < x1 - 40 * s:
            kind = r.randint(0, 3)
            c = cols[r.randint(0, len(cols))]
            if kind == 0:   # jar
                hh = (60 + r.randint(0, 40)) * s
                d.rounded_rectangle([x, y - hh, x + 46 * s, y], 10, fill=c, outline=OL, width=3)
                x += 56 * s
            else:          # books
                for _ in range(r.randint(2, 5)):
                    hh = (80 + r.randint(0, 40)) * s
                    c = cols[r.randint(0, len(cols))]
                    d.rectangle([x, y - hh, x + 18 * s, y], fill=c, outline=OL, width=2)
                    x += 20 * s
                x += 14 * s


def in_table(d, im, bx, by, s, seed):
    wd = (170, 110, 70)
    ty = by - 150 * s
    d.rectangle([bx - 100 * s, ty, bx + 100 * s, ty + 18 * s], fill=wd, outline=OL, width=4)
    for dx in (-80, 70):
        d.rectangle([bx + dx * s, ty + 18 * s, bx + (dx + 12) * s, by], fill=mix(wd, OL, .3), outline=OL, width=3)
    d.rounded_rectangle([bx - 20 * s, ty - 40 * s, bx + 12 * s, ty], 6, fill=(250, 250, 250), outline=OL, width=3)
    d.arc([bx + 2 * s, ty - 32 * s, bx + 24 * s, ty - 10 * s], -90, 90, fill=OL, width=3)


def in_counter(d, im, bx, by, s, seed, col=(150, 96, 60)):
    x0, x1 = bx - 190 * s, bx + 190 * s
    d.rectangle([x0, by - 210 * s, x1, by], fill=col, outline=OL, width=5)
    d.rectangle([x0 - 14, by - 230 * s, x1 + 14, by - 206 * s], fill=mix(col, (255, 255, 255), .3), outline=OL, width=4)
    for x in np.arange(x0 + 60 * s, x1, 80 * s):
        d.line([(x, by - 190 * s), (x, by - 20 * s)], fill=mix(col, OL, .3), width=3)
    # register / jar on top
    d.rectangle([bx + 60 * s, by - 300 * s, bx + 150 * s, by - 230 * s], fill=(90, 96, 110), outline=OL, width=4)
    d.rounded_rectangle([bx - 140 * s, by - 290 * s, bx - 80 * s, by - 230 * s], 10, fill=(240, 200, 120), outline=OL, width=3)


def in_bench(d, im, bx, by, s, seed):
    in_counter(d, im, bx, by, s, seed, col=(120, 130, 140))
    for k, c in enumerate([(120, 220, 120), (230, 90, 90), (110, 160, 240)]):
        x = bx - 160 * s + k * 50 * s
        d.ellipse([x, by - 290 * s, x + 40 * s, by - 236 * s], fill=c, outline=OL, width=3)
        d.rectangle([x + 12 * s, by - 320 * s, x + 28 * s, by - 280 * s], fill=c, outline=OL, width=3)


def in_desk(d, im, bx, by, s, seed):
    in_table(d, im, bx, by, s * 1.1, seed)


def in_picture(d, im, bx, by, s, seed):
    y0 = 520
    d.rectangle([bx - 90 * s, y0, bx + 90 * s, y0 + 130 * s], fill=(200, 160, 80), outline=OL, width=5)
    d.rectangle([bx - 74 * s, y0 + 16 * s, bx + 74 * s, y0 + 114 * s], fill=(150, 200, 230))
    d.polygon([(bx - 74 * s, y0 + 114 * s), (bx - 20 * s, y0 + 50 * s), (bx + 30 * s, y0 + 114 * s)], fill=(90, 150, 90))
    d.ellipse([bx + 30 * s, y0 + 30 * s, bx + 56 * s, y0 + 56 * s], fill=(255, 230, 140))


def in_board(d, im, bx, by, s, seed):
    r = _rng(seed)
    x0, x1, y0, y1 = bx - 220 * s, bx + 220 * s, 520, 520 + 260 * s
    d.rectangle([x0 - 16, y0 - 16, x1 + 16, y1 + 16], fill=(170, 120, 80), outline=OL, width=5)
    d.rectangle([x0, y0, x1, y1], fill=(46, 84, 66))
    for k in range(4):
        y = y0 + 40 + k * 50 * s
        x = x0 + 30
        while x < x1 - 60 and r.rand() > .1:
            w = r.randint(20, 70)
            d.line([(x, y), (x + w, y + r.randint(-4, 4))], fill=(230, 236, 230), width=4)
            x += w + 18


def in_menu(d, im, bx, by, s, seed):
    in_board(d, im, bx, by, s * .7, seed)


def in_door(d, im, bx, by, s, seed):
    d.rectangle([bx - 90 * s, by - 420 * s, bx + 90 * s, by], fill=(150, 96, 60), outline=OL, width=5)
    for y0 in (by - 400 * s, by - 200 * s):
        d.rectangle([bx - 66 * s, y0, bx + 66 * s, y0 + 170 * s], outline=mix((150, 96, 60), OL, .4), width=4)
    d.ellipse([bx + 50 * s, by - 220 * s, bx + 70 * s, by - 200 * s], fill=(236, 196, 80), outline=OL, width=2)


def in_plant(d, im, bx, by, s, seed):
    d.polygon([(bx - 50 * s, by - 110 * s), (bx + 50 * s, by - 110 * s), (bx + 36 * s, by), (bx - 36 * s, by)], fill=(200, 110, 70), outline=OL)
    d.line([(bx - 50 * s, by - 110 * s), (bx + 50 * s, by - 110 * s), (bx + 36 * s, by), (bx - 36 * s, by), (bx - 50 * s, by - 110 * s)], fill=OL, width=4)
    for a in (-60, -30, 0, 30, 60, -80, 80):
        rr = math.radians(a - 90)
        tx, ty = bx + math.cos(rr) * 160 * s, by - 110 * s + math.sin(rr) * 200 * s
        mx, my = (bx + tx) / 2, (by - 110 * s + ty) / 2
        d.polygon([(bx, by - 110 * s), (mx - 22 * s, my), (tx, ty), (mx + 22 * s, my)], fill=(70, 150, 80), outline=OL)


def in_lamp_floor(d, im, bx, by, s, seed, nite=False):
    d.rectangle([bx - 6 * s, by - 420 * s, bx + 6 * s, by], fill=(60, 60, 70))
    d.ellipse([bx - 50 * s, by - 16 * s, bx + 50 * s, by + 6], fill=(60, 60, 70), outline=OL, width=3)
    glow(im, int(bx), int(by - 420 * s), int(160 * s), (255, 220, 150), .35)
    d = ImageDraw.Draw(im)
    d.polygon([(bx - 70 * s, by - 400 * s), (bx + 70 * s, by - 400 * s), (bx + 40 * s, by - 500 * s), (bx - 40 * s, by - 500 * s)], fill=(250, 226, 170), outline=OL)


def in_lamp_hang(d, im, bx, by, s, seed, nite=False):
    d.line([(bx, 0), (bx, 300)], fill=OL, width=4)
    glow(im, int(bx), 360, 170, (255, 220, 150), .4)
    d = ImageDraw.Draw(im)
    d.pieslice([bx - 70 * s, 300, bx + 70 * s, 300 + 120 * s], 180, 360, fill=(60, 90, 80), outline=OL, width=4)
    d.ellipse([bx - 18, 340, bx + 18, 376], fill=(255, 240, 190))


def in_column(d, im, bx, by, s, seed, red=(186, 48, 40)):
    d.rectangle([bx - 50 * s, 160, bx + 50 * s, by], fill=red, outline=OL, width=5)
    d.rectangle([bx - 24 * s, 160, bx - 10 * s, by], fill=mix(red, (255, 255, 255), .25))
    d.rectangle([bx - 70 * s, by - 40 * s, bx + 70 * s, by], fill=(200, 180, 140), outline=OL, width=4)
    d.rectangle([bx - 70 * s, 160, bx + 70 * s, 210], fill=(230, 180, 60), outline=OL, width=4)


def in_banner(d, im, bx, by, s, seed):
    d.rectangle([bx - 60 * s, 220, bx + 60 * s, 220 + 520 * s], fill=(230, 180, 60), outline=OL, width=4)
    d.rectangle([bx - 44 * s, 236, bx + 44 * s, 204 + 520 * s], fill=(200, 60, 44))
    cy = 220 + 200 * s
    d.ellipse([bx - 34 * s, cy - 34 * s, bx + 34 * s, cy + 34 * s], outline=(240, 200, 80), width=6)
    d.polygon([(bx - 60 * s, 220 + 520 * s), (bx, 220 + 570 * s), (bx + 60 * s, 220 + 520 * s)], fill=(230, 180, 60), outline=OL)


def in_throne(d, im, bx, by, s, seed):
    gold, red = (232, 184, 64), (180, 40, 40)
    d.rectangle([bx - 230 * s, by - 40 * s, bx + 230 * s, by], fill=(160, 120, 80), outline=OL, width=4)
    d.rounded_rectangle([bx - 110 * s, by - 420 * s, bx + 110 * s, by - 40 * s], 40, fill=gold, outline=OL, width=5)
    d.rounded_rectangle([bx - 80 * s, by - 390 * s, bx + 80 * s, by - 180 * s], 30, fill=red, outline=OL, width=4)
    d.rectangle([bx - 140 * s, by - 190 * s, bx + 140 * s, by - 150 * s], fill=gold, outline=OL, width=4)


def in_arch(d, im, bx, by, s, seed):
    x0, x1 = bx - 200 * s, bx + 200 * s
    top = by - 640 * s
    d.rectangle([x0, top + 200 * s, x1, by], fill=(120, 170, 210))
    d.pieslice([x0, top, x1, top + 400 * s], 180, 360, fill=(120, 170, 210))
    d.arc([x0, top, x1, top + 400 * s], 180, 360, fill=OL, width=6)
    d.line([(x0, top + 200 * s), (x0, by)], fill=OL, width=6)
    d.line([(x1, top + 200 * s), (x1, by)], fill=OL, width=6)


def in_lantern(d, im, bx, by, s, seed):
    from scenery import lantern
    glow(im, int(bx), 500, 120, (255, 160, 90), .4)
    lantern(ImageDraw.Draw(im), bx, 500, 1.3 * s)


IN_ITEMS = dict(shelf=in_shelf, table=in_table, counter=in_counter, bench=in_bench, desk=in_desk, picture=in_picture,
                board=in_board, menu=in_menu, door=in_door, plant=in_plant, lamp_floor=in_lamp_floor, lamp_hang=in_lamp_hang,
                column=in_column, banner=in_banner, throne=in_throne, arch=in_arch, lantern=in_lantern)
IN_ITEMS.update(KH.HOME_ITEMS)
IN_ITEMS.update(KS.STUDY_ITEMS)
WALL_ITEMS = KH.HOME_WALL | KS.STUDY_WALL | {"window", "picture", "board", "menu", "lamp_hang", "banner", "column", "arch", "lantern"}   # drawn first


# ---------------------------------------------------------------- foreground layer
def draw_fg(kind, nite, seed):
    fg = L()
    if kind in (None, "none"):
        return None
    d = ImageDraw.Draw(fg)
    r = _rng(seed + 50)
    g = (60, 120, 56) if not nite else (20, 40, 36)
    if kind == "grass":
        for side in (0, 1):
            for _ in range(70):
                x = r.randint(0, 260) if side == 0 else W - r.randint(0, 260)
                h = 80 + r.rand() * 200 * (1 - abs((x - (0 if side == 0 else W)) / 300))
                lean = (r.rand() - .5) * 60
                d.polygon([(x - 10, H), (x + lean, H - h), (x + 10, H)], fill=mix(g, (0, 0, 0), r.rand() * .3) + (255,))
    elif kind == "bushes":
        for cx in (-40, W + 40):
            for k in range(5):
                rr = 110 + r.rand() * 60
                x = cx + (r.rand() - .5) * 220
                y = H - 60 - r.rand() * 200
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=g + (255,), outline=OL + (255,), width=5)
    elif kind == "rocks":
        for cx in (60, W - 60):
            d.polygon([(cx - 200, H), (cx - 120, H - 160), (cx + 10, H - 200), (cx + 160, H)], fill=(90, 86, 90, 255), outline=OL + (255,))
    elif kind == "plants":  # indoor potted plant corner
        in_plant(d, fg, 70, H - 10, 1.6, seed)
    elif kind == "deskfront":
        return KS.desk_front_fg(W, H, nite)
    elif kind == "snow":
        for _ in range(140):
            x, y, rr = r.randint(0, W), r.randint(0, H), 2 + r.rand() * 5
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, 200))
    return fg.filter(ImageFilter.GaussianBlur(1.2)) if kind != "snow" else fg


# ---------------------------------------------------------------- main
def paint(name, spec=None):
    spec = dict(spec or {})
    seed = int(spec.get("seed", sum(ord(c) for c in name)))
    pal = spec.get("palette", {})
    sky = spec.get("sky", "day")
    indoor = spec.get("indoor")
    nite = sky == "night" or spec.get("dark", False) or indoor == "bedroom"
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    items = list(spec.get("items", []))
    if indoor:
        if indoor not in INDOOR:
            raise ValueError("indoor must be one of %s" % list(INDOOR))
        furn = draw_indoor(im, indoor, pal, seed)
        if spec.get("furniture", True) and not any(i[0] in IN_ITEMS or i[0] in ("window", "door") for i in items):
            items = furn + items
        elif spec.get("furniture", True) == "add":
            items = furn + items
    else:
        draw_sky(im, sky if sky in SKIES else "day", pal, seed)
        draw_far(im, spec.get("far", "hills"), sky, pal, seed)
        draw_ground(im, spec.get("ground", "grass"), pal, seed)
    items.sort(key=lambda it: 0 if it[0] in WALL_ITEMS else 1 if it[0] in KH.HOME_FLOOR else 2)
    painted = spec.get("look", "painted") != "flat"
    for n, it in enumerate(items):
        kind = it[0]
        d = ImageDraw.Draw(im)
        if kind == "fence":
            it_fence(d, im, it[1] * S, it[2] * S, GL + 40, it[3] if len(it) > 3 else 1.0, nite)
            continue
        x = it[1] * S
        s = it[2] if len(it) > 2 else 1.0
        by = GL + 30
        if painted:                       # draw the item on its own layer so it can throw a soft shadow first
            lay = L()
            dd = ImageDraw.Draw(lay)
        else:
            lay, dd = im, d
        if kind == "window":
            in_window(dd, lay, x, by, s, indoor, seed + n, "night" if nite else ("day" if sky not in SKIES else sky))
        elif kind in IN_ITEMS:
            IN_ITEMS[kind](dd, lay, x, by, s, seed + n)
        elif kind in OUT_ITEMS:
            OUT_ITEMS[kind](dd, lay, x, by, s, nite, seed + n)
        else:
            raise ValueError("unknown item %r; outdoor: %s; indoor: %s" % (kind, sorted(OUT_ITEMS) + ["fence"], sorted(IN_ITEMS) + ["window"]))
        if painted:
            mask = lay.getchannel("A").point(lambda v: 255 if v > 200 else 0)
            box = mask.getbbox()
            if box and kind not in KH.HOME_FLOOR:
                if kind in WALL_ITEMS:
                    ST.drop_shadow(im, mask, off=(16, 12), blur=11, op=.26)           # thrown on the wall
                else:
                    ST.drop_shadow(im, mask, off=(26, 10), blur=16, op=.22)
                    ST.contact_shadow(im, (box[0], box[2], min(box[3], by + 8)), op=.42)   # where it touches the floor
            im.alpha_composite(lay)
    if indoor and nite:
        im.alpha_composite(Image.new("RGBA", (W, H), (20, 20, 60, int(spec.get("dim", 90)))))
    if painted:                           # hand-drawn wobble, uneven paint, muted colours
        im = ST.wobble(im, amp=2.0, seed=seed)
        im = ST.texturize(im, amt=.06, grain=.5, seed=seed)
        im = ST.grade(im, sat=.92, warm=.03).convert("RGBA")
    out = shade(im, spec.get("vignette", 60))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + ".png")
    out.save(path)
    fgk = spec.get("fg", "none")
    fg = draw_fg(fgk, nite, seed)
    fgp = os.path.join(OUT, name + "_fg.png")
    parp = os.path.join(OUT, name + "_fg.par")
    if fg is not None:
        fg.save(fgp)
        with open(parp, "w") as fh:
            fh.write("1.0" if fgk == "deskfront" else "1.15")          # desk front must stay glued to the world
    elif os.path.exists(fgp) and name.startswith("demo_"):
        os.remove(fgp)
    print("wrote", path, "(+fg)" if fg is not None else "")
    return path


def from_image(name, path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    tw = min(w, h * 9 / 16)
    th = tw * 16 / 9
    x0, y0 = (w - tw) / 2, (h - th) / 2
    im = im.crop((int(x0), int(y0), int(x0 + tw), int(y0 + th))).resize((W, H), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name + ".png")
    im.save(p)
    print("wrote", p)
    return p


DEMOS = {
    "demo_meadow": dict(sky="day", ground="grass", far="hills", fg="grass",
                        items=[("tree", 70), ("house", 610, .9), ("fence", 180, 520, .8), ("bush", 250, .6)]),
    "demo_desert": dict(sky="sunset", ground="sand", far="dunes", items=[("cactus", 90), ("palm", 650, .9), ("tent", 560, .7), ("rock", 200, .6)]),
    "demo_snow": dict(sky="day", ground="snow", far="mountains", fg="snow", items=[("pine", 80), ("pine", 640, .8), ("hut", 540, .7)],
                      palette=dict(sky_top=(120, 170, 220))),
    "demo_citynight": dict(sky="night", ground="road", far="city", items=[("lamp", 90), ("lamp", 630), ("bush", 640, .6)]),
    "demo_village": dict(sky="dusk", ground="dirt", far="forest", fg="bushes", items=[("hut", 110, .9), ("well", 600, .8), ("tree", 680, .8)]),
    "demo_beach": dict(sky="day", ground="sand", far="sea", items=[("palm", 60), ("palm", 680, .8), ("rock", 600, .5)]),
    "demo_room": dict(indoor="room", fg="plants"),
    "demo_cafe": dict(indoor="cafe"),
    "demo_shop": dict(indoor="shop"),
    "demo_lab": dict(indoor="lab"),
    "demo_temple": dict(indoor="temple"),
    "demo_palace": dict(indoor="palace", sky="night"),
}


def demo():
    tiles = []
    for n, sp in DEMOS.items():
        p = paint(n, sp)
        im = Image.open(p).convert("RGBA")
        fp = p.replace(".png", "_fg.png")
        if os.path.exists(fp):
            im.alpha_composite(Image.open(fp))
        t = im.resize((240, 427))
        ImageDraw.Draw(t).text((6, 4), n, fill=(255, 255, 255))
        d = ImageDraw.Draw(t)
        d.line([(0, 330), (240, 330)], fill=(255, 0, 0), width=1)   # feet line marker (screen y 990)
        tiles.append(t)
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 244, rows * 431), (30, 30, 30))
    for i, t in enumerate(tiles):
        sheet.paste(t.convert("RGB"), ((i % cols) * 244, (i // cols) * 431))
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    sp = os.path.join(HERE, "out", "paint_demo.png")
    sheet.save(sp)
    print("sheet", sp)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
    elif a[0] == "--demo":
        demo()
    elif a[0] == "--image":
        from_image(a[1], a[2])
    else:
        spec = json.loads(a[1]) if len(a) > 1 else {}
        spec["items"] = [tuple(i) for i in spec.get("items", [])]
        paint(a[0], spec)
