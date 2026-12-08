# -*- coding: utf-8 -*-
"""Desk-scene events for story files (loaded by studio.py): laptop, phone, planner, timer, sign_card, desk_lamp, floaters.
All pure functions of time t. (x, y) = bottom-centre of the object, on the desk top (world coords, desk top is about y 780-841).
Sharp at any camera zoom, so a close-up (shot cam=[...]) of a screen stays readable."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops
from fx import *
import fx as FX
import sfx as SX
from evbase import Ev

__all__ = ["laptop", "phone", "planner", "timer", "sign_card", "desk_lamp", "floaters"]
PAPER, GREY, DARK = (246, 246, 242), (190, 194, 202), (52, 56, 66)


def _txt(cv, s, x, y, size, col=(50, 52, 60), anchor="mm"):
    px, py = cv.P(x, y)
    cv.text(s, px / SS, py / SS, size * cv.z, fill=col, stroke=None, sw=0, anchor=anchor)


def _spec(T, v, where):
    """screen / state spec: "doc" or [(time, "doc"), ...] -> sorted [(t, name)]"""
    if isinstance(v, str):
        return [(0.0, v)]
    return sorted((T(a, where), n) for a, n in v)


def _at(seq, t):
    cur = seq[0][1]
    for tt_, n in seq:
        if t >= tt_:
            cur = n
    return cur


# ================================================================ laptop
class laptop(Ev):
    """a laptop whose screen faces the audience. screen = "doc" | "mail" | "chat" | "blank" | "sheet", or [(time, name), ...].
    typing=(t0, t1): keys click and the document fills with text. title = heading on the document. badge = unread count on mail.
    t = appears (pops in), until = disappears."""
    times = ("t", "until")
    SCREENS = ("doc", "mail", "chat", "blank", "sheet")

    def __init__(self, x, y, s=1.0, screen="doc", typing=None, title="Assignment", badge="99+", t=None, until=None, glow=True):
        self.x, self.y, self.s, self.screen, self.typing, self.title, self.badge = x, y, s, screen, typing, title, badge
        self.t, self.until, self.glow = t, until, glow

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._scr = _spec(T, self.screen, where)
        for _, n in self._scr:
            if n not in self.SCREENS:
                T.errors.append("%s: laptop screen '%s' (have: %s)" % (where, n, " ".join(self.SCREENS)))
        self._typ = (T(self.typing[0], where), T(self.typing[1], where)) if self.typing else None

    def _typed(self, t):
        if not self._typ:
            return 0.0
        return clamp((t - self._typ[0]) / max(.01, self._typ[1] - self._typ[0]))

    def front(self, cv, t):
        if self.t is not None and t < self.t or (self.until is not None and t >= self.until):
            return
        s = self.s * (pop(t, self.t, .3) if self.t is not None else 1)
        x, y = self.x, self.y
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        cv.shadow(x, y + 4, 125 * s, 7 * s, .3)
        cv.poly([P(-112, 0), P(112, 0), P(98, -20), P(-98, -20)], fill=(176, 180, 190), outline=INK, w=3.5, wob=0)          # keyboard deck
        for r_ in range(3):
            yy = -4 - r_ * 5
            cv.line([P(-90 + r_ * 4, yy), P(90 - r_ * 4, yy)], 2.2, (84, 88, 98), wob=0)
        cv.poly([P(-22, -2), P(22, -2), P(20, -9), P(-20, -9)], fill=(206, 208, 214), wob=0, outline=None)
        cv.poly([P(-102, -22), P(102, -22), P(96, -150), P(-96, -150)], fill=(60, 62, 72), outline=INK, w=4, wob=0)        # lid
        sc = [P(-92, -28), P(92, -28), P(87, -142), P(-87, -142)]
        name = _at(self._scr, t)
        cv.poly(sc, fill=(18, 22, 30) if name == "blank" else (240, 242, 246), outline=None, wob=0)
        self._screen(cv, t, name, x, y, s)
        if self.glow and cv.z > 0:
            pass

    def _screen(self, cv, t, name, x, y, s):
        cx, top = x, y - 142 * s
        if name == "doc":
            _txt(cv, self.title.upper(), x - 56 * s, top + 16 * s, 12 * s, (40, 44, 56), "lm")
            n_all = 9
            k = self._typed(t)
            vis = n_all if not self._typ else int(round(2 + k * (n_all - 2)))
            for i in range(vis):
                full = 150 if (i + 1) % 4 else 90
                w = full * s if (not self._typ or i < vis - 1) else full * s * (k * (n_all - 2) % 1 if k < 1 else 1)
                yy = top + (34 + i * 11) * s
                cv.line([(x - 76 * s, yy), (x - 76 * s + w, yy)], 3.2 * s, (176, 180, 190), wob=0)
            if self._typ and self._typ[0] <= t < self._typ[1] and int(t * 3) % 2 == 0:
                cv.line([(x - 76 * s, top + (34 + vis * 11) * s - 6 * s), (x - 76 * s, top + (34 + vis * 11) * s + 5 * s)], 2 * s, (40, 44, 56), wob=0)
        elif name == "mail":
            cv.poly([(x - 92 * s, top + 3 * s), (x + 92 * s, top + 3 * s), (x + 87 * s, top + 22 * s), (x - 87 * s, top + 22 * s)], fill=(64, 110, 190), wob=0, outline=None)
            _txt(cv, "INBOX", x - 66 * s, top + 13 * s, 10 * s, (255, 255, 255))
            if self.badge:
                cv.ellipse(x + 70 * s, top + 13 * s, 17 * s, 8 * s, fill=(226, 60, 56), wob=0, outline=None)
                _txt(cv, self.badge, x + 70 * s, top + 13 * s, 9 * s, (255, 255, 255))
            for i in range(6):
                yy = top + (36 + i * 15) * s
                cv.ellipse(x - 78 * s, yy, 3.4 * s, 3.4 * s, fill=(64, 110, 190) if i % 3 != 1 else (200, 204, 212), wob=0, outline=None)
                cv.line([(x - 68 * s, yy - 3 * s), (x - 20 * s, yy - 3 * s)], 3 * s, (90, 94, 106), wob=0)
                cv.line([(x - 68 * s, yy + 3 * s), (x + (55 - i * 6) * s, yy + 3 * s)], 2.4 * s, (190, 194, 202), wob=0)
        elif name == "chat":
            for i, (side, w) in enumerate(((-1, 70), (1, 56), (-1, 82), (1, 44))):
                yy = top + (22 + i * 24) * s
                bx = x + side * (86 - w / 2) * s
                cv.poly([(bx - w / 2 * s, yy - 8 * s), (bx + w / 2 * s, yy - 8 * s), (bx + w / 2 * s, yy + 8 * s), (bx - w / 2 * s, yy + 8 * s)],
                        fill=(206, 224, 255) if side < 0 else (120, 200, 140), wob=0, outline=None)
        elif name == "sheet":
            for r_ in range(7):
                yy = top + (14 + r_ * 16) * s
                cv.line([(x - 88 * s, yy), (x + 88 * s, yy)], 1.4 * s, (200, 204, 212), wob=0)
            for c_ in range(5):
                xx = x - 88 * s + c_ * 44 * s
                cv.line([(xx, top + 6 * s), (xx, top + 118 * s)], 1.4 * s, (200, 204, 212), wob=0)
            for (r_, c_, w, col) in ((1, 0, 2, (150, 190, 240)), (3, 1, 2, (250, 214, 100)), (5, 2, 1, (150, 214, 160))):
                cv.poly([(x - 88 * s + c_ * 44 * s, top + (6 + r_ * 16) * s), (x - 88 * s + (c_ + w) * 44 * s, top + (6 + r_ * 16) * s),
                         (x - 88 * s + (c_ + w) * 44 * s, top + (22 + r_ * 16) * s), (x - 88 * s + c_ * 44 * s, top + (22 + r_ * 16) * s)], fill=col, wob=0, outline=None)

    def sounds(self):
        out = []
        if self._typ:
            t0, t1 = self._typ
            n = int((t1 - t0) * 9)
            for i in range(n):
                tk = t0 + (i + .35 * math.sin(i * 12.9898)) / 9.0
                out.append((tk, SX.key_click(1700 + 400 * ((i * 7) % 5)), .55))
        return out


# ================================================================ phone
class phone(Ev):
    """a phone standing on the desk showing a chat. msgs = [(time, "text", "in"|"out"), ...]: each message pops in; "in" ones buzz + ping.
    On the wide shot the text is tiny: close it up with the shot's cam=[...]. t = appears, until = disappears."""
    times = ("t", "until")

    def __init__(self, x, y, s=1.0, msgs=(), t=None, until=None, sound=True, tilt=-6):
        self.x, self.y, self.s, self.msgs, self.t, self.until, self.snd, self.tilt = x, y, s, list(msgs), t, until, sound, tilt

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._m = []
        for m in self.msgs:
            if len(m) < 2:
                T.errors.append("%s: phone msg needs (time, text[, in/out])" % where)
                continue
            side = m[2] if len(m) > 2 else "in"
            if side not in ("in", "out"):
                T.errors.append("%s: phone msg side must be in or out" % where)
            self._m.append((T(m[0], where), str(m[1]), side))
        self._m.sort(key=lambda q: q[0])

    def _buzz(self, t):
        b = 0.0
        for tm, _, side in self._m:
            if side == "in" and 0 <= t - tm < .45:
                b += math.sin((t - tm) * 140) * 3.2 * (1 - (t - tm) / .45)
        return b

    def front(self, cv, t):
        if self.t is not None and t < self.t or (self.until is not None and t >= self.until):
            return
        s = self.s * (pop(t, self.t, .3) if self.t is not None else 1)
        a = math.radians(self.tilt)
        ox = self._buzz(t) * s
        R = lambda dx, dy: (self.x + ox + (dx * math.cos(a) - dy * math.sin(a)) * s, self.y + (dx * math.sin(a) + dy * math.cos(a)) * s)
        cv.shadow(self.x, self.y + 3, 38 * s, 5 * s, .3)
        cv.poly([R(-32, 0), R(32, 0), R(32, -116), R(-32, -116)], fill=(36, 38, 46), outline=INK, w=3.5, wob=0)
        cv.poly([R(-27, -6), R(27, -6), R(27, -110), R(-27, -110)], fill=(236, 240, 246), wob=0, outline=None)
        cv.poly([R(-27, -6), R(27, -6), R(27, -20), R(-27, -20)], fill=(222, 226, 234), wob=0, outline=None)
        vis = [m for m in self._m if t >= m[0]]
        if not vis:
            cv.ellipse(*R(0, -60), 4 * s, 4 * s, fill=(150, 154, 166), wob=0, outline=None)
        y0 = -98
        for k, (tm, txt, side) in enumerate(vis[-5:]):
            u = pop(t, tm, .25)
            hh = 15
            yy = y0 + k * (hh + 5)
            if len(vis) > 5 or True:
                yy -= max(0, len(vis[-5:]) - 5) * (hh + 5)
            w = min(48, 10 + len(txt) * 3.1)
            x1 = -22 + w if side == "in" else 22
            x0 = -22 if side == "in" else 22 - w
            cx_, cy_ = (x0 + x1) / 2, yy + hh / 2
            hw, hh2 = (x1 - x0) / 2 * u, hh / 2 * u
            col = (214, 220, 232) if side == "in" else (86, 196, 120)
            cv.poly([R(cx_ - hw, cy_ - hh2), R(cx_ + hw, cy_ - hh2), R(cx_ + hw, cy_ + hh2), R(cx_ - hw, cy_ + hh2)], fill=col, wob=0, outline=None)
            if u > .7:
                _txt(cv, txt[:9], *R(cx_, cy_), 6.4 * s, (30, 34, 44) if side == "in" else (255, 255, 255))

    def bright(self, cv, t):
        pass

    def sounds(self):
        if not self.snd:
            return []
        out = []
        for tm, _, side in self._m:
            if side == "in":
                out += [(tm, SX.buzz(), .55), (tm + .05, SX.notify(), .35)]
            else:
                out.append((tm, SX.pop_(900), .3))
        return out


