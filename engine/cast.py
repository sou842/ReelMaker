# -*- coding: utf-8 -*-
"""Shared scene kit for EVERY new video (look chosen 2026-12-06): painted backgrounds + stickguy characters.
import from a project scenes.py:   from cast import *
  bg(cv, "street_day")                         painted background through the camera (assets/backgrounds/NAME.png)
  actor(cv, "tika", x, gy, t, seq, ...)        stickguy with idle breathing/sway; seq = [(t, mood), ...] or a mood string
  walker(cv, "bro", t, (t0,x0), (t1,x1), gy)   walks between two x positions in a time window (faces travel direction)
  talking(t, s, word_from, word_to)            True while those narration words play -> pass talk=... to actor
  captions(cv, s, t)  label(...)  bubble(...)  sparkle(...)  impact(...)  dizzy_stars(...)  speed_lines(...)
  make_frame(SHOTS, timeline_module)           -> frame(tg) with fades, vignette, captions
CAST maps a name to an outfit in stickguy.OUTFITS; add new characters there."""
import math, os
from PIL import Image, ImageDraw
from lib import *
from stickguy import guy, OUTFITS, MOODS, face_of, mix_face

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CAST = {name: name for name in OUTFITS}        # name -> outfit key
H_ADULT = 520                                   # default character height (head top -> ground), world px
_bg = {}


# ---------------------------------------------------------------- backgrounds
def bg(cv, name, over=1.0, px=0.0, py=0.0, par=1.0):
    """over = scale (>1 gives room to pan); par = parallax (1 glued to world, 0 glued to screen)"""
    if name not in _bg:
        im = Image.open(os.path.join(ROOT, "assets", "backgrounds", name + ".png"))
        _bg[name] = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") and "A" in im.convert("RGBA").getbands() and name.endswith("_fg") else im.convert("RGB")
    img = _bg[name]
    ww, hh = W * over, H * over
    x0, y0 = (W - ww) / 2 + px, (H - hh) / 2 + py
    z = 1 + (cv.z - 1) * par
    cx = W / 2 + (cv.cx - W / 2) * par
    cy = H / 2 + (cv.cy - H / 2) * par
    sx = lambda x: ((x - cx) * z + W / 2 + cv.shk[0]) * SS
    sy = lambda y: ((y - cy) * z + H / 2 + cv.shk[1]) * SS
    L, T_, R, B = sx(x0), sy(y0), sx(x0 + ww), sy(y0 + hh)
    im = img.resize((int(round(R - L)), int(round(B - T_))), Image.BICUBIC)
    cv.im.paste(im, (int(round(L)), int(round(T_))), im if im.mode == "RGBA" else None)
    cv.d = ImageDraw.Draw(cv.im)


def fg(cv, name, par=1.2, over=1.0):
    """transparent foreground layer NAME_fg.png drawn over everything; par > 1 moves faster than the world (depth)"""
    bg(cv, name + "_fg", over=over, par=par)


# ---------------------------------------------------------------- characters
def mood_at(t, seq):
    """current mood name from [(t, mood), ...]"""
    if isinstance(seq, str):
        return seq
    m = seq[0][1]
    for tt, mm in seq:
        if t >= tt:
            m = mm
    return m


def face_at(t, seq, blend=.16):
    """face dict for time t; each mood change blends over `blend` seconds (brows rise, eyes widen, mouth snaps halfway)"""
    if isinstance(seq, str):
        return face_of(seq)
    i = 0
    for j, (tt, mm) in enumerate(seq):
        if t >= tt:
            i = j
    cur = seq[i][1]
    k = (t - seq[i][0]) / blend
    if i == 0 or k >= 1 or seq[i - 1][1] == cur:
        return face_of(cur)
    return mix_face(face_of(seq[i - 1][1]), face_of(cur), ease(clamp(k)))


