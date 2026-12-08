# -*- coding: utf-8 -*-
"""Study / bedroom with a desk, for paint.py (indoor="bedroom" = night, indoor="study" = daylight).
Characters sit BEHIND the desk: the desk top is painted in the background, the desk front panel is the `fg="deskfront"` layer
(drawn over their legs). Item signature as in kit_home: item(d, im, bx, by, s, seed); canvas 1080x1920."""
import math
from PIL import Image, ImageDraw, ImageFilter
from kit_home import OL, WHITE, mix, rr, rng, draw_planks, _leaf

DESK_BACK, DESK_FRONT = 1170, 1262          # canvas y of the desk's far edge and near edge (screen 780 / 841)
WOOD = (176, 124, 82)


def draw_study(im, pal, seed, GL, W, H, C, fill_rect, night):
    from style import stains
    if night:
        wall = C(pal.get("wall", (26, 36, 72)))
        floor = (70, 56, 64)
    else:
        wall = C(pal.get("wall", (126, 150, 166)))
        floor = (176, 150, 120)
    fill_rect(im, [0, 0, W, GL], mix(wall, OL, .28), mix(wall, WHITE, .06))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 60], fill=mix(wall, OL, .35))
    d.line([(0, 60), (W, 60)], fill=OL, width=3)
    stains(im, seed, (0, 80, W, GL - 150), n=10, col=mix(wall, OL, .5), op=.14)
    d = ImageDraw.Draw(im)
    d.rectangle([0, GL - 70, W, GL], fill=mix(wall, WHITE, .3 if not night else .08), outline=OL, width=4)
    pal2 = dict(pal)
    pal2.setdefault("floor_col", floor)
    draw_planks(im, GL, W, H, pal2, seed)
    if not night:                                   # sun through the window: slanted light on wall and floor
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        for ox in (0, 330):
            ld.polygon([(120 + ox, 120), (330 + ox, 120), (700 + ox, GL), (480 + ox, GL)], fill=(255, 244, 200, 46))
            ld.polygon([(480 + ox, GL), (700 + ox, GL), (880 + ox, H), (560 + ox, H)], fill=(255, 244, 200, 40))
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10)))


# ---------------------------------------------------------------- items
def bed(d, im, bx, by, s, seed):
    """single bed seen from the foot: frame, mattress, duvet, pillow. width 520*s"""
    w = 520 * s
    x0, x1 = bx - w / 2, bx + w / 2
    top = by - 250 * s
    frame = (96, 70, 56)
    d.rectangle([x0, top - 120 * s, x1, by - 40 * s], fill=frame, outline=OL, width=5)               # headboard
    d.rectangle([x0 - 6, by - 150 * s, x1 + 6, by - 20 * s], fill=mix(frame, WHITE, .12), outline=OL, width=5)  # base
    rr(d, [x0 + 14, by - 250 * s, x1 - 14, by - 140 * s], (86, 100, 148), r=18 * s, w=4)                # duvet
    rr(d, [x0 + 40 * s, top - 40 * s, x0 + 230 * s, top + 40 * s], (214, 218, 232), r=26 * s, w=4)      # pillow
    for k in range(4):
        d.line([(x0 + 40, by - 230 * s + k * 26 * s), (x1 - 40, by - 224 * s + k * 26 * s)], fill=mix((86, 100, 148), OL, .25), width=3)
    for lx in (x0 + 10, x1 - 40):
        d.rectangle([lx, by - 24 * s, lx + 30, by], fill=OL)


def chair_back(d, im, bx, by, s, seed):
    """office-chair back behind the person's shoulders. width 330*s"""
    w = 330 * s
    c = (66, 72, 92)
    rr(d, [bx - w / 2, by - 330 * s, bx + w / 2, by - 120 * s], c, r=46 * s, w=5, hl=.3)


def bin_(d, im, bx, by, s, seed):
    r = rng(seed)
    d.polygon([(bx - 58 * s, by - 130 * s), (bx + 58 * s, by - 130 * s), (bx + 46 * s, by), (bx - 46 * s, by)], fill=(64, 70, 84), outline=OL)
    for k in range(7):
        x = bx - 50 * s + k * 16 * s
        d.line([(x, by - 126 * s), (x + (k - 3) * 2, by - 6)], fill=mix((64, 70, 84), OL, .4), width=2)
    for k in range(3):
        px, py = bx - 30 * s + k * 30 * s, by - 140 * s - r.randint(0, 20)
        d.polygon([(px, py), (px + 34 * s, py - 8), (px + 28 * s, py + 30 * s), (px - 6, py + 22 * s)], fill=(236, 232, 220), outline=OL)