# ================================================================ planner
class planner(Ev):
    """an open day-planner. tags = [(time, "BLUE", (r, g, b)), ...] colour blocks that slide into the time rows one by one (pop + paper sound).
    title = text on the cover tab. t = appears."""
    times = ("t", "until")

    def __init__(self, x, y, s=1.0, tags=(), title="DAILY PLANNER", t=None, until=None):
        self.x, self.y, self.s, self.tags, self.title, self.t, self.until = x, y, s, list(tags), title, t, until

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._tg = sorted(((T(a[0], where), a[1], tuple(a[2]) if len(a) > 2 else (120, 170, 230)) for a in self.tags), key=lambda q: q[0])

    def front(self, cv, t):
        if self.t is not None and t < self.t or (self.until is not None and t >= self.until):
            return
        s = self.s * (pop(t, self.t, .3) if self.t is not None else 1)
        x, y = self.x, self.y
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        cv.shadow(x, y + 4, 150 * s, 7 * s, .3)
        cv.poly([P(-150, 4), P(150, 4), P(140, -92), P(-140, -92)], fill=(60, 64, 76), outline=INK, w=4, wob=0)          # cover edge
        cv.poly([P(-142, -2), P(0, -2), P(0, -90), P(-134, -90)], fill=PAPER, outline=INK, w=2.5, wob=0)                  # left page
        cv.poly([P(0, -2), P(142, -2), P(134, -90), P(0, -90)], fill=(250, 250, 246), outline=INK, w=2.5, wob=0)          # right page
        _txt(cv, self.title, *P(-70, -76), 8.4 * s, (70, 74, 90))
        for i in range(6):
            yy = -16 - i * 11
            cv.line([P(-132 + i * 1.3, yy), P(-8, yy)], 1.3 * s, (196, 200, 210), wob=0)
            cv.line([P(8, yy), P(130 - i * 1.3, yy)], 1.3 * s, (196, 200, 210), wob=0)
        for i, (tm, lab, col) in enumerate(self._tg):
            u = pop(t, tm, .3)
            if u <= 0:
                continue
            row = i % 5
            yy = -16 - row * 14
            xo = 14
            slide = (1 - min(1, u)) * 30
            cv.poly([P(xo + 8 + slide, yy - 5.5 * u), P(xo + 112 + slide, yy - 5.5 * u), P(xo + 112 + slide, yy + 6 * u), P(xo + 8 + slide, yy + 6 * u)], fill=col, outline=INK, w=1.8, wob=0)
            if u > .7:
                _txt(cv, lab, *P(xo + 60 + slide, yy), 7.4 * s, (36, 40, 52))
        cv.ellipse(*P(-6, -92), 3 * s, 3 * s, fill=(210, 70, 62), outline=INK, w=1.5, wob=0)

    def sounds(self):
        return [(tm, SX.page(.22), .45) for tm, _, _ in self._tg] + [(tm + .12, SX.pop_(820), .3) for tm, _, _ in self._tg]


