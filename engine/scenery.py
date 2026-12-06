# -*- coding: utf-8 -*-
"""Code-painted backgrounds (1080x1920): layered sky, haze, silhouettes, buildings, soft light, paper grain.
python scenery.py OUTDIR [name...]  -> writes OUTDIR/NAME.png"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
HOR = 1290          # horizon / ground line


def _rng(seed):
    return np.random.RandomState(seed)


def grad(top, bot, y0=0, y1=H, size=(W, H)):
    t = np.clip((np.arange(size[1]) - y0) / max(1, y1 - y0), 0, 1)[:, None, None]
    a = np.array(top, float)[None, None, :] * (1 - t) + np.array(bot, float)[None, None, :] * t
    return Image.fromarray(np.repeat(a, size[0], 1).astype(np.uint8), "RGB").convert("RGBA")


def glow(im, x, y, r, col, a=.8):
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(col) + (int(255 * a),))
    g = g.filter(ImageFilter.GaussianBlur(r * .45))
    im.alpha_composite(g)


def clouds(im, seed, y0, y1, col=(255, 255, 255), n=7, a=150):
    r = _rng(seed)
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    for _ in range(n):
        cx, cy = r.randint(0, W), r.randint(y0, y1)
        for k in range(5):
            rx, ry = r.randint(90, 190), r.randint(30, 60)
            d.ellipse([cx + k * 70 - rx, cy + r.randint(-20, 20) - ry, cx + k * 70 + rx, cy + r.randint(-20, 20) + ry], fill=col + (a,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))


def ridge(im, seed, base, amp, col, scale=380, haze=0.0, hazecol=(255, 255, 255), bottom=H):
    r = _rng(seed)
    ph = r.rand(4) * 6.28
    xs = np.arange(W)
    y = base - amp * (np.sin(xs / scale + ph[0]) * .5 + np.sin(xs / (scale * .37) + ph[1]) * .3 + np.sin(xs / (scale * .13) + ph[2]) * .12)
    g = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(g)
    d.polygon([(0, bottom)] + [(int(x), int(v)) for x, v in zip(xs, y)] + [(W, bottom)], fill=col + (255,))
    if haze:
        c = tuple(int(c1 * (1 - haze) + c2 * haze) for c1, c2 in zip(col, hazecol))
        g2 = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(g2).polygon([(0, bottom)] + [(int(x), int(v)) for x, v in zip(xs, y)] + [(W, bottom)], fill=c + (255,))
        g = g2
    im.alpha_composite(g)


def ground(im, y0, top, bot, lines=None, seed=1):
    g = grad(top, bot, y0, H)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rectangle([0, y0, W, H], fill=255)
    im.paste(g, (0, 0), mask)
    d = ImageDraw.Draw(im)
    if lines:
        r = _rng(seed)
        for i in range(26):
            y = y0 + (H - y0) * (i / 26) ** 1.6
            d.line([(0, y), (W, y)], fill=lines + (16,), width=2)
        for i in range(120):
            y = y0 + (H - y0) * r.rand() ** 1.5
            x = r.randint(0, W)
            d.line([(x, y), (x + 30 + (y - y0) * .25, y)], fill=lines + (40,), width=2)


def rect(d, x0, y0, x1, y1, col, ol=(30, 24, 22), w=5):
    d.rectangle([x0, y0, x1, y1], fill=col, outline=ol, width=w)


def poly(d, pts, col, ol=(30, 24, 22), w=5):
    d.polygon(pts, fill=col)
    d.line(pts + [pts[0]], fill=ol, width=w, joint="curve")


def shade(im, a=70):
    """soft top darkening + bottom vignette + paper grain"""
    v = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(v)
    d.rectangle([0, 0, W, H], fill=0)
    arr = np.zeros((H, W), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    arr = ((xx - W / 2) / (W / 2)) ** 2 * .5 + ((yy - H * .55) / (H * .6)) ** 2 * .5
    arr = np.clip(arr, 0, 1) ** 1.4 * a
    im.alpha_composite(Image.merge("RGBA", (Image.new("L", im.size, 0),) * 3 + (Image.fromarray(arr.astype(np.uint8)),)))
    g = (_rng(5).randn(H, W) * 4).astype(np.int16)
    a = np.array(im.convert("RGB")).astype(np.int16) + g[:, :, None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def blur_layer(im, rad):
    return im.filter(ImageFilter.GaussianBlur(rad))


def palm(im, x, y, h, lean=0.0, col=(60, 130, 70), trunk=(120, 84, 52)):
    d = ImageDraw.Draw(im)
    tx, ty = x + lean * h, y - h
    pts = [(x + (tx - x) * k + math.sin(k * 3) * 14 * lean, y + (ty - y) * k) for k in np.linspace(0, 1, 12)]
    d.line(pts, fill=trunk, width=int(h * .06))
    for a in (-165, -135, -105, -75, -45, -15, 15, 195):
        r = math.radians(a)
        L = h * .5
        p0 = (tx, ty)
        p1 = (tx + math.cos(r) * L * .55, ty + math.sin(r) * L * .55 - L * .45)
        p2 = (tx + math.cos(r) * L, ty + math.sin(r) * L * .3 + L * .38)
        left, right = [], []
        for k in np.linspace(0, 1, 14):
            x_ = (1 - k) ** 2 * p0[0] + 2 * (1 - k) * k * p1[0] + k * k * p2[0]
            y_ = (1 - k) ** 2 * p0[1] + 2 * (1 - k) * k * p1[1] + k * k * p2[1]
            wdt = math.sin(k * 3.14) * h * .055 + 2
            left.append((x_, y_ - wdt)); right.append((x_, y_ + wdt))
        d.polygon(left + right[::-1], fill=col, outline=(30, 24, 22))


def lantern(d, x, y, s=1.0):
    d.line([(x, y - 90 * s), (x, y - 40 * s)], fill=(30, 24, 22), width=4)
    d.ellipse([x - 34 * s, y - 40 * s, x + 34 * s, y + 40 * s], fill=(214, 48, 40), outline=(30, 24, 22), width=5)
    d.rectangle([x - 18 * s, y - 46 * s, x + 18 * s, y - 38 * s], fill=(240, 190, 60))
    d.rectangle([x - 18 * s, y + 38 * s, x + 18 * s, y + 46 * s], fill=(240, 190, 60))
    for k in (-1, 0, 1):
        d.line([(x + k * 8 * s, y + 46 * s), (x + k * 8 * s, y + 80 * s)], fill=(240, 190, 60), width=3)


# ---------------------------------------------------------------- scenes
def market():
    im = grad((255, 214, 150), (255, 240, 205), 0, HOR)
    glow(im, 780, 420, 380, (255, 244, 190), .8)
    clouds(im, 2, 250, 700, (255, 250, 235), 5, 70)
    ridge(im, 3, 1000, 130, (170, 190, 175), 420, .35, (255, 235, 200))
    ridge(im, 4, 1100, 90, (130, 165, 130), 300, .15, (255, 235, 200))
    d = ImageDraw.Draw(im)
    cols = [(210, 150, 110), (196, 120, 96), (225, 190, 130), (170, 130, 100)]
    x = -40
    r = _rng(8)
    while x < W:
        w = r.randint(190, 270)
        hgt = r.randint(260, 380)
        c = cols[r.randint(0, 4)]
        top = HOR - hgt
        rect(d, x, top, x + w, HOR + 10, c)
        poly(d, [(x - 14, top), (x + w / 2, top - 130), (x + w + 14, top)], (150, 70, 60))
        for wx in (x + 40, x + w - 90):
            rect(d, wx, top + 70, wx + 50, top + 140, (255, 224, 140), w=4)
        rect(d, x + w / 2 - 28, HOR - 110, x + w / 2 + 28, HOR + 10, (100, 62, 40), w=4)
        x += w + 8
    ground(im, HOR + 6, (186, 164, 130), (130, 112, 90), (90, 76, 60), 1)
    d = ImageDraw.Draw(im)
    # stalls
    for sx, c in ((130, (214, 70, 60)), (880, (60, 130, 190))):
        rect(d, sx - 110, 1360, sx + 110, 1400, (150, 100, 60))
        for k in range(6):
            poly(d, [(sx - 130 + k * 44, 1180), (sx - 130 + k * 44 + 44, 1180), (sx - 130 + k * 44 + 44, 1250), (sx - 130 + k * 44, 1250)], c if k % 2 == 0 else (250, 244, 230), w=3)
        rect(d, sx - 118, 1250, sx - 106, 1400, (110, 74, 44), w=3)
        rect(d, sx + 106, 1250, sx + 118, 1400, (110, 74, 44), w=3)
        for k in range(5):
            d.ellipse([sx - 90 + k * 40, 1330, sx - 54 + k * 40, 1362], fill=(200, 60, 50), outline=(30, 24, 22), width=3)
    im = blur_layer(im, 1.2)
    return shade(im, 90)


def mesopotamia():
    im = grad((255, 150, 90), (255, 225, 160), 0, HOR)
    glow(im, 540, 700, 330, (255, 235, 170), .95)
    d = ImageDraw.Draw(im)
    d.ellipse([440, 600, 640, 800], fill=(255, 245, 210))
    clouds(im, 12, 300, 600, (255, 190, 140), 4, 120)
    ridge(im, 13, 1180, 40, (205, 150, 110), 500, .2, (255, 220, 170))
    d = ImageDraw.Draw(im)
    # ziggurat
    cx = 540
    layers = [(420, 1140, 1010), (320, 1010, 890), (220, 890, 780), (130, 780, 700)]
    for hw, y0, y1 in layers:
        poly(d, [(cx - hw - 24, y1), (cx - hw, y0), (cx + hw, y0), (cx + hw + 24, y1)], (214, 165, 108), w=5)
        poly(d, [(cx + hw * .35, y1), (cx + hw * .35 + 10, y0), (cx + hw * .6, y0), (cx + hw * .6 + 14, y1)], (190, 140, 90), w=3)
    rect(d, cx - 36, 700, cx + 36, 770, (80, 120, 170), w=5)
    for k in range(10):   # stairs
        d.line([(cx - 60 + k * 2, 1140 - k * 44), (cx + 60 - k * 2, 1140 - k * 44)], fill=(120, 80, 50), width=5)
    for x in (80, 180, 860, 960):
        rect(d, x - 70, 1030, x + 70, 1150, (222, 172, 120)); rect(d, x - 20, 1080, x + 20, 1150, (110, 72, 44), w=3)
    # river
    rv = grad((250, 175, 110), (120, 150, 190), 1150, HOR + 40)
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rectangle([0, 1150, W, HOR + 40], fill=255)
    im.paste(rv, (0, 0), m)
    d = ImageDraw.Draw(im)
    for i in range(30):
        y = 1160 + i * 4
        d.line([(300 + (i * 37) % 200, y), (520 + (i * 53) % 200, y)], fill=(255, 235, 190, 120), width=3)
    ground(im, HOR + 40, (232, 196, 140), (190, 150, 100), (150, 112, 70), 2)
    d = ImageDraw.Draw(im)
    for x, hh in ((90, 520), (990, 600)):
        palm(im, x, HOR + 60, hh, .08 if x < 500 else -.08, col=(70, 130, 60))
    return shade(blur_layer(im, 1.0), 90)


def beach():
    im = grad((70, 170, 230), (190, 235, 250), 0, 960)
    glow(im, 820, 280, 300, (255, 255, 220), .8)
    clouds(im, 21, 200, 800, (255, 255, 255), 7, 190)
    sea = grad((40, 170, 200), (110, 215, 220), 960, 1230)
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rectangle([0, 960, W, 1240], fill=255)
    im.paste(sea, (0, 0), m)
    d = ImageDraw.Draw(im)
    r = _rng(22)
    for i in range(80):
        y = 970 + r.rand() ** 1.4 * 260
        x = r.randint(0, W)
        d.line([(x, y), (x + 40 + (y - 960) * .3, y)], fill=(255, 255, 255, 140), width=3)
    d.polygon([(0, 1190), (W, 1170), (W, 1250), (0, 1250)], fill=(255, 255, 255, 170))
    ground(im, 1220, (246, 224, 170), (214, 184, 130), (190, 160, 110), 3)
    d = ImageDraw.Draw(im)
    for i in range(26):  # beach shells
        x, y = r.randint(0, W), r.randint(1400, 1880)
        d.ellipse([x - 12, y - 8, x + 12, y + 8], fill=(255, 238, 222), outline=(120, 90, 70), width=2)
    palm(im, 90, 1420, 760, .22); palm(im, 990, 1450, 860, -.2, col=(50, 120, 66))
    palm(im, 960, 1360, 480, -.1)
    return shade(blur_layer(im, 1.0), 70)


def lydia():
    im = grad((70, 50, 110), (255, 150, 90), 0, HOR)
    glow(im, 540, 1000, 500, (255, 190, 110), .7)
    clouds(im, 31, 300, 800, (255, 170, 130), 5, 110)
    ridge(im, 32, 1090, 120, (96, 70, 100), 420, .1, (255, 150, 120))
    d = ImageDraw.Draw(im)
    # temple
    poly(d, [(110, 800), (540, 640), (970, 800)], (232, 214, 190), w=6)
    rect(d, 110, 800, 970, 850, (222, 202, 176), w=6)
    for k in range(6):
        x = 170 + k * 148
        rect(d, x - 34, 850, x + 34, 1250, (238, 222, 198), w=5)
        for j in range(4):
            d.line([(x - 14 + j * 9, 860), (x - 14 + j * 9, 1240)], fill=(200, 180, 155), width=3)
        rect(d, x - 44, 850, x + 44, 876, (225, 205, 180), w=5)
        rect(d, x - 44, 1230, x + 44, 1262, (225, 205, 180), w=5)
    rect(d, 110, 1262, 970, 1300, (210, 190, 165), w=6)
    ground(im, 1300, (150, 120, 105), (80, 60, 60), (60, 44, 44), 4)
    d = ImageDraw.Draw(im)
    for i in range(8):
        y = 1300 + (i ** 1.7) * 14
        d.line([(0, y), (W, y)], fill=(40, 30, 30, 120), width=3)
    # forge
    rect(d, 700, 1330, 1000, 1470, (90, 84, 90), w=6)
    glow(im, 850, 1370, 190, (255, 150, 40), .9)
    d = ImageDraw.Draw(im)
    poly(d, [(790, 1380), (850, 1290), (910, 1380)], (255, 140, 30), w=4)
    poly(d, [(820, 1380), (850, 1330), (880, 1380)], (255, 220, 90), w=3)
    rect(d, 90, 1420, 330, 1480, (70, 70, 78), w=6); rect(d, 160, 1480, 260, 1550, (60, 60, 66), w=6)
    return shade(blur_layer(im, 1.0), 100)


def china():
    im = grad((70, 40, 90), (250, 160, 110), 0, HOR)
    glow(im, 300, 880, 420, (255, 200, 130), .8)
    d = ImageDraw.Draw(im)
    d.ellipse([205, 200, 395, 390], fill=(255, 238, 200))
    clouds(im, 41, 450, 900, (255, 200, 170), 5, 110)
    ridge(im, 42, 1060, 200, (110, 90, 130), 360, .25, (250, 180, 140))
    ridge(im, 43, 1150, 100, (84, 76, 110), 280, .1, (250, 180, 140))
    d = ImageDraw.Draw(im)
    # shopfronts with curved roofs
    xs = [-20, 380, 770]
    for i, x in enumerate(xs):
        w = 330
        top = 900 + (i % 2) * 40
        rect(d, x, top, x + w, HOR + 6, (150, 52, 44))
        for k in range(3):
            rect(d, x + 28 + k * 98, top + 80, x + 98 + k * 98, top + 220, (240, 190, 100), w=4)
            for j in range(3):
                d.line([(x + 28 + k * 98, top + 80 + j * 46), (x + 98 + k * 98, top + 80 + j * 46)], fill=(120, 60, 40), width=3)
        for off, hgt, c in ((0, 70, (60, 70, 100)), (-30, 70, (64, 76, 110))):
            poly(d, [(x - 36, top + 4), (x + 30, top - 34), (x + w - 30, top - 34), (x + w + 36, top + 4), (x + w, top + 16), (x, top + 16)], c, w=5)
        rect(d, x + 20, top - 80 + 40, x + w - 20, top - 36 + 40, (70, 80, 112), w=4)
    ground(im, HOR + 6, (170, 130, 110), (110, 82, 72), (80, 56, 48), 5)
    d = ImageDraw.Draw(im)
    for k, x in enumerate((90, 330, 560, 800, 1010)):
        lantern(d, x, 420 + (k % 2) * 60 + 110, 1.4)
        glow(im, x, 530 + (k % 2) * 60, 90, (255, 150, 60), .5)
        d = ImageDraw.Draw(im)
    d.line([(0, 330), (W, 360)], fill=(30, 24, 22), width=5)
    return shade(blur_layer(im, 1.0), 100)


def yap():
    im = grad((90, 190, 240), (210, 240, 250), 0, 900)
    glow(im, 240, 300, 280, (255, 255, 225), .8)
    clouds(im, 51, 250, 750, (255, 255, 255), 6, 190)
    sea = grad((30, 150, 205), (90, 200, 225), 900, 1180)
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rectangle([0, 900, W, 1200], fill=255)
    im.paste(sea, (0, 0), m)
    d = ImageDraw.Draw(im)
    r = _rng(52)
    for i in range(60):
        y = 910 + r.rand() * 250; x = r.randint(0, W)
        d.line([(x, y), (x + 50, y)], fill=(255, 255, 255, 130), width=3)
    ground(im, 1180, (112, 180, 96), (66, 130, 66), (50, 100, 52), 6)
    d = ImageDraw.Draw(im)
    # huts
    for hx, hw in ((220, 300), (800, 260)):
        rect(d, hx - hw / 2 + 20, 1180, hx + hw / 2 - 20, 1330, (176, 130, 80))
        poly(d, [(hx - hw / 2 - 30, 1190), (hx, 1020), (hx + hw / 2 + 30, 1190)], (206, 168, 80))
        for k in range(8):
            d.line([(hx - hw / 2 - 20 + k * 36, 1195 - k * 6), (hx - hw / 2 + 20 + k * 30, 1180)], fill=(150, 110, 50), width=3)
        rect(d, hx - 30, 1240, hx + 30, 1330, (80, 54, 36), w=4)
    # stone discs (rai)
    for sx, sy, sr in ((480, 1420, 150), (780, 1470, 110), (140, 1530, 190)):
        d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(214, 208, 196), outline=(30, 24, 22), width=6)
        d.ellipse([sx - sr * .86, sy - sr * .86, sx + sr * .86, sy + sr * .86], outline=(190, 184, 172), width=4)
        d.ellipse([sx - sr * .18, sy - sr * .18, sx + sr * .18, sy + sr * .18], fill=(80, 150, 80), outline=(30, 24, 22), width=5)
    palm(im, 960, 1300, 780, -.2); palm(im, 70, 1250, 560, .18)
    return shade(blur_layer(im, 1.0), 70)


def city_night():
    im = grad((14, 18, 48), (70, 56, 110), 0, HOR)
    r = _rng(61)
    d = ImageDraw.Draw(im)
    for i in range(70):
        x, y = r.randint(0, W), r.randint(0, 800)
        d.ellipse([x, y, x + 3, y + 3], fill=(255, 255, 240, 200))
    d.ellipse([820, 180, 940, 300], fill=(250, 244, 220))
    x = -20
    while x < W:
        w = r.randint(110, 190); hh = r.randint(450, 900)
        c = (30 + r.randint(0, 20), 34 + r.randint(0, 20), 70 + r.randint(0, 30))
        rect(d, x, HOR - hh, x + w, HOR + 10, c, (14, 14, 30), 4)
        for wy in range(HOR - hh + 30, HOR - 30, 46):
            for wx in range(x + 16, x + w - 24, 34):
                if r.rand() < .55:
                    d.rectangle([wx, wy, wx + 16, wy + 24], fill=(255, 220, 130))
        x += w + 6
    # bank
    bx = 540
    poly(d, [(bx - 360, 1010), (bx, 880), (bx + 360, 1010)], (210, 205, 190), (20, 20, 30), 6)
    rect(d, bx - 360, 1010, bx + 360, 1050, (196, 190, 176), (20, 20, 30), 6)
    for k in range(7):
        xx = bx - 310 + k * 103
        rect(d, xx - 24, 1050, xx + 24, 1280, (224, 218, 204), (20, 20, 30), 5)
    rect(d, bx - 380, 1280, bx + 380, 1320, (180, 174, 160), (20, 20, 30), 6)
    rect(d, bx - 120, 940, bx + 120, 996, (30, 60, 40), (20, 20, 30), 4)
    ground(im, 1320, (50, 50, 70), (24, 24, 40), (70, 70, 110), 7)
    glow(im, 540, 1500, 380, (110, 150, 255), .25)
    d = ImageDraw.Draw(im)
    rect(d, 780, 1160, 930, 1340, (60, 70, 90), (14, 14, 30), 5)
    rect(d, 800, 1190, 910, 1270, (110, 230, 150), (14, 14, 30), 4)
    d.text((812, 1200), "ATM", fill=(10, 60, 30))
    for x in (120, 960):
        d.line([(x, 1340), (x, 900)], fill=(20, 20, 30), width=10)
        glow(im, x, 900, 140, (255, 210, 120), .8)
        d = ImageDraw.Draw(im)
    return shade(blur_layer(im, 1.0), 100)


ALL = dict(market=market, mesopotamia=mesopotamia, beach=beach, lydia=lydia, china=china, yap=yap, city_night=city_night)

if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n in (sys.argv[2:] or ALL):
        ALL[n]().save(os.path.join(out, n + ".png"))
        print(n)
