# -*- coding: utf-8 -*-
"""Tiny 2D cartoon animation toolkit (Pillow + numpy). Everything is drawn per frame from time t."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, SS = 720, 1280, 2
INK = (26, 22, 20)
SKIN = (250, 246, 232)
import os as _os
_FD = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "studio", "fonts")
# bundled free (OFL) fonts; old Windows fonts kept as fallback
FONT_B = _os.path.join(_FD, "ComicNeue-Bold.ttf")
FONT_I = _os.path.join(_FD, "Anton-Regular.ttf")
if not _os.path.exists(FONT_B):
    FONT_B, FONT_I = "C:/Windows/Fonts/comicbd.ttf", "C:/Windows/Fonts/impact.ttf"
_fonts = {}
STYLE = {"clean": False}


def set_style(name):
    """"classic" = thick boiling ink (old videos); "clean" = thin steady tapered lines (hybrid videos)"""
    STYLE["clean"] = (name == "clean")


def font(path, size):
    k = (path, int(size))
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, int(size))
    return _fonts[k]


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return a + (b - a) * k


def key(keys, t):
    """keys = [(t, value)...] ascending; eased interpolation, clamped at the ends."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            return lerp(v0, v1, ease((t - t0) / (t1 - t0 or 1)))
    return keys[-1][1]


def pop(t, t0, dur=0.35):
    """0 before t0, overshoots to ~1.15 then settles at 1."""
    x = (t - t0) / dur
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    c1 = 1.70158
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def rot(v, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c)


def chaikin(pts, n=2):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out.append((a[0] * .75 + b[0] * .25, a[1] * .75 + b[1] * .25))
            out.append((a[0] * .25 + b[0] * .75, a[1] * .25 + b[1] * .75))
        out.append(pts[-1])
        pts = out
    return pts


def hash01(*a):
    h = 0
    for v in a:
        h = (h * 1000003 + int(v * 1000)) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 0x5bd1e995 & 0xFFFFFFFF
    return ((h ^ (h >> 15)) & 0xFFFF) / 65535.0


