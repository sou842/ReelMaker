# -*- coding: utf-8 -*-
"""Painted finish for code-made backgrounds: blotchy paint texture, hand-drawn line wobble, soft shadows under objects,
muted colour grade. Only numpy + Pillow. Used by paint.py (look="painted", the default)."""
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance, ImageChops


def vnoise(w, h, cell, seed):
    """smooth value noise 0..1, features about `cell` px big"""
    r = np.random.RandomState(seed)
    small = (r.rand(h // cell + 3, w // cell + 3) * 255).astype(np.uint8)
    im = Image.fromarray(small, "L").resize(((w // cell + 3) * cell, (h // cell + 3) * cell), Image.BICUBIC)
    return np.asarray(im.crop((0, 0, w, h)), np.float32) / 255.0


def fbm(w, h, seed, cells=(240, 90, 30), gains=(1.0, .5, .25)):
    tot = sum(gains)
    return sum(g * vnoise(w, h, c, seed + 17 * i) for i, (c, g) in enumerate(zip(cells, gains))) / tot


def texturize(im, amt=.07, grain=3.0, seed=11):
    """uneven paint: large soft blotches (+-amt brightness), plus fine grain"""
    w, h = im.size
    a = np.asarray(im.convert("RGB"), np.float32)
    n = (fbm(w, h, seed) - .5) * 2 * amt
    a = a * (1 + n)[:, :, None]
    a += np.random.RandomState(seed + 3).randn(h, w, 1).astype(np.float32) * grain
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def wobble(im, amp=2.2, seed=5):
    """tiny smooth warp of the whole picture: straight edges become slightly hand-drawn"""
    w, h = im.size
    dx = (fbm(w, h, seed, (160, 60), (1, .6)) - .5) * 2 * amp
    dy = (fbm(w, h, seed + 99, (160, 60), (1, .6)) - .5) * 2 * amp
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx, sy = np.clip(xx + dx, 0, w - 1.001), np.clip(yy + dy, 0, h - 1.001)
    x0, y0 = sx.astype(np.int32), sy.astype(np.int32)
    fx, fy = (sx - x0)[:, :, None], (sy - y0)[:, :, None]
    a = np.asarray(im.convert("RGBA"), np.float32)
    top = a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx
    bot = a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx
    return Image.fromarray((top * (1 - fy) + bot * fy).astype(np.uint8), "RGBA")


def _shadow_layer(mask, off, blur, op, col):
    m = ImageChops.offset(mask, int(off[0]), int(off[1])).filter(ImageFilter.GaussianBlur(blur))
    m = m.point(lambda v: int(v * op))
    lay = Image.new("RGBA", mask.size, tuple(col) + (0,))
    lay.putalpha(m)
    return lay


def drop_shadow(base, mask, off=(20, 14), blur=14, op=.28, col=(40, 30, 34)):
    """darken `base` (RGBA) where `mask` (L, 255 = object) would throw a soft shadow"""
    base.alpha_composite(_shadow_layer(mask, off, blur, op, col))


def contact_shadow(base, box, op=.4, blur=12):
    """soft dark ellipse where something stands on the floor; box = (x0, x1, y_floor)"""
    from PIL import ImageDraw
    x0, x1, y = box
    m = Image.new("L", base.size, 0)
    ImageDraw.Draw(m).ellipse([x0 - 10, y - 16, x1 + 10, y + 26], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * op))
    lay = Image.new("RGBA", base.size, (30, 22, 24, 0))
    lay.putalpha(m)
    base.alpha_composite(lay)


def grade(im, sat=.9, warm=.04, contrast=1.02):
    im = ImageEnhance.Color(im.convert("RGB")).enhance(sat)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    a = np.asarray(im, np.float32)
    a[:, :, 0] *= 1 + warm
    a[:, :, 2] *= 1 - warm
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def stains(im, seed, region, n=7, col=(120, 100, 80), op=.10):
    """soft uneven marks on a wall (water stains, scuffs). region = (x0, y0, x1, y1)"""
    from PIL import ImageDraw
    r = np.random.RandomState(seed)
    x0, y0, x1, y1 = region
    lay = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(lay)
    for _ in range(n):
        cx, cy = r.uniform(x0, x1), r.uniform(y0, y1)
        rx, ry = r.uniform(40, 170), r.uniform(30, 120)
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=int(255 * r.uniform(.4, 1)))
    lay = lay.filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * op))
    c = Image.new("RGBA", im.size, tuple(col) + (0,))
    c.putalpha(lay)
    im.alpha_composite(c)