# ================================================================ timer
class timer(Ev):
    """a stopwatch: the red slice shrinks from t0 to t1, soft ticks every second, a ding at t1. label = text under it."""
    times = ("t0", "t1", "t", "until")

    def __init__(self, x, y, s=1.0, t0=0, t1=None, label="", t=None, until=None, ticks=True):
        self.x, self.y, self.s, self.t0, self.t1, self.label, self.t, self.until, self.ticks = x, y, s, t0, t1, label, t, until, ticks
        if t1 is None:
            self.t1 = t0 + 5

    def front(self, cv, t):
        if self.t is not None and t < self.t or (self.until is not None and t >= self.until):
            return
        s = self.s * (pop(t, self.t, .3) if self.t is not None else 1)
        cx, cy = self.x, self.y - 50 * s
        cv.shadow(self.x, self.y + 3, 48 * s, 6 * s, .3)
        cv.poly([(cx - 9 * s, cy - 46 * s), (cx + 9 * s, cy - 46 * s), (cx + 8 * s, cy - 56 * s), (cx - 8 * s, cy - 56 * s)], fill=(190, 60, 56), outline=INK, w=2.5, wob=0)
        cv.ellipse(cx, cy, 44 * s, 44 * s, fill=(236, 238, 242), outline=INK, w=4, wob=0)
        k = clamp((t - self.t0) / max(.01, self.t1 - self.t0))
        n = 40
        pts = [(cx, cy)] + [(cx + 36 * s * math.sin(2 * math.pi * (k + (1 - k) * i / n)), cy - 36 * s * math.cos(2 * math.pi * (k + (1 - k) * i / n))) for i in range(n + 1)]
        if k < 1:
            cv.poly(pts, fill=(236, 110, 100), wob=0, outline=None)
        for j in range(12):
            a = j * math.pi / 6
            cv.line([(cx + 37 * s * math.sin(a), cy - 37 * s * math.cos(a)), (cx + 42 * s * math.sin(a), cy - 42 * s * math.cos(a))], 2 * s, INK, wob=0)
        a = 2 * math.pi * k
        cv.line([(cx, cy), (cx + 33 * s * math.sin(a), cy - 33 * s * math.cos(a))], 3 * s, INK, wob=0)
        cv.ellipse(cx, cy, 4 * s, 4 * s, fill=INK, wob=0, outline=None)
        if self.label:
            _txt(cv, self.label, cx, cy + 62 * s, 12 * s, (50, 46, 40))

    def sounds(self):
        out = []
        if self.ticks:
            n = int(self.t1 - self.t0)
            out += [(self.t0 + i + .02, SX.tick(.03), .5) for i in range(1, n + 1)]
        out.append((self.t1, SX.ding(1760, .9), .4))
        return out