def actor(cv, who, x, gy, t, seq="smug", P=None, h=H_ADULT, flip=1, seed=0, sway=1.0, talk=False, **kw):
    """idle breathing + small head sway on top of pose P. talk=True flaps the mouth. kw -> stickguy.guy (pockets, hands, face keys)"""
    P = dict(P or pose())
    P["bob"] = P.get("bob", 0) + math.sin(t * 2.2 + seed) * .006 * h * sway
    P["tilt"] = P.get("tilt", 0) + math.sin(t * 1.3 + seed) * 2.5 * sway
    F = face_at(t, seq)
    if talk:
        ph = (t * 9 + seed) % 2
        kw.setdefault("mouth", "o" if ph < 1 else F["mouth"])
    guy(cv, x, gy, h, t, F, P, char=CAST[who], flip=flip, seed=seed, **kw)


def walker(cv, who, t, a, b, gy, seq="happy", h=H_ADULT, speed=7.0, seed=0, run=False, **kw):
    """walk from a=(t0, x0) to b=(t1, x1); stands idle outside the window. Returns current x."""
    (t0, x0), (t1, x1) = a, b
    k = clamp((t - t0) / max(1e-6, t1 - t0))
    x = lerp(x0, x1, k)
    moving = 0 < k < 1
    flip = 1 if x1 >= x0 else -1
    if moving:
        cyc = run_cycle(t, speed * 1.4) if run else walk_cycle(t, speed)
        P = pose(**cyc, lean=(8 if run else 3) * flip)
    else:
        P = pose()
    actor(cv, who, x, gy, t, seq, P, h=h, flip=flip, seed=seed, sway=0 if moving else 1, **kw)
    return x


# ---------------------------------------------------------------- narration helpers
def talking(TL, t, s, w0, w1=None):
    """True while words w0..w1 (indices) of shot s are being spoken. TL = timeline module"""
    W_ = TL.WORDS[s]
    w1 = w0 if w1 is None else w1
    return W_[w0][1] - .03 <= t <= W_[w1][1] + W_[w1][2]


def captions(cv, TL, s, t, y=1130, size=54):
    cur = None
    for (txt, k, n) in TL.CAPS[s]:
        if t >= max(0, TL.WORDS[s][k][1] - .05):
            cur = (txt, k, n)
    if cur is None:
        return
    txt, k, n = cur
    f = font(FONT_B, size * SS)
    lines, line = [], []
    for w_ in txt.split():
        if f.getlength(" ".join(line + [w_])) > (W - 90) * SS and line:
            lines.append(line); line = [w_]
        else:
            line.append(w_)
    lines.append(line)
    y0 = y - (len(lines) - 1) * size * .61
    idx = 0
    for li, ln in enumerate(lines):
        x = W / 2 - f.getlength(" ".join(ln)) / SS / 2
        for w_ in ln:
            wt, wd = TL.WORDS[s][k + idx][1], TL.WORDS[s][k + idx][2]
            col = (255, 214, 64) if wt - .02 <= t < wt + wd + .05 else (255, 255, 255)
            cv.text(w_, x, y0 + li * size * 1.22, size, fill=col, stroke=INK, sw=7, anchor="lm")
            x += f.getlength(w_ + " ") / SS
            idx += 1


# ---------------------------------------------------------------- FX
def label(cv, s, x, y, size, t, t0, rot_=0, col=(255, 236, 160), t1=None):
    k = pop(t, t0, .3)
    if t1 is not None and t > t1:
        k *= clamp(1 - (t - t1) / .2)
    if k > .02:
        cv.text(s, x, y, size * k, fill=col, stroke=INK, sw=8, fnt=FONT_I, rotate=rot_)


