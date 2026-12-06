# -*- coding: utf-8 -*-
"""Visual FX + props library (all pure functions of t). Taken from projects/firecracker/scenes.py."""
import math
import numpy as np
from PIL import Image, ImageChops, ImageDraw
from cast import *

GY = 990
HC = 440
RED, GOLD = (214, 44, 36), (246, 196, 60)
# ================================================================ lighting (copied from projects/light)
def lighting(cv, amb, lights, tint=(.5, .58, 1.0)):
    """lights: [(x, y, r, k, (r,g,b))] world coords, colour 0..1. amb 1 = full daylight."""
    if amb >= .999 and not lights:
        return
    lw, lh = W // 4, H // 4
    yy, xx = np.mgrid[0:lh, 0:lw]
    L = np.zeros((lh, lw, 3), np.float32)
    for (x, y, r, k, col) in lights:
        if k <= 0:
            continue
        px, py = cv.P(x, y)
        cx, cy = px / SS / 4, py / SS / 4
        rr = max(2.0, r * cv.z / 4)
        f = np.clip(1 - np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / rr, 0, 1) ** 1.5 * k
        L += f[:, :, None] * np.array(col, np.float32)
    tv = np.array(tint, np.float32)
    base = amb * (tv * (1 - amb) + amb)
    m = np.clip(base + L, 0, 1)
    mi = Image.fromarray((m * 255).astype(np.uint8), "RGB").resize(cv.im.size, Image.BILINEAR)
    ga = Image.fromarray(np.clip(L * 34, 0, 255).astype(np.uint8), "RGB").resize(cv.im.size, Image.BILINEAR)
    cv.im = ImageChops.add(ImageChops.multiply(cv.im, mi), ga)
    cv.d = ImageDraw.Draw(cv.im)


def cam(cv, z, x=360, shake=0.0, gys=1000):
    """zoom keeping the ground line GY at screen y gys"""
    cv.cam(x, GY - (gys - 640) / z, z, shake=shake)


NIGHT = (.62, .66, 1.0)


# ================================================================ FX (pure functions of t)
def burst_k(t, t0, dur=.5):
    """light intensity of an explosion: instant peak, fast decay"""
    d = t - t0
    return 0.0 if d < 0 or d > dur else (1 - d / dur) ** 2


def sparks(cv, x, y, t, t0, n=40, speed=520, life=.9, cols=((255, 230, 120), (255, 160, 60), (255, 255, 230)), seed=0, g=700, w=4):
    d = t - t0
    if d < 0 or d > life * 1.3:
        return
    for i in range(n):
        a = hash01(i, seed) * math.tau
        sp = speed * (.35 + .65 * hash01(i, seed + 1))
        lf = life * (.5 + .5 * hash01(i, seed + 2))
        if d > lf:
            continue
        def P(dd):
            return x + math.cos(a) * sp * dd, y + math.sin(a) * sp * dd + g * dd * dd / 2
        k = 1 - d / lf
        cv.line([P(max(0, d - .045)), P(d)], w * (.4 + .6 * k), cols[i % len(cols)], smooth=False, wob=0)


def confetti(cv, x, y, t, t0, n=10, seed=0):
    """red paper bits from a popped cracker"""
    d = t - t0
    if d < 0 or d > 1.6:
        return
    for i in range(n):
        a = -math.pi / 2 + (hash01(i, seed) - .5) * 2.6
        sp = 160 + 240 * hash01(i, seed + 3)
        px = x + math.cos(a) * sp * d * .7 + math.sin(t * 7 + i) * 8
        py = y + math.sin(a) * sp * d + 260 * d * d
        s = 7 * (1 - d / 1.6) + 2
        ang = t * 9 + i
        pts = [(px + math.cos(ang + q) * s, py + math.sin(ang + q) * s * .5) for q in (0, 1.6, 3.14, 4.7)]
        cv.poly(pts, fill=(220, 40, 34) if i % 3 else (246, 196, 60), wob=0)


def smoke(cv, x, y, t, t0, R=120, n=9, dur=2.2, col=(176, 176, 182), seed=0, rise=90):
    d = t - t0
    if d < 0 or d > dur:
        return
    k = ease(min(1, d / .35))
    fade = clamp((dur - d) / (dur * .45))
    for i in range(n):
        a = hash01(i, seed) * math.tau
        rr = R * (.35 + .65 * hash01(i, seed + 1)) * k
        px, py = x + math.cos(a) * rr * 1.2, y + math.sin(a) * rr * .7 - rise * d
        pr = R * (.38 + .25 * hash01(i, seed + 2)) * (.5 + .5 * k) * fade
        if pr > 2:
            cv.ellipse(px, py, pr, pr * .9, fill=col, outline=INK, w=2.5, wob=0)
    for i in range(n):  # inner lighter puffs
        a = hash01(i, seed + 5) * math.tau
        rr = R * .4 * k
        pr = R * .3 * (.5 + .5 * k) * fade
        if pr > 2:
            cv.ellipse(x + math.cos(a) * rr, y + math.sin(a) * rr * .6 - rise * d, pr, pr * .9, fill=mix_col(col, (255, 255, 255), .3), wob=0)