# ================================================================ sign card
class sign_card(Ev):
    """a folded table sign with two lines of text (a task name and its time box)"""
    times = ("t", "until")

    def __init__(self, x, y, line1="ASSIGNMENT", line2="20 MIN", s=1.0, t=None, until=None):
        self.x, self.y, self.l1, self.l2, self.s, self.t, self.until = x, y, line1, line2, s, t, until

    def front(self, cv, t):
        if self.t is not None and t < self.t or (self.until is not None and t >= self.until):
            return
        s = self.s * (pop(t, self.t, .3) if self.t is not None else 1)
        x, y = self.x, self.y
        P = lambda dx, dy: (x + dx * s, y + dy * s)
        cv.shadow(x, y + 3, 64 * s, 5 * s, .3)
        cv.poly([P(-60, 0), P(60, 0), P(54, -76), P(-54, -76)], fill=(244, 238, 222), outline=INK, w=3.5, wob=0)
        cv.poly([P(-60, 0), P(-50, 6), P(50, 6), P(60, 0)], fill=(214, 206, 188), outline=INK, w=2.5, wob=0)
        _txt(cv, self.l1, *P(0, -52), 12 * s, (50, 46, 42))
        cv.line([P(-34, -42), P(34, -42)], 1.6 * s, (140, 130, 118), wob=0)
        _txt(cv, self.l2, *P(0, -22), 19 * s, (40, 36, 34))

    def sounds(self):
        return [(self.t, SX.pop_(640), .4)] if self.t else []