def bubble(cv, x, y, w, h, t, t0, text=None, tail=(0, 60), size=40, t1=None):
    k = pop(t, t0, .3)
    if t1 is not None and t > t1:
        k *= clamp(1 - (t - t1) / .2)
    if k < .02:
        return 0
    cv.ellipse(x, y, w / 2 * k, h / 2 * k, fill=(255, 255, 255), outline=INK, w=4, wob=0)
    cv.ellipse(x + tail[0] * .6, y + tail[1] * .55, 9 * k, 9 * k, fill=(255, 255, 255), outline=INK, w=3, wob=0)
    cv.ellipse(x + tail[0], y + tail[1], 5 * k, 5 * k, fill=(255, 255, 255), outline=INK, w=3, wob=0)
    if text and k > .5:
        px, py = cv.P(x, y)
        cv.text(text, px / SS, py / SS, size * k * cv.z, fill=INK, stroke=(255, 255, 255), sw=0)
    return k


def sparkle(cv, x, y, t, t0, r=26):
    k = clamp(1 - abs(t - t0 - .15) / .3)
    if k > 0:
        for a in (0, 45, 90, 135):
            q = math.radians(a)
            cv.line([(x - math.cos(q) * r * k, y - math.sin(q) * r * k), (x + math.cos(q) * r * k, y + math.sin(q) * r * k)], w=4, col=(255, 250, 200), wob=0)


def impact(cv, x, y, t, t0, r=90, col=(255, 240, 150)):
    """comic impact burst (use with a flash frame + thud SFX)"""
    k = clamp((t - t0) / .25)
    if 0 < k < 1:
        a = 1 - k
        pts = []
        for i in range(16):
            rr = r * (.55 + .45 * k) * (1 if i % 2 == 0 else .5)
            q = i * math.pi / 8
            pts.append((x + math.cos(q) * rr, y + math.sin(q) * rr))
        cv.poly(pts, fill=col, outline=INK, w=4 * a + 1, wob=0)


def dizzy_stars(cv, x, y, t, rx=70, n=4):
    for i in range(n):
        q = t * 5 + i * 2 * math.pi / n
        px, py = x + math.cos(q) * rx, y + math.sin(q) * rx * .3
        pts = [(px + math.cos(j * math.pi / 5 - math.pi / 2) * (13 if j % 2 == 0 else 6),
                py + math.sin(j * math.pi / 5 - math.pi / 2) * (13 if j % 2 == 0 else 6)) for j in range(10)]
        cv.poly(pts, fill=(255, 220, 70), outline=INK, w=2.5, wob=0)


def speed_lines(cv, x, y, t, direction=1, n=6, length=140, spread=160):
    for i in range(n):
        yy = y - spread / 2 + spread * hash01(i, 3)
        off = ((t * 900 + i * 97) % 200) * direction
        x0 = x - direction * (60 + 120 * hash01(i, 5)) - off * .3
        cv.line([(x0, yy), (x0 - direction * length * (.6 + .4 * hash01(i, 7)), yy)], w=3, col=(255, 255, 255), wob=0)


def flash(cv, t, t0, dur=.08, col=(255, 255, 255)):
    if t0 <= t < t0 + dur:
        cv.tint(col, .85 * (1 - (t - t0) / dur))


# ---------------------------------------------------------------- frame assembly
def make_frame(SHOTS, TL, vignette=.35):
    NS = len(TL.STARTS)

    def frame(tg):
        s = NS - 1
        for i in range(NS):
            if tg < TL.ENDS[i]:
                s = i
                break
        t = tg - TL.STARTS[s]
        cv = Cv(tg)
        SHOTS[s](cv, t)
        cv.unsquash()
        cv.cam(W / 2, H / 2, 1.0)
        cv.shk = (0, 0)
        cv.vignette(vignette)
        if tg < .25:
            cv.tint((0, 0, 0), 1 - tg / .25)
        if s > 0 and t < .12:
            cv.tint((0, 0, 0), (1 - t / .12) * .8)
        if s < NS - 1 and TL.ENDS[s] - tg < .12:
            cv.tint((0, 0, 0), (.12 - (TL.ENDS[s] - tg)) / .12 * .8)
        if tg > TL.TOTAL - .4:
            cv.tint((0, 0, 0), (tg - (TL.TOTAL - .4)) / .4)
        captions(cv, TL, s, t)
        return cv.out()
    return frame
