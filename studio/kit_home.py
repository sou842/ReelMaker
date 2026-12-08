# -*- coding: utf-8 -*-
"""Detailed home / kitchen objects + the 'apartment' room for paint.py. Same item signature as paint.py:
item(d, im, bx, by, s, seed)  bx = canvas x (centre), by = base y, s = scale. Sizes are in canvas px at s=1
(1080x1920 canvas; one person is ~780 px tall)."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OL = (46, 36, 34)          # ink: warm dark brown, not pure black
WHITE = (255, 255, 255)


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def rr(d, box, fill, r=8, w=4, hl=.22, sh=.16):
    """rounded box with ink outline, light top edge and darker bottom edge (a bit of volume)"""
    x0, y0, x1, y1 = [float(v) for v in box]
    d.rounded_rectangle([x0, y0, x1, y1], r, fill=fill, outline=OL, width=w)
    hh = max(3, (y1 - y0) * .07)
    if x1 - x0 > 14 and y1 - y0 > 14:
        d.rectangle([x0 + w, y0 + w, x1 - w, y0 + w + hh], fill=mix(fill, WHITE, hl))
        d.rectangle([x0 + w, y1 - w - hh, x1 - w, y1 - w], fill=mix(fill, OL, sh))
        d.line([(x0 + w + 1, y0 + w), (x0 + w + 1, y1 - w)], fill=mix(fill, WHITE, hl * .6), width=3)


def lines(d, pts, col=OL, w=3):
    d.line([tuple(p) for p in pts], fill=col, width=int(w))


def rng(seed):
    return np.random.RandomState(seed)


# ---------------------------------------------------------------- kitchen
def fridge(d, im, bx, by, s, seed):
    w, h = 300 * s, 800 * s
    x0, y0 = bx - w / 2, by - h
    col = (120, 142, 156)
    d.rounded_rectangle([x0 + 10 * s, by - 14 * s, bx + w / 2 - 10 * s, by], 4, fill=OL)           # feet
    rr(d, [x0, y0, bx + w / 2, by - 14 * s], col, r=16 * s, w=5)
    cut = y0 + h * .40
    d.line([(x0 + 3, cut), (bx + w / 2 - 3, cut)], fill=OL, width=6)
    d.line([(x0 + 3, cut + 7), (bx + w / 2 - 3, cut + 7)], fill=mix(col, WHITE, .25), width=3)
    d.rectangle([bx + w / 2 - 34 * s, y0 + 14, bx + w / 2 - 6, by - 20 * s], fill=mix(col, OL, .16))     # shaded right edge
    for yy, hh in ((y0 + h * .10, 150 * s), (cut + 40 * s, 190 * s)):                                      # handles
        rr(d, [x0 + 26 * s, yy, x0 + 44 * s, yy + hh], mix(col, WHITE, .35), r=7, w=3, hl=.1, sh=.1)
    # magnets + notes
    r = rng(seed)
    for (px, py, pw, ph, c) in ((120, 110, 58, 82, (244, 240, 226)), (205, 150, 46, 46, (250, 226, 120))):
        X, Y = x0 + px * s, y0 + py * s
        d.rectangle([X, Y, X + pw * s, Y + ph * s], fill=c, outline=OL, width=3)
        for k in range(int(ph * s // 14) - 1):
            d.line([(X + 6, Y + 14 + k * 12), (X + pw * s - 6 - r.randint(0, 14), Y + 14 + k * 12)], fill=mix(c, OL, .45), width=2)
        d.ellipse([X + pw * s / 2 - 7, Y - 7, X + pw * s / 2 + 7, Y + 7], fill=(206, 96, 70), outline=OL, width=2)


def kitchen_run(d, im, bx, by, s, seed):
    """lower cabinets + cream counter + tiles + stove with pan, kettle, boards, jars. width 640*s"""
    w = 640 * s
    x0, x1 = bx - w / 2, bx + w / 2
    cab = (178, 180, 152)
    ctop = by - 420 * s
    # tiled backsplash on the wall
    d.rectangle([x0, ctop - 250 * s, x1, ctop], fill=(236, 232, 218), outline=OL, width=4)
    t = 46 * s
    for i in range(int(w / t) + 1):
        d.line([(x0 + i * t, ctop - 250 * s), (x0 + i * t, ctop)], fill=mix((236, 232, 218), OL, .3), width=2)
    for j in range(int(250 * s / t) + 1):
        d.line([(x0, ctop - j * t), (x1, ctop - j * t)], fill=mix((236, 232, 218), OL, .3), width=2)
    # things on the counter (behind the slab edge)
    kx = x0 + 90 * s                                           # kettle
    d.ellipse([kx - 8 * s, ctop - 16 * s, kx + 74 * s, ctop + 2], fill=(150, 140, 130))
    rr(d, [kx, ctop - 120 * s, kx + 66 * s, ctop], (176, 204, 206), r=14 * s, w=4)
    d.polygon([(kx + 66 * s, ctop - 90 * s), (kx + 92 * s, ctop - 104 * s), (kx + 88 * s, ctop - 84 * s), (kx + 66 * s, ctop - 70 * s)], fill=(176, 204, 206), outline=OL)
    d.arc([kx - 16 * s, ctop - 128 * s, kx + 40 * s, ctop - 60 * s], 190, 340, fill=OL, width=5)
    d.rectangle([kx + 22 * s, ctop - 134 * s, kx + 44 * s, ctop - 120 * s], fill=OL)
    for k, (cx, hh, c) in enumerate(((x0 + 235 * s, 150, (200, 160, 110)), (x0 + 272 * s, 126, (186, 142, 96)))):      # boards
        d.polygon([(cx, ctop), (cx + 34 * s, ctop), (cx + 30 * s, ctop - hh * s), (cx + 6 * s, ctop - (hh + 8) * s)], fill=c, outline=OL)
        d.ellipse([cx + 14 * s, ctop - (hh - 22) * s, cx + 24 * s, ctop - (hh - 32) * s], fill=mix(c, OL, .5))
    for cx, hh, c in ((x0 + 330 * s, 64, (190, 174, 150)), (x0 + 380 * s, 56, (110, 130, 150))):                        # jars
        rr(d, [cx, ctop - hh * s, cx + 40 * s, ctop], c, r=7, w=3)
    # stove (right) with a pan
    sx0 = x0 + 430 * s
    rr(d, [sx0, ctop - 8 * s, x1 - 14 * s, ctop + 4], (60, 62, 66), r=4, w=3, hl=.3)
    d.ellipse([sx0 + 24 * s, ctop - 56 * s, sx0 + 150 * s, ctop - 10 * s], fill=(52, 54, 58), outline=OL, width=4)
    d.line([(sx0 + 150 * s, ctop - 34 * s), (x1 - 8 * s, ctop - 40 * s)], fill=OL, width=12)
    d.ellipse([sx0 + 40 * s, ctop - 48 * s, sx0 + 134 * s, ctop - 20 * s], fill=(34, 34, 38))
    # cabinet body + doors
    d.rectangle([x0, ctop, x1, by], fill=cab, outline=OL, width=5)
    n = 4
    dw = w / n
    for i in range(n):
        X0 = x0 + i * dw + 8
        rr(d, [X0, ctop + 40 * s, X0 + dw - 16, by - 36 * s], mix(cab, WHITE, .06), r=6, w=3, hl=.18, sh=.10)
        hx = X0 + (dw - 16) * (.84 if i % 2 == 0 else .16)
        rr(d, [hx - 4, ctop + 62 * s, hx + 4, ctop + 62 * s + 56 * s], (94, 92, 90), r=3, w=2, hl=.1, sh=.1)
    d.rectangle([x0, by - 34 * s, x1, by], fill=mix(cab, OL, .55), outline=OL, width=4)                                # plinth
    # counter slab with front lip
    d.rectangle([x0 - 18, ctop - 4, x1 + 18, ctop + 36 * s], fill=(238, 232, 212), outline=OL, width=5)
    d.rectangle([x0 - 14, ctop - 1, x1 + 14, ctop + 8], fill=mix((238, 232, 212), WHITE, .6))
    d.rectangle([x0 - 14, ctop + 24 * s, x1 + 14, ctop + 33 * s], fill=mix((238, 232, 212), OL, .16))


def cabinets_up(d, im, bx, by, s, seed):
    """wall cabinets with a range hood on the right. width 640*s, bottom 840*s above the base"""
    w = 640 * s
    x0, x1 = bx - w / 2, bx + w / 2
    y1, y0 = by - 840 * s, by - 1130 * s
    cab = (178, 180, 152)
    cw = w * .6
    d.rectangle([x0, y0, x0 + cw, y1], fill=cab, outline=OL, width=5)
    for i in range(2):
        X = x0 + 8 + i * (cw / 2)
        rr(d, [X, y0 + 10, X + cw / 2 - 16, y1 - 10], mix(cab, WHITE, .06), r=6, w=3, hl=.18, sh=.10)
        hx = X + (cw / 2 - 16) * (.84 if i == 0 else .16)
        rr(d, [hx - 4, y1 - 96 * s, hx + 4, y1 - 36 * s], (94, 92, 90), r=3, w=2, hl=.1, sh=.1)
    # hood: slanted metal box + flue
    hx0 = x0 + cw + 24 * s
    d.rectangle([hx0 + 70 * s, 70, x1 - 10 * s, y1 - 120 * s], fill=(176, 182, 190), outline=OL, width=4)
    d.rectangle([hx0 + 70 * s, 70, hx0 + 92 * s, y1 - 120 * s], fill=(198, 204, 212))
    d.polygon([(hx0 + 40 * s, y1 - 120 * s), (x1 + 80 * s, y1 - 120 * s), (x1 + 80 * s, y1 - 28 * s), (hx0, y1)], fill=(164, 172, 180), outline=OL)
    d.rectangle([hx0, y1 - 20 * s, x1 + 80 * s, y1], fill=(120, 128, 138), outline=OL, width=4)
    for i in range(3):
        d.ellipse([hx0 + (60 + i * 36) * s, y1 - 80 * s, hx0 + (74 + i * 36) * s, y1 - 66 * s], fill=(70, 74, 82), outline=OL, width=2)


# ---------------------------------------------------------------- living
def door(d, im, bx, by, s, seed):
    w, h = 330 * s, 880 * s
    x0, y0 = bx - w / 2, by - h
    wood = (168, 128, 98)
    d.rectangle([x0 - 22 * s, y0 - 22 * s, bx + w / 2 + 22 * s, by], fill=(190, 150, 118), outline=OL, width=5)          # frame
    d.rectangle([x0, y0, bx + w / 2, by], fill=wood, outline=OL, width=5)
    r = rng(seed)
    for i in range(8):                                                                                                    # grain
        gx = x0 + 18 + i * (w - 36) / 7
        d.line([(gx + r.randint(-6, 6), y0 + 20), (gx + r.randint(-10, 10), by - 20)], fill=mix(wood, OL, .12), width=3)
    d.rectangle([x0, y0, x0 + 18 * s, by], fill=mix(wood, OL, .12))                                                       # edge shade
    d.ellipse([bx + 4 * s, y0 + 150 * s, bx + 24 * s, y0 + 170 * s], fill=(232, 190, 90), outline=OL, width=3)            # peephole
    px, py = bx + w / 2 - 70 * s, y0 + 470 * s
    rr(d, [px - 14 * s, py - 50 * s, px + 14 * s, py + 90 * s], (206, 208, 210), r=8, w=3)                               # plate
    d.rounded_rectangle([px - 86 * s, py - 12 * s, px + 12 * s, py + 14 * s], 10, fill=(200, 202, 204), outline=OL, width=3)  # handle
    d.ellipse([px - 7, py + 34 * s, px + 7, py + 48 * s], fill=OL)


def plant_tall(d, im, bx, by, s, seed):
    r = rng(seed)
    d.polygon([(bx - 62 * s, by - 150 * s), (bx + 62 * s, by - 150 * s), (bx + 46 * s, by), (bx - 46 * s, by)], fill=(196, 112, 90), outline=OL)
    d.line([(bx - 62 * s, by - 150 * s), (bx + 62 * s, by - 150 * s), (bx + 46 * s, by), (bx - 46 * s, by), (bx - 62 * s, by - 150 * s)], fill=OL, width=5)
    d.rectangle([bx - 70 * s, by - 176 * s, bx + 70 * s, by - 146 * s], fill=(208, 124, 100), outline=OL, width=4)
    d.rectangle([bx - 62 * s, by - 170 * s, bx - 40 * s, by - 156 * s], fill=mix((208, 124, 100), WHITE, .3))
    for k in range(9):
        a = math.radians(-90 + (k - 4) * 15 + r.uniform(-4, 4))
        ln = (330 + r.uniform(-60, 120)) * s
        sx, sy = bx + (k - 4) * 8 * s, by - 160 * s
        ex, ey = sx + math.cos(a) * ln * .55, sy + math.sin(a) * ln
        d.line([(sx, sy), ((sx + ex) / 2 + 12 * s * (k - 4) / 4, (sy + ey) / 2), (ex, ey)], fill=(70, 120, 70), width=int(5 * s) + 1)
        _leaf(d, ex, ey, math.degrees(a) + 90, 150 * s, 66 * s, (84, 140, 84) if k % 2 else (96, 154, 92))
    for k in range(4):
        a = math.radians(-90 + (k - 1.5) * 52)
        sx, sy = bx, by - 160 * s
        ex, ey = sx + math.cos(a) * 190 * s, sy + math.sin(a) * 130 * s
        _leaf(d, ex, ey, math.degrees(a) + 90, 130 * s, 58 * s, (110, 164, 96))


def _leaf(d, x, y, ang_deg, ln, wd, col):
    """a leaf whose base is at (x, y) pointing along ang_deg (0 = up)"""
    a = math.radians(ang_deg)
    ux, uy = math.sin(a), -math.cos(a)
    nx, ny = -uy, ux
    pts = []
    for i in range(11):
        t = i / 10
        wv = math.sin(t * math.pi) ** .8 * wd / 2
        pts.append((x + ux * ln * t + nx * wv, y + uy * ln * t + ny * wv))
    for i in range(10, -1, -1):
        t = i / 10
        wv = math.sin(t * math.pi) ** .8 * wd / 2
        pts.append((x + ux * ln * t - nx * wv, y + uy * ln * t - ny * wv))
    d.polygon(pts, fill=col, outline=OL)
    d.line([(x, y), (x + ux * ln * .9, y + uy * ln * .9)], fill=mix(col, OL, .35), width=3)
    d.polygon(pts[:11] + [(x + ux * ln * .5, y + uy * ln * .5)], fill=mix(col, WHITE, .10))


def wshelf(d, im, bx, by, s, seed):
    """wall shelf with books, a potted vine, a pencil cup. by is ignored; hangs at y ~ 560 (+/- by offset)"""
    r = rng(seed)
    w = 420 * s
    y = 560 * s + 0
    x0, x1 = bx - w / 2, bx + w / 2
    wood = (176, 136, 100)
    cols = [(86, 110, 130), (200, 100, 84), (226, 196, 120), (120, 150, 110), (232, 228, 214)]
    x = x0 + 120 * s
    for i in range(5):                                                                              # books
        hh = (96 + r.randint(0, 34)) * s
        c = cols[i % len(cols)]
        d.rectangle([x, y - hh, x + 22 * s, y], fill=c, outline=OL, width=3)
        d.line([(x + 6, y - hh + 14), (x + 6, y - 14)], fill=mix(c, OL, .3), width=2)
        x += 24 * s
    d.polygon([(x, y), (x + 20 * s, y), (x + 90 * s, y - 100 * s), (x + 70 * s, y - 108 * s)], fill=(226, 196, 120), outline=OL)      # leaning book
    px = x0 + 40 * s                                                                                # pot with vine
    d.polygon([(px - 30 * s, y - 70 * s), (px + 30 * s, y - 70 * s), (px + 22 * s, y), (px - 22 * s, y)], fill=(204, 120, 96), outline=OL)
    for k in range(7):
        a = -90 + (k - 3) * 22
        _leaf(d, px, y - 70 * s, a + 90, (70 + r.randint(0, 40)) * s, 34 * s, (88, 148, 88))
    for k in range(4):                                                                              # hanging vine
        vx = px - 10 * s + k * 8 * s
        d.line([(vx, y - 40 * s), (vx - 14 * s, y + 80 * s), (vx + 6 * s, y + 170 * s + k * 30 * s)], fill=(80, 130, 80), width=4)
        for j in range(4):
            _leaf(d, vx - 10 * s + j * 4, y + (50 + j * 36 + k * 8) * s, 180 + r.randint(-40, 40), 34 * s, 22 * s, (92, 152, 92))
    cx = x1 - 36 * s                                                                                # pencil cup
    rr(d, [cx - 24 * s, y - 56 * s, cx + 24 * s, y], (214, 120, 110), r=6, w=3)
    for k, c in enumerate(((240, 200, 80), (80, 120, 180), (220, 90, 80))):
        d.line([(cx - 10 * s + k * 10 * s, y - 56 * s), (cx - 16 * s + k * 14 * s, y - 100 * s)], fill=c, width=6)
    d.rectangle([x0, y, x1, y + 20 * s], fill=wood, outline=OL, width=4)                           # board
    d.rectangle([x0 + 3, y + 3, x1 - 3, y + 8], fill=mix(wood, WHITE, .3))
    for bxx in (x0 + 60 * s, x1 - 60 * s):                                                         # brackets
        d.polygon([(bxx, y + 20 * s), (bxx + 16 * s, y + 20 * s), (bxx, y + 80 * s)], fill=mix(wood, OL, .2), outline=OL)


def notes(d, im, bx, by, s, seed):
    """pinned papers and sticky notes. hangs around y ~ 700"""
    r = rng(seed)
    y = 700 * s
    items = [(-110, 0, 110, 130, (244, 240, 226), -3), (20, 20, 100, 120, (240, 226, 224), 2), (-30, 160, 70, 70, (250, 226, 120), 4),
             (80, 170, 66, 66, (238, 170, 170), -5)]
    for ox, oy, ww, hh, c, rot in items:
        cx, cy = bx + ox * s, y + oy * s
        a = math.radians(rot)
        pts = [(cx + (px * math.cos(a) - py * math.sin(a)) * s, cy + (px * math.sin(a) + py * math.cos(a)) * s)
               for px, py in ((0, 0), (ww, 0), (ww, hh), (0, hh))]
        d.polygon(pts, fill=c, outline=OL)
        for k in range(int(hh * .7 // 14)):
            yy = 18 + k * 14
            d.line([(cx + 10 * s, cy + yy * s), (cx + (ww - 10 - r.randint(0, 24)) * s, cy + yy * s + rot)], fill=mix(c, OL, .4), width=2)
        d.ellipse([cx + ww * s / 2 - 6, cy - 6, cx + ww * s / 2 + 6, cy + 6], fill=(200, 84, 70), outline=OL, width=2)


def pendant(d, im, bx, by, s, seed):
    from PIL import ImageDraw as _D
    d.line([(bx, 0), (bx, 330 * s)], fill=OL, width=5)
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    _D.Draw(g).ellipse([bx - 260 * s, 330 * s - 80, bx + 260 * s, 330 * s + 380 * s], fill=(255, 226, 150, 70))
    g = g.filter(ImageFilter.GaussianBlur(70))
    im.alpha_composite(g)
    d = _D.Draw(im)
    d.pieslice([bx - 130 * s, 320 * s, bx + 130 * s, 320 * s + 190 * s], 180, 360, fill=(84, 112, 104), outline=OL, width=5)
    d.arc([bx - 110 * s, 334 * s, bx + 110 * s, 320 * s + 160 * s], 200, 250, fill=mix((84, 112, 104), WHITE, .35), width=8)
    d.rectangle([bx - 130 * s, 320 * s + 94 * s, bx + 130 * s, 320 * s + 108 * s], fill=(70, 96, 90), outline=OL, width=4)
    d.rectangle([bx - 14 * s, 296 * s, bx + 14 * s, 326 * s], fill=(60, 60, 64), outline=OL, width=3)
    d.ellipse([bx - 30 * s, 320 * s + 100 * s, bx + 30 * s, 320 * s + 150 * s], fill=(255, 244, 200), outline=OL, width=3)


def desk_pc(d, im, bx, by, s, seed):
    w = 420 * s
    x0, x1 = bx - w / 2, bx + w / 2
    top = by - 330 * s
    wood = (166, 120, 84)
    d.rectangle([x0 + 20 * s, top + 24 * s, x0 + 36 * s, by], fill=mix(wood, OL, .25), outline=OL, width=3)
    d.rectangle([x1 - 36 * s, top + 24 * s, x1 - 20 * s, by], fill=mix(wood, OL, .25), outline=OL, width=3)
    rr(d, [x0 + 70 * s, top + 24 * s, x0 + 190 * s, by - 6], (58, 58, 64), r=6, w=4, hl=.15)                       # tower
    for k in range(3):
        d.rectangle([x0 + 84 * s, top + 60 * s + k * 26 * s, x0 + 176 * s, top + 70 * s + k * 26 * s], fill=(34, 34, 40))
    d.ellipse([x0 + 124 * s, by - 80 * s, x0 + 136 * s, by - 68 * s], fill=(96, 200, 120), outline=OL, width=2)
    rr(d, [bx - 110 * s, top - 250 * s, bx + 100 * s, top - 30 * s], (60, 62, 70), r=10, w=5, hl=.1)               # monitor
    d.rectangle([bx - 96 * s, top - 236 * s, bx + 86 * s, top - 62 * s], fill=(122, 160, 190))
    d.polygon([(bx - 96 * s, top - 236 * s), (bx - 20 * s, top - 236 * s), (bx - 96 * s, top - 150 * s)], fill=(146, 182, 208))
    d.rectangle([bx - 14 * s, top - 30 * s, bx + 6 * s, top], fill=(60, 62, 70), outline=OL, width=3)
    d.rectangle([x0, top, x1, top + 26 * s], fill=wood, outline=OL, width=5)                                        # desk top
    d.rectangle([x0 + 4, top + 4, x1 - 4, top + 11], fill=mix(wood, WHITE, .3))
    rr(d, [bx - 100 * s, top - 14 * s, bx + 70 * s, top], (210, 212, 216), r=4, w=3)                               # keyboard
    d.ellipse([bx + 100 * s, top - 14 * s, bx + 138 * s, top], fill=(210, 212, 216), outline=OL, width=3)           # mouse
    rr(d, [x1 - 90 * s, top - 64 * s, x1 - 40 * s, top], (210, 120, 110), r=6, w=3)                                 # pencil cup
    for k, c in enumerate(((240, 200, 80), (80, 120, 180), (80, 160, 100))):
        d.line([(x1 - 80 * s + k * 14 * s, top - 64 * s), (x1 - 86 * s + k * 18 * s, top - 104 * s)], fill=c, width=6)


def sofa(d, im, bx, by, s, seed):
    w = 560 * s
    x0, x1 = bx - w / 2, bx + w / 2
    col = (116, 140, 130)
    rr(d, [x0 + 40 * s, by - 380 * s, x1 - 40 * s, by - 150 * s], mix(col, WHITE, .06), r=30 * s, w=5)               # back
    rr(d, [x0, by - 260 * s, x0 + 90 * s, by - 40 * s], col, r=26 * s, w=5)                                         # arms
    rr(d, [x1 - 90 * s, by - 260 * s, x1, by - 40 * s], col, r=26 * s, w=5)
    for i in range(2):                                                                                             # seat cushions
        cx0 = x0 + 90 * s + i * (w - 180 * s) / 2
        rr(d, [cx0, by - 200 * s, cx0 + (w - 180 * s) / 2, by - 60 * s], mix(col, WHITE, .1), r=20 * s, w=4)
    for xx in (x0 + 30 * s, x1 - 50 * s):
        d.rectangle([xx, by - 40 * s, xx + 20 * s, by], fill=(90, 66, 50), outline=OL, width=3)


def rug(d, im, bx, by, s, seed):
    """floor rug, drawn flat under everything (by is the floor line)"""
    y = by + 330 * s
    d.ellipse([bx - 340 * s, y - 70 * s, bx + 340 * s, y + 70 * s], fill=(196, 120, 100), outline=OL, width=5)
    d.ellipse([bx - 290 * s, y - 52 * s, bx + 290 * s, y + 52 * s], outline=(240, 220, 190), width=6)
    d.ellipse([bx - 200 * s, y - 34 * s, bx + 200 * s, y + 34 * s], fill=(214, 150, 120))


def switch(d, im, bx, by, s, seed):
    y = by - 450 * s
    rr(d, [bx - 22 * s, y - 40 * s, bx + 22 * s, y + 40 * s], (240, 238, 228), r=6, w=3)
    for k in range(2):
        d.rectangle([bx - 8 * s, y - 28 * s + k * 34 * s, bx + 8 * s, y - 8 * s + k * 34 * s], fill=(206, 204, 196), outline=OL, width=2)


def frame_art(d, im, bx, by, s, seed):
    """framed picture on the wall, hangs at y ~ 600"""
    y = 600 * s
    w, h = 190 * s, 250 * s
    d.line([(bx, y - h / 2 - 90 * s), (bx - w / 4, y - h / 2), (bx + w / 4, y - h / 2), (bx, y - h / 2 - 90 * s)], fill=OL, width=2)
    d.rectangle([bx - w / 2, y - h / 2, bx + w / 2, y + h / 2], fill=(150, 112, 78), outline=OL, width=5)
    d.rectangle([bx - w / 2 + 16 * s, y - h / 2 + 16 * s, bx + w / 2 - 16 * s, y + h / 2 - 16 * s], fill=(232, 224, 204), outline=OL, width=3)
    d.polygon([(bx - w / 2 + 16 * s, y + h / 2 - 16 * s), (bx - 10 * s, y - 20 * s), (bx + 30 * s, y + 40 * s), (bx + 50 * s, y + 10 * s),
               (bx + w / 2 - 16 * s, y + h / 2 - 16 * s)], fill=(130, 160, 130), outline=OL)
    d.ellipse([bx + 20 * s, y - 70 * s, bx + 56 * s, y - 34 * s], fill=(240, 200, 110), outline=OL, width=2)


HOME_ITEMS = dict(fridge=fridge, kitchen_run=kitchen_run, cabinets_up=cabinets_up, door=door, plant_tall=plant_tall, wshelf=wshelf,
                  notes=notes, pendant=pendant, desk_pc=desk_pc, sofa=sofa, rug=rug, switch=switch, frame_art=frame_art)
HOME_WALL = {"cabinets_up", "wshelf", "notes", "pendant", "switch", "frame_art", "door"}     # drawn first (against the wall)
HOME_FLOOR = {"rug"}                                                                         # drawn before furniture


# ---------------------------------------------------------------- the room itself
def draw_apartment(im, pal, seed, GL, W, H, C, fill_rect):
    """cream wall with ceiling shade, stains, skirting board and a plank floor in perspective"""
    from style import stains
    wall = C(pal.get("wall", (234, 226, 204)))
    low = C(pal.get("wall2", (222, 212, 186)))
    fill_rect(im, [0, 0, W, GL], mix(wall, (190, 176, 150), .22), mix(wall, WHITE, .05))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 70], fill=mix(wall, WHITE, .35))                                   # coving
    d.line([(0, 70), (W, 70)], fill=mix(OL, wall, .25), width=3)
    d.rectangle([0, 70, W, 92], fill=mix(wall, OL, .06))
    stains(im, seed, (0, 100, W, GL - 150), n=9)
    stains(im, seed + 1, (0, 400, W, GL - 100), n=5, col=(90, 80, 70), op=.07)
    d = ImageDraw.Draw(im)
    d.rectangle([0, GL - 78, W, GL], fill=mix(wall, WHITE, .55), outline=OL, width=4)          # skirting
    d.rectangle([0, GL - 78, W, GL - 66], fill=mix(wall, WHITE, .85))
    d.line([(0, GL - 66), (W, GL - 66)], fill=mix(wall, OL, .35), width=2)
    draw_planks(im, GL, W, H, pal, seed)


def draw_planks(im, y0, W, H, pal, seed):
    r = rng(seed + 31)
    d = ImageDraw.Draw(im)
    base = pal.get("floor_col", (196, 156, 112))
    vx = W / 2
    n = 9
    cols = [vx + i * 190 for i in range(-n, n + 2)]
    rows = 5
    for ci in range(len(cols) - 1):
        xb0, xb1 = cols[ci], cols[ci + 1]
        xt0 = vx + (xb0 - vx) * .34
        xt1 = vx + (xb1 - vx) * .34
        ys = [y0 + (H - y0) * ((k + r.uniform(-.25, .25) * (0 < k < rows)) / rows) ** 1.75 for k in range(rows + 1)]
        ys[0], ys[-1] = y0, H
        for k in range(rows):
            ya, yb = ys[k], ys[k + 1]
            ta, tb = (ya - y0) / (H - y0), (yb - y0) / (H - y0)
            la = (xt0 + (xb0 - xt0) * ta, xt1 + (xb1 - xt1) * ta)
            lb = (xt0 + (xb0 - xt0) * tb, xt1 + (xb1 - xt1) * tb)
            tone = r.uniform(-.05, .05) + (.03 if (ci + k) % 3 == 0 else 0)
            c = mix(base, WHITE, tone) if tone > 0 else mix(base, OL, -tone)
            c = mix(c, (150, 108, 70), ta * .18)                                              # nearer = a touch darker
            d.polygon([(la[0], ya), (la[1], ya), (lb[1], yb), (lb[0], yb)], fill=c)
            for g in range(3):                                                                # wood grain
                u = r.uniform(.2, .8)
                gx = lambda t_: (xt0 + (xb0 - xt0) * t_) * (1 - u) + (xt1 + (xb1 - xt1) * t_) * u
                d.line([(gx(ta), ya), (gx(tb), yb)], fill=mix(c, OL, .10), width=2)
            d.line([(la[0], ya), (lb[0], yb)], fill=mix(base, OL, .55), width=3)              # plank edge
            d.line([(la[0], ya), (la[1], ya)], fill=mix(base, OL, .40), width=2)              # end joint
    d.line([(0, y0), (W, y0)], fill=OL, width=4)