# ================================================================ desk lamp
class desk_lamp(Ev):
    """an articulated desk lamp pointing left (flip=-1 faces right) with a warm light cone onto the desk.
    on = time it is switched on (click). flicker = (t0, t1) it stutters. cone=False draws only the lamp."""
    times = ("on", "t")

    def __init__(self, x, y, s=1.0, on=0, flip=1, cone=True, flicker=None, k=.55, reach=300):
        self.x, self.y, self.s, self.on, self.flip, self.cone, self.flicker, self.k, self.reach = x, y, s, on, flip, cone, flicker, k, reach
        self.t = None

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._fl = (T(self.flicker[0], where), T(self.flicker[1], where)) if self.flicker else None

    def _lit(self, t):
        if t < self.on:
            return 0.0
        if self._fl and self._fl[0] <= t < self._fl[1]:
            return .35 + .65 * (math.sin(t * 61) * math.sin(t * 23) > -.2)
        return 1.0

    def _geom(self):
        f, s = self.flip, self.s
        P = lambda dx, dy: (self.x + f * dx * s, self.y + dy * s)
        return P, P(-86, -150)

    def front(self, cv, t):
        P, head = self._geom()
        s, f = self.s, self.flip
        cv.shadow(self.x, self.y + 3, 50 * s, 6 * s, .3)
        cv.poly([P(-34, 0), P(34, 0), P(28, -10), P(-28, -10)], fill=(70, 74, 86), outline=INK, w=3, wob=0)
        cv.line([P(0, -8), P(-6, -82), P(-62, -138)], 5 * s, INK, wob=0)
        cv.line([P(0, -8), P(-6, -82), P(-62, -138)], 2.6 * s, (150, 154, 166), wob=0)
        cv.ellipse(*P(-6, -82), 5.5 * s, 5.5 * s, fill=(110, 114, 126), outline=INK, w=2.5, wob=0)
        lit = self._lit(t)
        cv.poly([P(-58, -150), P(-102, -138), P(-124, -108), P(-76, -104)], fill=(62, 66, 78), outline=INK, w=3.5, wob=0)       # shade
        if lit > 0:
            cv.ellipse(*P(-98, -108), 20 * s, 6 * s, fill=(255, 238, 186), wob=0, outline=None)

    def bright(self, cv, t):
        lit = self._lit(t)
        if lit <= 0 or not self.cone:
            return
        P, head = self._geom()
        s = self.s
        a, b = P(-98, -106), P(-52, -106)
        far_l, far_r = P(-98 - self.reach, 40), P(-52 - self.reach * .25, 56)
        pts = [cv.P(*q) for q in (a, b, far_r, far_l)]
        lw, lh = cv.im.size[0] // 4, cv.im.size[1] // 4
        m = Image.new("L", (lw, lh), 0)
        ImageDraw.Draw(m).polygon([(px / 4, py / 4) for px, py in pts], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(5))
        ys = np.asarray(m, np.float32) / 255.0
        ax, ay = pts[0][0] / 4, pts[0][1] / 4
        yy, xx = np.mgrid[0:lh, 0:lw]
        fall = np.clip(1 - np.sqrt((xx - (ax + pts[1][0] / 4) / 2) ** 2 + (yy - ay) ** 2) / (cv.sc(self.reach * 1.1) / 4), 0, 1) ** 1.2
        L = ys * fall * self.k * lit
        col = np.array((255, 214, 140), np.float32)
        lay = Image.fromarray(np.clip(L[:, :, None] * col, 0, 255).astype(np.uint8), "RGB").resize(cv.im.size, Image.BILINEAR)
        cv.im = ImageChops.add(cv.im, lay)
        cv.d = ImageDraw.Draw(cv.im)

    def sounds(self):
        return [(self.on, SX.click(), .5)] if self.on > .05 else []