def mix_col(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def boom(cv, x, y, t, t0, R=110, seed=0, smoke_col=(176, 176, 182)):
    """full explosion: flash star, sparks, smoke"""
    smoke(cv, x, y, t, t0 + .03, R, seed=seed, col=smoke_col)
    impact(cv, x, y, t, t0, R * 1.1, (255, 236, 140))
    sparks(cv, x, y, t, t0, 46, 620, .8, seed=seed)


def bang_text(cv, txt, x, y, t, t0, size=110, t1=None, rot_=-8, col=(255, 220, 70)):
    label(cv, txt, x, y, size, t, t0, rot_, col, t1)


def fuse_spark(cv, x, y, t, s=1.0):
    r = (10 + 5 * math.sin(t * 50) + 3 * math.sin(t * 77)) * s
    cv.glow(x, y, 34 * s, (255, 200, 90), .55)
    for k in range(6):
        a = k * math.pi / 3 + t * 13
        cv.line([(x, y), (x + math.cos(a) * r, y + math.sin(a) * r)], 2.5 * s, (255, 236, 150), smooth=False, wob=0)
    cv.dot(x, y, 4 * s, (255, 255, 230))


def tube(cv, x0, y0, x1, y1, w, col=(84, 150, 92), nodes=True, band=None, outline=INK):
    """bamboo / paper tube from (x0,y0) to (x1,y1)"""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    pts = [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]
    cv.poly(pts, fill=col, outline=outline, w=3, wob=0)
    hi = mix_col(col, (255, 255, 255), .3)
    cv.line([(x0 + nx * .45, y0 + ny * .45), (x1 + nx * .45, y1 + ny * .45)], w * .18, hi, smooth=False, wob=0)
    if nodes:
        for k in (.33, .66):
            cx, cy = x0 + dx * k, y0 + dy * k
            cv.line([(cx + nx * 1.1, cy + ny * 1.1), (cx - nx * 1.1, cy - ny * 1.1)], 3, mix_col(col, INK, .5), smooth=False, wob=0)
    if band:
        for k in (.15, .85):
            cx, cy = x0 + dx * k, y0 + dy * k
            cv.line([(cx + nx, cy + ny), (cx - nx, cy - ny)], w * .22, band, smooth=False, wob=0)
    cv.ellipse(x1, y1, w * .5, w * .2, fill=mix_col(col, INK, .3), outline=outline, w=2.5, rot_deg=math.degrees(math.atan2(dy, dx)) + 90, wob=0)


def ears(x, gy, h=HC):
    """hands-on-ears IK targets"""
    return {-1: (x - .11 * h, gy - .87 * h), 1: (x + .11 * h, gy - .87 * h)}


def jump(t, t0, dur=.45, hgt=60):
    d = (t - t0) / dur
    return -math.sin(math.pi * d) * hgt if 0 < d < 1 else 0.0


def screen_text(cv, s, wx, wy, size, col=(40, 30, 20), stroke=(255, 250, 235), sw=3):
    px, py = cv.P(wx, wy)
    cv.text(s, px / SS, py / SS, size * cv.z, fill=col, stroke=stroke, sw=sw)


# ================================================================ props
def monster_eyes(cv, t, t_in, t_flee, pairs):
    """glowing eyes in the dark; widen + flee at t_flee"""
    for i, (x, y, s) in enumerate(pairs):
        k = clamp((t - t_in - i * .25) / .3)
        if k <= 0:
            continue
        f = clamp((t - t_flee - i * .08) / .9)
        if f >= 1:
            continue
        sc = s * (1 - .75 * ease(f))
        ox = (x - 360) * .6 * ease(f) + math.sin(t * 40 + i) * 4 * (f > 0)
        oy = -40 * ease(f)
        blink = .12 if (t * .7 + i * .37) % 2.3 < .1 else 1.0
        wide = 1.5 if t >= t_flee else 1.0
        for sd in (-1, 1):
            ex, ey = x + ox + sd * 20 * sc, y + oy
            cv.glow(ex, ey, 26 * sc, (255, 220, 80), .5)
            cv.ellipse(ex, ey, 11 * sc * wide, 8 * sc * blink * k * wide, fill=(255, 226, 70), outline=INK, w=2, wob=0)
            if blink > .5:
                cv.ellipse(ex, ey, 2.5 * sc, 6 * sc * k, fill=INK, wob=0)


def cauldron(cv, x, y, t, liquid=(110, 200, 90), bubble=1.0, s=1.0, glow_k=.0):
    w, h = 120 * s, 95 * s
    for sd in (-1, 1):
        cv.line([(x + sd * w * .6, y + h * .2), (x + sd * w * .75, y + h * .55)], 8 * s, (40, 40, 44), smooth=False, wob=0)
    cv.ellipse(x, y, w, h * .9, fill=(52, 52, 60), outline=INK, w=4, wob=0)
    cv.ellipse(x - w * .35, y - h * .1, w * .18, h * .35, fill=(80, 80, 92), wob=0)
    cv.ellipse(x, y - h * .62, w * .92, h * .24, fill=(36, 36, 42), outline=INK, w=4, wob=0)
    cv.ellipse(x, y - h * .6, w * .8, h * .17, fill=liquid, wob=0)
    for i in range(int(6 * bubble) + 1):
        ph = (t * (1.2 + bubble) + hash01(i, 4)) % 1
        bx = x + (hash01(i, 5) - .5) * w * 1.3
        r = (4 + 9 * ph) * s * (.6 + .6 * bubble)
        cv.ellipse(bx, y - h * .62 - ph * 18 * bubble, r, r, fill=mix_col(liquid, (255, 255, 255), .35), outline=INK, w=2, wob=0)
    for i in range(3):        # steam
        ph = (t * .5 + i * .33) % 1
        pr = (14 + 26 * ph) * s * (1 - ph * .6)
        cv.ellipse(x + (i - 1) * 30 * s + math.sin(t * 2 + i) * 10, y - h * .8 - ph * 170 * s, pr, pr * .8,
                   fill=(236, 238, 240), wob=0)


def jar(cv, x, y, name, col, t, tilt=0.0, s=1.0):
    """ingredient jar with label (label text in screen space)"""
    def R(dx, dy):
        q = rot((dx, dy), tilt)
        return x + q[0] * s, y + q[1] * s
    body = [R(-34, -40), R(34, -40), R(40, 30), R(-40, 30)]
    cv.poly(body, fill=col, outline=INK, w=3.5, wob=0)
    cv.poly([R(-20, -56), R(20, -56), R(20, -40), R(-20, -40)], fill=(150, 110, 70), outline=INK, w=3, wob=0)
    cv.poly([R(-30, -18), R(30, -18), R(30, 12), R(-30, 12)], fill=(246, 236, 210), outline=INK, w=2.5, wob=0)
    lx, ly = R(0, -3)
    px, py = cv.P(lx, ly)
    cv.text(name, px / SS, py / SS, 11 * s * cv.z, fill=(40, 30, 24), stroke=(246, 236, 210), sw=0)


def cracker_string(cv, x, ytop, ybot, t, t_start, rate=.16, n=16, seed=0):
    """hanging string of firecrackers; pops from the bottom up starting t_start. returns light level"""
    cv.line([(x, ytop - 40), (x, ybot)], 3, (90, 60, 40), smooth=False, wob=0)
    light = 0.0
    for i in range(n):              # i=0 bottom
        yy = ybot - i * (ybot - ytop) / (n - 1)
        tp = t_start + i * rate + .04 * math.sin(i * 7.3)
        sd = 1 if i % 2 else -1
        if t < tp:
            sway = math.sin(t * 3 + i * .5) * 2
            tube(cv, x + sway, yy, x + sd * 34 + sway, yy - 12, 15, RED, nodes=False, band=GOLD)
        else:
            d = t - tp
            if d < .12:
                impact(cv, x + sd * 22, yy, t, tp, 46, (255, 240, 160))
            sparks(cv, x + sd * 22, yy, t, tp, 10, 300, .35, seed=seed + i, w=3)
            confetti(cv, x + sd * 22, yy, t, tp, 7, seed=seed + i * 3)
            light = max(light, burst_k(t, tp, .25))
    if t_start <= t < t_start + n * rate + .1:          # burning fuse point climbing
        i = int((t - t_start) / rate)
        yy = ybot - min(n - 1, i + .6) * (ybot - ytop) / (n - 1)
        fuse_spark(cv, x, yy, t, .8)
    return light


def firework(cv, x, y, t, t0, col, n=34, R=170, seed=0, x0=None):
    """rocket rises for .7 s then bursts at (x,y) at t0. returns light (0..1)"""
    x0 = x if x0 is None else x0
    up = t - (t0 - .7)
    if 0 <= up < .7:
        k = up / .7
        px, py = lerp(x0, x, k), lerp(GY - 40, y, 1 - (1 - k) ** 2)
        cv.line([(px, py), (px, py + 50)], 3, (255, 220, 160), smooth=False, wob=0)
        cv.dot(px, py, 4, (255, 255, 220))
    d = t - t0
    if d < 0 or d > 2.0:
        return 0.0
    k = 1 - math.exp(-4.2 * d)
    fade = clamp(1 - d / 2.0)
    for i in range(n):
        a = i / n * math.tau + hash01(i, seed) * .15
        rr = R * (.85 + .15 * hash01(i, seed + 1))
        def P(kk, dd):
            return x + math.cos(a) * rr * kk, y + math.sin(a) * rr * kk + 60 * dd * dd
        k2 = 1 - math.exp(-4.2 * max(0, d - .1))
        c = mix_col(col, (255, 255, 255), .45 * (1 - fade)) if fade > .25 else mix_col(col, (40, 40, 60), .5)
        if fade > .05:
            cv.line([P(k2, max(0, d - .1)), P(k, d)], 4.5 * fade + 1, c, smooth=False, wob=0)
            cv.dot(*P(k, d), 3.5 * fade + 1, mix_col(col, (255, 255, 255), .5))
    if d < .25:
        cv.glow(x, y, R * .9, col, .7 * (1 - d / .25))
    return fade ** 2