def corkboard(d, im, bx, by, s, seed):
    """cork board with papers + sticky notes. hangs around canvas y 560"""
    r = rng(seed)
    w, h = 360 * s, 250 * s
    x0, y0 = bx - w / 2, 520 * s
    d.rectangle([x0 - 10, y0 - 10, x0 + w + 10, y0 + h + 10], fill=(120, 84, 56), outline=OL, width=4)
    d.rectangle([x0, y0, x0 + w, y0 + h], fill=(188, 148, 102))
    for _ in range(90):
        x, y = x0 + r.randint(0, int(w)), y0 + r.randint(0, int(h))
        d.ellipse([x, y, x + 4, y + 3], fill=(150, 112, 76))
    for (ox, oy, ww, hh, c, rot) in ((20, 24, 120, 150, (240, 238, 226), -3), (170, 40, 110, 130, (232, 226, 214), 2),
                                     (150, 170, 64, 64, (250, 226, 120), 4), (270, 150, 70, 70, (236, 156, 160), -5), (40, 190, 60, 50, (150, 200, 236), 3)):
        cx, cy = x0 + ox * s, y0 + oy * s
        a = math.radians(rot)
        pts = [(cx + (px * math.cos(a) - py * math.sin(a)) * s, cy + (px * math.sin(a) + py * math.cos(a)) * s) for px, py in ((0, 0), (ww, 0), (ww, hh), (0, hh))]
        d.polygon(pts, fill=c, outline=OL)
        for k in range(int(hh * .7 // 16)):
            yy = 20 + k * 16
            d.line([(cx + 10 * s, cy + yy * s), (cx + (ww - 12 - r.randint(0, 30)) * s, cy + yy * s + rot)], fill=mix(c, OL, .4), width=2)
        d.ellipse([cx + ww * s / 2 - 6, cy - 5, cx + ww * s / 2 + 6, cy + 7], fill=(200, 70, 60), outline=OL, width=2)


def desk_top(d, im, bx, by, s, seed):
    """the desk top seen from slightly above (the front panel is the deskfront fg layer). width 960*s"""
    w = 960 * s
    x0, x1 = bx - w / 2, bx + w / 2
    yb, yf = DESK_BACK, DESK_FRONT
    d.rectangle([x0 + 30, yb - 4, x1 - 30, yb + 6], fill=OL)                                 # shadow under the back edge
    d.polygon([(x0 + 40, yb), (x1 - 40, yb), (x1 + 20, yf), (x0 - 20, yf)], fill=WOOD, outline=OL)
    d.polygon([(x0 + 40, yb), (x1 - 40, yb), (x1 - 30, yb + 12), (x0 + 30, yb + 12)], fill=mix(WOOD, OL, .22))
    r = rng(seed)
    for k in range(9):
        t = (k + 1) / 10
        xa, xb = x0 + 40 + (w - 80) * t, x0 - 20 + (w + 40) * t
        d.line([(xa, yb + 14), (xb, yf - 4)], fill=mix(WOOD, OL, .10 + .04 * r.rand()), width=2)
    d.polygon([(x0 - 20, yf), (x1 + 20, yf), (x1 + 20, yf + 16), (x0 - 20, yf + 16)], fill=mix(WOOD, WHITE, .15), outline=OL)
    d.line([(x0 - 14, yf + 3), (x1 + 14, yf + 3)], fill=mix(WOOD, WHITE, .5), width=3)


def desk_front_fg(W, H, night):
    """transparent layer: the desk's front panel (covers the sitting person's legs) + side shadows"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, x1, yf = 40, 1040, DESK_FRONT + 16
    wood = mix(WOOD, OL, .18 if not night else .35)
    d.rectangle([x0, yf, x1, H], fill=wood + (255,), outline=OL + (255,), width=5)
    d.rectangle([x0 + 8, yf + 4, x1 - 8, yf + 20], fill=mix(wood, WHITE, .12) + (255,))
    for (a, b) in ((x0 + 50, x0 + 330), (x1 - 330, x1 - 50)):                              # two drawers
        d.rectangle([a, yf + 60, b, yf + 280], fill=mix(wood, WHITE, .06) + (255,), outline=OL + (255,), width=4)
        d.rounded_rectangle([(a + b) / 2 - 50, yf + 150, (a + b) / 2 + 50, yf + 172], 8, fill=mix((180, 176, 170), OL, .2 if night else 0) + (255,), outline=OL + (255,), width=3)
    return lay


STUDY_ITEMS = dict(bed=bed, chair_back=chair_back, bin=bin_, corkboard=corkboard, desk_top=desk_top)
STUDY_WALL = {"corkboard"}
STUDY_FLOOR = set()