# ================================================================ floating message icons
class floaters(Ev):
    """small icons (chat, mail, doc, bell, alert) orbiting a point (a stressed head): they pop in one by one at t0..t1 and circle until `until`.
    kinds = tuple of icon names (cycled); n = how many; r = orbit radius."""
    times = ("t0", "until")
    KINDS = ("chat", "mail", "doc", "bell", "alert")

    def __init__(self, x, y, t0=0, until=None, kinds=("chat", "mail", "doc"), n=4, r=190, speed=.55, s=1.0):
        self.x, self.y, self.t0, self.until, self.kinds, self.n, self.r, self.speed, self.s = x, y, t0, until, tuple(kinds), n, r, speed, s

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        for k in self.kinds:
            if k not in self.KINDS:
                T.errors.append("%s: floaters icon '%s' (have: %s)" % (where, k, " ".join(self.KINDS)))

    def _icon(self, cv, kind, x, y, s):
        if kind == "chat":
            cv.ellipse(x, y, 30 * s, 22 * s, fill=(124, 214, 150), outline=INK, w=3, wob=0)
            cv.poly([(x - 14 * s, y + 16 * s), (x - 24 * s, y + 34 * s), (x - 2 * s, y + 20 * s)], fill=(124, 214, 150), outline=INK, w=3, wob=0)
            for i in (-1, 0, 1):
                cv.dot(x + i * 11 * s, y, 3.4 * s, (50, 90, 60))
        elif kind == "mail":
            cv.poly([(x - 30 * s, y - 20 * s), (x + 30 * s, y - 20 * s), (x + 30 * s, y + 20 * s), (x - 30 * s, y + 20 * s)], fill=(250, 250, 244), outline=INK, w=3, wob=0)
            cv.line([(x - 30 * s, y - 20 * s), (x, y + 3 * s), (x + 30 * s, y - 20 * s)], 3, INK, wob=0)
        elif kind == "doc":
            cv.poly([(x - 22 * s, y - 30 * s), (x + 22 * s, y - 30 * s), (x + 22 * s, y + 30 * s), (x - 22 * s, y + 30 * s)], fill=(250, 250, 244), outline=INK, w=3, wob=0)
            for i in range(4):
                cv.line([(x - 14 * s, y - 18 * s + i * 11 * s), (x + (14 - i * 3) * s, y - 18 * s + i * 11 * s)], 2.2, (150, 154, 166), wob=0)
        elif kind == "bell":
            cv.poly([(x - 22 * s, y + 14 * s), (x + 22 * s, y + 14 * s), (x + 14 * s, y - 14 * s), (x, y - 26 * s), (x - 14 * s, y - 14 * s)], fill=(250, 210, 80), outline=INK, w=3, wob=0)
            cv.dot(x, y + 22 * s, 5 * s, (250, 210, 80))
        elif kind == "alert":
            cv.poly([(x, y - 28 * s), (x + 30 * s, y + 22 * s), (x - 30 * s, y + 22 * s)], fill=(240, 90, 80), outline=INK, w=3, wob=0)
            _txt(cv, "!", x, y + 8 * s, 26 * s, (255, 255, 255))

    def front(self, cv, t):
        if t < self.t0 or (self.until is not None and t >= self.until):
            return
        out = 1.0 if self.until is None else clamp((self.until - t) / .25)
        for i in range(self.n):
            ti = self.t0 + i * .22
            u = pop(t, ti, .3) * out
            if u <= 0:
                continue
            a = 2 * math.pi * i / self.n + (t - self.t0) * self.speed * 2 * math.pi * .35
            x = self.x + self.r * math.cos(a)
            y = self.y + self.r * .42 * math.sin(a) + 8 * math.sin(t * 3 + i)
            self._icon(cv, self.kinds[i % len(self.kinds)], x, y, self.s * u * (.85 + .25 * (math.sin(a) + 1) / 2))

    def sounds(self):
        return [(self.t0 + i * .22, SX.pop_(500 + 90 * i), .35) for i in range(self.n)]