# ------------------------------------------------------------------ canvas
class Cv:
    def __init__(self, t=0.0):
        self.im = Image.new("RGB", (W * SS, H * SS), (200, 200, 200))
        self.d = ImageDraw.Draw(self.im)
        self.cx, self.cy, self.z = W / 2, H / 2, 1.0
        self.shk = (0.0, 0.0)
        self.boil = int(t * 8)
        self.t = t
        self.loc = None
        self.rotl = None

    def cam(self, cx=W / 2, cy=H / 2, z=1.0, shake=0.0):
        self.cx, self.cy, self.z = cx, cy, z
        if shake:
            self.shk = (shake * math.sin(self.t * 71.0), shake * math.cos(self.t * 57.0))
        else:
            self.shk = (0.0, 0.0)

    def squash(self, ax, ay, sx=1.0, sy=1.0):
        """scale everything drawn next about world point (ax,ay); call unsquash() to end"""
        self.loc = (ax, ay, sx, sy)

    def unsquash(self):
        self.loc = None

    def spin(self, ax, ay, deg):
        """rotate everything drawn next about world point (ax,ay), clockwise on screen; call unspin() to end"""
        self.rotl = (ax, ay, math.cos(math.radians(deg)), math.sin(math.radians(deg)))

    def unspin(self):
        self.rotl = None

    def P(self, x, y):
        if self.loc:
            ax, ay, sx, sy = self.loc
            x, y = ax + (x - ax) * sx, ay + (y - ay) * sy
        if self.rotl:
            ax, ay, c, s = self.rotl
            dx, dy = x - ax, y - ay
            x, y = ax + dx * c - dy * s, ay + dx * s + dy * c
        return ((x - self.cx) * self.z + W / 2 + self.shk[0]) * SS, ((y - self.cy) * self.z + H / 2 + self.shk[1]) * SS

    def wob(self, x, y, a=1.3):
        if STYLE["clean"]:
            return x, y
        return x + a * math.sin(y * .05 + self.boil * 1.9), y + a * math.cos(x * .05 + self.boil * 1.3)

    def sc(self, v):
        return v * self.z * SS

    def fill_bg(self, col):
        self.d.rectangle([0, 0, W * SS, H * SS], fill=col)

    def poly(self, pts, fill=None, outline=None, w=4, wob=1.2, closed=True):
        q = [self.P(*self.wob(x, y, wob)) for x, y in pts]
        if fill is not None and len(q) > 2:
            self.d.polygon(q, fill=fill)
        if outline is not None:
            self._stroke(q + ([q[0]] if closed else []), self.sc(w), outline)

    def _stroke(self, q, wpx, col):
        wpx = max(2, wpx)
        self.d.line(q, fill=col, width=int(wpx), joint="curve")
        r = wpx / 2.0
        for p in (q[0], q[-1]):
            self.d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=col)

    def line(self, pts, w=6, col=INK, smooth=True, wob=1.0):
        if smooth and len(pts) > 2:
            pts = chaikin(pts, 2)
        q = [self.P(*self.wob(x, y, wob)) for x, y in pts]
        self._stroke(q, self.sc(w), col)

    def taper(self, pts, w0, w1, col=INK):
        """stroke whose width goes from w0 to w1 along pts (world units)"""
        pts = chaikin(pts, 2) if len(pts) > 2 else pts
        n = len(pts) - 1
        for i in range(n):
            w = w0 + (w1 - w0) * (i + .5) / max(1, n)
            self._stroke([self.P(*pts[i]), self.P(*pts[i + 1])], self.sc(w), col)

    def ellipse(self, x, y, rx, ry, fill=None, outline=None, w=4, rot_deg=0, wob=1.0, n=30):
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            px, py = rx * math.cos(a), ry * math.sin(a)
            if rot_deg:
                px, py = rot((px, py), rot_deg)
            pts.append((x + px, y + py))
        self.poly(pts, fill, outline, w, wob)

    def dot(self, x, y, r, col=INK):
        p = self.P(x, y)
        rr = self.sc(r)
        self.d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=col)

    def rect_screen(self, x0, y0, x1, y1, col):
        self.d.rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], fill=col)

    def text(self, s, x, y, size, fill=(255, 255, 255), stroke=INK, sw=6, anchor="mm", fnt=FONT_B, screen=True, rotate=0):
        if size < 2:
            return
        f = font(fnt, size * SS)
        if rotate:
            tmp = Image.new("RGBA", (int(len(s) * size * SS * 0.9 + 80), int(size * SS * 2)), (0, 0, 0, 0))
            td = ImageDraw.Draw(tmp)
            td.text((tmp.width / 2, tmp.height / 2), s, font=f, fill=fill, stroke_width=int(sw * SS), stroke_fill=stroke, anchor="mm")
            tmp = tmp.rotate(rotate, resample=Image.BICUBIC, expand=True)
            self.im.paste(tmp, (int(x * SS - tmp.width / 2), int(y * SS - tmp.height / 2)), tmp)
        else:
            self.d.text((x * SS, y * SS), s, font=f, fill=fill, stroke_width=int(sw * SS), stroke_fill=stroke, anchor=anchor)

    def glow(self, x, y, r, col, a):
        """warm radial light at world (x,y)"""
        px, py = self.P(x, y)
        rr = int(self.sc(r))
        if rr < 4 or a <= 0:
            return
        spr = _glow_sprite(rr)
        layer = Image.new("RGB", spr.size, col)
        mask = spr.point(lambda v: int(v * a))
        self.im.paste(layer, (int(px - rr), int(py - rr)), mask)

    def shadow(self, x, y, rx, ry, a=.35):
        px, py = self.P(x, y)
        w, h = int(self.sc(rx) * 2), int(self.sc(ry) * 2)
        if w < 8 or h < 4:
            return
        spr = _glow_sprite(max(w, h) // 2).resize((w, h))
        self.im.paste((0, 0, 0), (int(px - w / 2), int(py - h / 2)), spr.point(lambda v: int(min(255, v * 2.2 * a))))

    def tint(self, col, a):
        if a > 0:
            self.im = Image.blend(self.im, Image.new("RGB", self.im.size, col), clamp(a))
            self.d = ImageDraw.Draw(self.im)

    def vignette(self, a=0.5):
        spr = _vignette(a)
        self.im.paste((0, 0, 0), (0, 0), spr)

    def out(self):
        im = self.im.resize((W, H), Image.LANCZOS)
        g = _grain(self.boil % 3)
        arr = np.asarray(im, dtype=np.int16) + g
        return np.clip(arr, 0, 255).astype(np.uint8).tobytes()


_gs = {}


def _glow_sprite(rr):
    rr = max(4, (rr // 8) * 8)
    if rr not in _gs:
        y, x = np.mgrid[-rr:rr, -rr:rr]
        d = np.sqrt(x * x + y * y) / rr
        a = np.clip(1 - d, 0, 1) ** 2 * 255
        _gs[rr] = Image.fromarray(a.astype(np.uint8), "L")
    return _gs[rr]


_vg = {}


def _vignette(a):
    k = round(a, 1)
    if k not in _vg:
        y, x = np.mgrid[0:H * SS // 4, 0:W * SS // 4]
        nx, ny = (x / (W * SS / 4) - .5) * 2, (y / (H * SS / 4) - .5) * 2
        d = np.clip((np.sqrt(nx * nx * .8 + ny * ny * .6) - .45), 0, 1)
        im = Image.fromarray((np.clip(d * 1.4, 0, 1) * 255 * k).astype(np.uint8), "L")
        _vg[k] = im.resize((W * SS, H * SS), Image.BILINEAR)
    return _vg[k]


_gr = {}


def _grain(i):
    if i not in _gr:
        rs = np.random.RandomState(100 + i)
        _gr[i] = (rs.randn(H, W, 1) * 3.5).astype(np.int16)
    return _gr[i]


# ------------------------------------------------------------------ effects
def flame_shape(x, y, size, t, k, sway=1.0):
    """teardrop flame tongue polygon, base centre (x,y), flickering"""
    h = size * (0.8 + 0.22 * math.sin(t * 9.0 + k * 2.1) + 0.1 * math.sin(t * 17 + k))
    bw = size * 0.34
    pts_l, pts_r = [], []
    for i in range(0, 11):
        u = i / 10.0
        wdt = bw * math.sin(math.pi * (u ** 0.65)) * (1 - u) ** 0.35
        c = sway * size * 0.12 * (u ** 2) * math.sin(t * 7.0 + k * 1.7)
        pts_l.append((x + c - wdt, y - h * u))
        pts_r.append((x + c + wdt, y - h * u))
    return pts_l + pts_r[::-1]


def fire(cv, x, y, size, t, eyes=0.0, logs=True):
    if logs:
        for sd in (-1, 1):
            cv.line([(x - sd * size * .55, y + size * .12), (x + sd * size * .55, y - size * .02)], size * .12, (96, 64, 40), smooth=False)
            cv.line([(x - sd * size * .55, y + size * .12), (x + sd * size * .55, y - size * .02)], size * .12, (96, 64, 40), smooth=False)
        cv.line([(x - size * .6, y + size * .1), (x + size * .6, y + size * .1)], size * .1, (80, 52, 34), smooth=False)
    cols = [((226, 88, 34), 1.0, 0), ((248, 156, 44), .74, 1), ((255, 226, 120), .46, 2)]
    for (c, f, j) in cols:
        for k, (dx, sc) in enumerate(((-0.28, .78), (0.0, 1.0), (0.3, .7))):
            pts = flame_shape(x + dx * size * f, y + size * .06 * (1 - f) * 0, size * f * sc, t, k + j * .7)
            cv.poly(pts, fill=c, outline=INK if j == 0 else None, w=max(3, size * .035), wob=0.8)
    if eyes > 0:
        e = size * .12
        for sd in (-1, 1):
            cv.ellipse(x + sd * size * .17, y - size * .46, e, e * eyes, fill=(255, 255, 255), outline=INK, w=3)
            cv.dot(x + sd * size * .15, y - size * .46, e * .45)
        cv.line([(x - size * .14, y - size * .3), (x + size * .14, y - size * .3)], max(3, size * .03))
    for i in range(7):  # embers
        ph = (t * .9 + i * .37 + hash01(i, 3)) % 1.0
        ex = x + size * (0.5 * (hash01(i, 1) - .5)) + math.sin(t * 3 + i) * size * .1
        ey = y - size * (0.5 + 1.1 * ph)
        cv.dot(ex, ey, max(1.5, size * .022) * (1 - ph), (255, 190, 80))


def lightning(cv, x0, y0, x1, y1, seed=0, w=14):
    pts = [(x0, y0)]
    n = 8
    for i in range(1, n):
        u = i / n
        pts.append((lerp(x0, x1, u) + (hash01(seed, i) - .5) * 120 * (1 - u * .5), lerp(y0, y1, u)))
    pts.append((x1, y1))
    cv.line(pts, w * 1.7, (255, 250, 200), smooth=False, wob=0)
    cv.line(pts, w * .8, (255, 255, 255), smooth=False, wob=0)


def sweat(cv, x, y, t, s=1.0, k=0):
    ph = (t * 1.4 + hash01(k, 2)) % 1.0
    yy = y + ph * 60 * s
    a = [(x, yy - 18 * s), (x + 9 * s, yy), (x, yy + 10 * s), (x - 9 * s, yy)]
    cv.poly(a, fill=(170, 220, 255), outline=INK, w=3 * s, wob=0)


def star_burst(cv, x, y, r, col=(255, 230, 90), t=0):
    pts = []
    for i in range(16):
        a = math.pi * 2 * i / 16 + 0.1
        rr = r if i % 2 == 0 else r * .5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    cv.poly(pts, fill=col, outline=INK, w=5, wob=0.5)


# ------------------------------------------------------------------ the character
def default_pose():
    return dict(bob=0.0, lean=0.0, tilt=0.0, eye=1.0, lookx=0.0, looky=0.0, pupil=1.0, brow_l=(0.0, 0.0), brow_r=(0.0, 0.0),
                mouth="smile", mopen=0.5, armL=(8, 10), armR=(8, 10), legL=(6, 0), legR=(6, 0), sit=False,
                prop=None, prop_ang=0.0, shake=0.0, blink=True, big_eyes=1.0, tear=0.0)


def pose(**kw):
    p = default_pose()
    p.update(kw)
    return p


def mix_pose(a, b, k):
    out = {}
    for n, v in a.items():
        w = b[n]
        if isinstance(v, tuple):
            out[n] = tuple(lerp(x, y, k) for x, y in zip(v, w))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[n] = lerp(v, w, k)
        else:
            out[n] = w if k > .5 else v
    return out


def figure(cv, x, gy, s, P, t, hair=False, beard=False, seed=0, fill=SKIN, flip=1, name=None, side=False, cap=None, goggles=False):
    """x centre, gy ground y (world), s height in world px, flip=-1 mirrors horizontally."""
    s = s * 1.18
    clean = STYLE["clean"]
    lw = max(2.2, 0.0125 * s) if clean else max(3.0, 0.022 * s)
    hr = 0.19 * s
    leg = 0.36 * s
    sitdrop = 0.0
    if P["sit"]:
        sitdrop = 0.26 * s
    sh_x, sh_y = P["shake"] * math.sin(t * 60 + seed), P["shake"] * math.cos(t * 47 + seed)
    hipx = x + sh_x
    hipy = gy - leg * math.cos(math.radians(min(P["legL"][0], P["legR"][0]))) + P["bob"] + sh_y + sitdrop
    fx = lambda dx: dx * flip

    def tx(local, ang=0.0):  # local (dx,dy) relative to hip -> world
        r = rot(local, ang)
        return (hipx + fx(r[0]), hipy + r[1])

    lean = P["lean"] * flip
    lift = clamp(-P["bob"] / (0.25 * s), 0, 1)
    if not P.get('noshadow'):
        cv.shadow(hipx, gy + 6, 0.2 * s * (1 - .3 * lift), 0.03 * s * (1 - .3 * lift), .5 * (1 - .4 * lift))
    # legs
    legpts = {}
    for sd, key_ in ((-1, "legL"), (1, "legR")):
        a1, a2 = P[key_]
        m_ = 1 if side else sd
        hp = (0.0 if side else 0.035 * s * sd, 0.0)
        th = (hp[0] + math.sin(math.radians(a1)) * m_ * 0.18 * s, math.cos(math.radians(a1)) * 0.18 * s)
        a3 = a1 + a2
        sn = (th[0] + math.sin(math.radians(a3)) * m_ * 0.18 * s, th[1] + math.cos(math.radians(a3)) * 0.18 * s)
        legpts[sd] = (hp, th, sn)
        if clean:
            cv.taper([tx(hp), tx(th), tx(sn)], lw * 1.25, lw * .85)
        else:
            cv.line([tx(hp), tx(th), tx(sn)], lw, INK)
        sx = 0.07 * s * sd
        if P.get('noshoe') == sd:
            fp = tx((sn[0], sn[1]))
            cv.ellipse(fp[0] + (1 if side else sd) * flip * 0.03 * s, fp[1] - 0.004 * s, 0.05 * s, 0.022 * s, fill=fill, outline=INK, w=lw * .7, wob=.3)
        else:
            shoe(cv, tx((sn[0], sn[1])), (1 if side else sd) * flip, s, lw)
    if clean and not side:
        cv.line([tx(legpts[-1][0]), tx(legpts[1][0])], lw * 1.15, INK, smooth=False)
    # torso
    neck = (0.0, -0.30 * s)
    if clean:
        cv.taper([tx((0, 0)), tx(neck, lean)], lw * 1.3, lw * 1.1)
    else:
        cv.line([tx((0, 0)), tx(neck, lean)], lw, INK)
    # arms
    shoulder = (0.0, -0.265 * s)
    hands = {}
    for sd, key_ in ((-1, "armL"), (1, "armR")):
        a1, a2 = P[key_]
        sp = rot(shoulder, lean)
        m_ = 1 if side else sd
        up = (sp[0] + math.sin(math.radians(a1)) * m_ * 0.2 * s, sp[1] + math.cos(math.radians(a1)) * 0.2 * s)
        a3 = a1 + a2
        hd = (up[0] + math.sin(math.radians(a3)) * m_ * 0.19 * s, up[1] + math.cos(math.radians(a3)) * 0.19 * s)
        if clean:
            cv.taper([tx(sp), tx(up), tx(hd)], lw * 1.2, lw * .8)
        else:
            cv.line([tx(sp), tx(up), tx(hd)], lw, INK)
        p_e, p_s = tx(hd), tx(up)
        dl = math.hypot(p_e[0] - p_s[0], p_e[1] - p_s[1]) or 1.0
        hands[sd] = (p_e, ((p_e[0] - p_s[0]) / dl, (p_e[1] - p_s[1]) / dl))
    # head
    hc_local = rot((0, -0.30 * s - hr * 0.95), lean + P["tilt"] * flip)
    hc = tx((0, 0))
    hc = (hipx + fx(hc_local[0]) + (0 if True else 0), hipy + hc_local[1])
    hc = (hc[0], hc[1])
    ang = lean + P["tilt"]
    HP = lambda dx, dy: (hc[0] + fx(rot((dx, dy), ang)[0]), hc[1] + rot((dx, dy), ang)[1])
    cv.ellipse(hc[0], hc[1], hr * 0.98, hr * 1.04, fill=fill, outline=INK, w=lw * 1.1, rot_deg=ang * flip, wob=1.1)
    if clean:
        sh = [HP(hr * .98 * math.cos(math.radians(a_)), hr * 1.04 * math.sin(math.radians(a_))) for a_ in range(-35, 125, 10)]
        sh2 = [HP(hr * .80 * math.cos(math.radians(a_)), hr * .86 * math.sin(math.radians(a_)) ) for a_ in range(125, -36, -10)]
        cv.poly(sh + sh2, fill=tuple(int(c * .90) for c in fill), wob=0)
        cv.ellipse(hc[0], hc[1], hr * 0.98, hr * 1.04, outline=INK, w=lw * 1.0, rot_deg=ang * flip, wob=0)
    if beard:
        bp = [HP(-hr * .86, hr * .2), HP(-hr * .7, hr * .85), HP(0, hr * 1.55), HP(hr * .7, hr * .85), HP(hr * .86, hr * .2),
              HP(hr * .4, hr * .55), HP(0, hr * .5), HP(-hr * .4, hr * .55)]
        cv.poly(bp, fill=(236, 236, 232), outline=INK, w=lw * .8, wob=.8)
    if hair:
        for i, (dx, lean_) in enumerate(((-.38, -.2), (0.0, .02), (.38, .22))):
            jig = math.sin(t * 6 + i + seed) * .05
            a = HP(dx * hr, -hr * .98)
            b = HP((dx + lean_ + jig) * hr * 1.0, -hr * 1.42)
            c = HP((dx + lean_ * 1.4 + jig) * hr * 1.2, -hr * 1.38)
            cv.line([a, b, c] if abs(lean_) > .1 else [a, b], lw * .85, INK, smooth=True)
    if cap is not None:
        dome = [HP(hr * math.cos(math.radians(a_)) * 1.03, -hr * .12 + hr * math.sin(math.radians(a_)) * 1.0) for a_ in range(180, 361, 15)]
        cv.poly(dome, fill=cap, outline=INK, w=lw, wob=.6)
        if side:
            brim = [HP(hr * .3, -hr * .56), HP(hr * 1.45, -hr * .46), HP(hr * 1.42, -hr * .32), HP(hr * .3, -hr * .38)]
            cv.poly(brim, fill=tuple(int(c * .8) for c in cap), outline=INK, w=lw * .8, wob=.4)
        else:
            cv.ellipse(*HP(0, -hr * .5), hr * .95, hr * .16, fill=tuple(int(c * .8) for c in cap), outline=INK, w=lw * .8, rot_deg=ang * flip, wob=.4)
    if side:
        _HP0 = HP
        HP = lambda dx, dy: _HP0(dx * .8 + .3 * hr, dy)
    # eyes
    eo = P["eye"]
    if P["blink"] and eo > .5:
        bt = (t + hash01(seed, 7) * 3.1) % 3.3
        if bt < 0.14:
            eo = 0.06
    be = P["big_eyes"]
    if P["mouth"] in ("smile", "grin"):
        for sd in (-1, 1):
            cx_, cy_ = HP(sd * hr * .68, hr * .3)
            cv.ellipse(cx_, cy_, hr * .16, hr * .09, fill=(246, 188, 174), wob=.3)
    if P["mouth"] != "scream":
        cv.line([HP(-hr * .06, hr * .2), HP(hr * .0, hr * .3), HP(hr * .09, hr * .25)], lw * .6, INK)
    for sd in (-1, 1):
        ex, ey = HP(sd * hr * .42, -hr * .06)
        rx = hr * .3 * be
        if eo < .12:
            cv.line([HP(sd * hr * .42 - rx, -hr * .06), HP(sd * hr * .42, -hr * .0), HP(sd * hr * .42 + rx, -hr * .06)], lw * .8, INK)
            continue
        cv.ellipse(ex, ey, rx, rx * eo * 1.08, fill=(255, 255, 255), outline=INK, w=lw * .8, wob=.6)
        pr = hr * .125 * P["pupil"] * be
        ox = clamp(P["lookx"], -1, 1) * (rx - pr) * .85
        oy = clamp(P["looky"], -1, 1) * (rx * eo - pr) * .85
        cv.dot(ex + ox * flip, ey + oy, pr, INK)
        cv.dot(ex + ox * flip + pr * .38, ey + oy - pr * .38, max(1.5, pr * .3), (255, 255, 255))
        lid = [(ex + rx * math.cos(math.radians(a_)), ey + rx * eo * 1.08 * math.sin(math.radians(a_))) for a_ in range(195, 346, 15)]
        cv.line(lid, lw * 1.25, INK)
        if P["tear"] > 0:
            ph = (t * 1.5 + sd) % 1.0
            cv.dot(ex + sd * rx * .6, ey + rx * .9 + ph * hr * 1.2, hr * .06 * P["tear"], (170, 220, 255))
    if goggles:
        cv.line([HP(-hr * 1.2, -hr * .1), HP(-hr * .3, -hr * .12), HP(hr * .42, -hr * .06)], lw * 1.1, (96, 72, 48), smooth=False)
        cv.ellipse(*HP(hr * .42, -hr * .06), hr * .36, hr * .36, outline=(70, 70, 76), w=lw * 1.3, wob=.3)
        cv.line([HP(hr * .3, -hr * .2), HP(hr * .45, -hr * .3)], lw * .6, (255, 255, 255), smooth=False, wob=0)
    # brows
    for sd, k_ in ((-1, "brow_l"), (1, "brow_r")):
        raise_, tilt = P[k_]
        cx_, cy_ = sd * hr * .42, -hr * (.5 + raise_ * .22)
        inner = HP(cx_ - sd * hr * .2, cy_ + tilt * hr * .22)
        outer = HP(cx_ + sd * hr * .22, cy_ - tilt * hr * .22)
        mid = HP(cx_, cy_ - hr * .05)
        if raise_ > -9 and (raise_ != 0 or tilt != 0):
            cv.line([inner, mid, outer], lw * 1.1, INK)
    # mouth
    m, mo = P["mouth"], P["mopen"]
    mc = (0, hr * .52)
    if m == "smile":
        pts = [HP(mc[0] + u * hr * .42, mc[1] - hr * .02 + (1 - u * u) * hr * .17) for u in (-1, -.5, 0, .5, 1)]
        cv.line(pts, lw * .85, INK)
        for sd in (-1, 1):
            cv.line([HP(sd * hr * .42, mc[1] - hr * .02), HP(sd * hr * .5, mc[1] - hr * .09)], lw * .6, INK, smooth=False)
    elif m == "frown":
        pts = [HP(mc[0] + u * hr * .36, mc[1] + hr * .1 - (1 - u * u) * hr * .17) for u in (-1, -.5, 0, .5, 1)]
        cv.line(pts, lw * .85, INK)
    elif m == "flat":
        cv.line([HP(-hr * .26, mc[1]), HP(hr * .26, mc[1] + hr * .01)], lw * .85, INK)
    elif m == "wobble":
        pts = [HP(u * hr * .34, mc[1] + math.sin(u * 7 + t * 20) * hr * .05) for u in (-1, -.6, -.2, .2, .6, 1)]
        cv.line(pts, lw * .85, INK)
    elif m == "o":
        cv.ellipse(*HP(0, mc[1] + hr * .02), hr * .1 + hr * .06 * mo, hr * .12 + hr * .08 * mo, fill=(70, 24, 24), outline=INK, w=lw * .7)
    elif m == "grin":
        y0 = mc[1] - hr * .06
        w_ = hr * .52
        d_ = hr * .36
        pts = [HP(-w_, y0), HP(w_, y0)]
        for k in range(1, 12):
            a = math.pi * k / 12
            pts.append(HP(w_ * math.cos(a), y0 + d_ * math.sin(a)))
        cv.poly(pts, fill=(70, 24, 24), outline=INK, w=lw * .85, wob=.6)
        tp = [HP(-w_ * .88, y0 + hr * .01), HP(w_ * .88, y0 + hr * .01), HP(w_ * .8, y0 + hr * .1), HP(-w_ * .8, y0 + hr * .1)]
        cv.poly(tp, fill=(255, 255, 255), wob=0)
    elif m in ("open", "scream"):
        mw = hr * (.3 + .2 * mo)
        mh = hr * (.14 + .5 * mo)
        c = HP(0, mc[1] + mh * .25)
        cv.ellipse(*c, mw, mh, fill=(70, 24, 24), outline=INK, w=lw * .8, rot_deg=ang * flip)
        cv.ellipse(*HP(0, mc[1] + mh * 1.0), mw * .55, mh * .38, fill=(210, 96, 104), rot_deg=ang * flip, wob=.3)
    # props
    hp_, ha = hands[1]
    if P["prop"]:
        prop(cv, P["prop"], hp_, P["prop_ang"], s, t, lw)
    for sd in (-1, 1):
        hpos, hd_ = hands[sd]
        hand(cv, hpos, hd_, s, lw, fist=bool(P["prop"]) and sd == 1)
    return dict(head=hc, hr=hr, hand_r=hp_, hand_l=hands[-1][0], hip=(hipx, hipy), sh_r=tx(rot(shoulder, lean)), sh_l=tx(rot(shoulder, lean)), s=s)


def shoe(cv, foot, outward, s, lw):
    """chunky cartoon shoe: toe points outward, light sole line and toe highlight"""
    cx, cy = foot[0] + outward * 0.05 * s, foot[1] - 0.008 * s
    if STYLE["clean"]:
        cv.ellipse(cx, cy, 0.075 * s, 0.032 * s, fill=INK, outline=INK, w=2, rot_deg=-outward * 4, wob=0)
        cv.ellipse(cx + outward * 0.03 * s, cy - 0.011 * s, 0.026 * s, 0.008 * s, fill=(84, 80, 80), rot_deg=-outward * 6, wob=0)
        return
    cv.ellipse(cx, cy, 0.092 * s, 0.043 * s, fill=INK, outline=INK, w=2, rot_deg=-outward * 5, wob=0.4)
    cv.line([(cx - outward * 0.06 * s, cy + 0.03 * s), (cx + outward * 0.08 * s, cy + 0.028 * s)], max(2, lw * .45), (96, 90, 86), smooth=False, wob=0)
    cv.ellipse(cx + outward * 0.035 * s, cy - 0.016 * s, 0.03 * s, 0.011 * s, fill=(88, 84, 84), rot_deg=-outward * 8, wob=0)


def hand(cv, pos, d, s, lw, fist=False):
    """mitten hand with fingers + thumb pointing along the forearm direction d"""
    ang = math.degrees(math.atan2(d[1], d[0]))
    pc = (pos[0] + d[0] * 0.022 * s, pos[1] + d[1] * 0.022 * s)
    if STYLE["clean"]:
        cv.ellipse(pc[0], pc[1], 0.032 * s, 0.026 * s, fill=INK, outline=INK, w=2, rot_deg=ang, wob=0)
        return
    cv.ellipse(pc[0], pc[1], 0.05 * s, 0.04 * s, fill=INK, outline=INK, w=2, rot_deg=ang, wob=0.3)
    fw = max(3.0, 0.021 * s)
    if not fist:
        for a in (-26, 0, 26):
            v = rot(d, a)
            p0 = (pc[0] + v[0] * 0.04 * s, pc[1] + v[1] * 0.04 * s)
            p1 = (pc[0] + v[0] * 0.075 * s, pc[1] + v[1] * 0.075 * s)
            cv.line([p0, p1], fw, INK, smooth=False, wob=0)
    cands = [rot(d, 70), rot(d, -70)]
    v = min(cands, key=lambda c: c[1])
    p0 = (pc[0] + v[0] * 0.025 * s, pc[1] + v[1] * 0.025 * s)
    p1 = (pc[0] + v[0] * 0.058 * s, pc[1] + v[1] * 0.058 * s)
    cv.line([p0, p1], fw * 1.05, INK, smooth=False, wob=0)


def prop(cv, kind, hand, ang, s, t, lw):
    """ang: degrees from straight up, clockwise positive"""
    up = rot((0, -1), ang)
    if kind == "torch":
        L = 0.38 * s
        a = (hand[0] - up[0] * L * .25, hand[1] - up[1] * L * .25)
        b = (hand[0] + up[0] * L, hand[1] + up[1] * L)
        cv.line([a, b], lw * 1.7, (110, 74, 44), smooth=False)
        fire(cv, b[0], b[1] + s * .02, s * .20, t, logs=False)
        cv.glow(b[0], b[1] - s * .1, s * .9, (255, 150, 60), .38)
    elif kind == "club":
        L = 0.46 * s
        a = (hand[0] - up[0] * L * .25, hand[1] - up[1] * L * .25)
        b = (hand[0] + up[0] * L, hand[1] + up[1] * L)
        cv.line([a, b], lw * 1.8, (112, 76, 46), smooth=False)
        cv.ellipse(b[0], b[1], s * .065, s * .085, fill=(122, 84, 52), outline=INK, w=lw * .8, rot_deg=ang, wob=.5)
    elif kind == "stick_rabbit":
        L = 0.5 * s
        a = (hand[0] - up[0] * L * .3, hand[1] - up[1] * L * .3)
        b = (hand[0] + up[0] * L, hand[1] + up[1] * L)
        cv.line([a, b], lw * 1.2, (110, 74, 44), smooth=False)
        m = (hand[0] + up[0] * L * .62, hand[1] + up[1] * L * .62)
        cv.ellipse(m[0], m[1], s * .075, s * .05, fill=(196, 118, 66), outline=INK, w=lw * .8, rot_deg=ang + 80)
    elif kind == "meat":
        m = (hand[0] + up[0] * s * .08, hand[1] + up[1] * s * .08)
        cv.line([hand, (hand[0] - up[0] * s * .08, hand[1] - up[1] * s * .08)], lw, (240, 236, 220), smooth=False)
        cv.ellipse(m[0], m[1], s * .075, s * .05, fill=(196, 112, 60), outline=INK, w=lw * .8, rot_deg=ang + 70)


# ------------------------------------------------------------------ gestures
def run_cycle(t, speed=9.0, amp=40):
    """front-view goofy run: legs alternate wide, arms flail"""
    p = math.sin(t * speed)
    return dict(legL=(10 + amp * max(0, p), 25 * max(0, -p)), legR=(10 + amp * max(0, -p), 25 * max(0, p)),
                bob=-abs(math.sin(t * speed)) * 14, armL=(100 + 50 * p, -20), armR=(100 - 50 * p, -20))


def walk_cycle(t, speed=5.0, amp=22):
    p = math.sin(t * speed)
    return dict(legL=(8 + amp * max(0, p), 14 * max(0, -p)), legR=(8 + amp * max(0, -p), 14 * max(0, p)),
                bob=-abs(math.sin(t * speed)) * 6, armL=(10 + 12 * p, 8), armR=(10 - 12 * p, 8))


def sit_pose(t, seed=0):
    return dict(sit=True, legL=(70, 8), legR=(70, 8), armL=(40, 40), armR=(40, 40), bob=math.sin(t * 2 + seed) * 1.5)


def side_cycle(t, speed=8.0, amp=38.0, bend=55.0, arm=45.0):
    """profile walk/run for figure(..., side=True): legs swing forward/back with knee bend"""
    pa = speed * t
    out = {}
    for key_, ph in (("legL", 0.0), ("legR", math.pi)):
        s_, c_ = math.sin(pa + ph), math.cos(pa + ph)
        out[key_] = (amp * s_, -bend * max(0.0, c_))
    out["armL"] = (-arm * math.sin(pa), 28 + 20 * max(0.0, -math.sin(pa)))
    out["armR"] = (arm * math.sin(pa), 28 + 20 * max(0.0, math.sin(pa)))
    out["bob"] = -abs(math.sin(pa)) * 0.012 * 330
    return out
