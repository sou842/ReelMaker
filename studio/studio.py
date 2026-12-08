# -*- coding: utf-8 -*-
"""STUDIO: turn a short story file into a finished video. One event list drives picture + sound + light + shake + music dips.
A story file (projects/NAME/story.py) does `from studio import *` and defines TITLE, MUSIC, SHOTS = [shot(...), ...].
Run:  python studio/make.py projects/NAME/story.py voice|check|stills|audio|video
Time specs (everywhere a time is asked): 2.5 | "bang" (start of that narration word) | "the#1" (2nd "the") |
  "bang+0.5" / "long-0.2" | "end" / "end-1" (end of the shot)."""
import os, sys, re, json, math, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "engine"))
sys.path.insert(0, HERE)
import numpy as np
from fx import *
import fx as FX
import sfx as SX
import motion as MO
from cast import mood_at, impact, dizzy_stars
from stickguy import MOODS
from evbase import Ev

PAD = .75
NIGHT_TINT, DAY_TINT = (.62, .66, 1.0), (.5, .58, 1.0)


class StoryError(Exception):
    pass


# ================================================================ time specs
_TS = re.compile(r"^([a-z0-9']+)(?:#(\d+))?([+-]\d*\.?\d+)?$")


def _norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


class Clock:
    """resolves time specs for one shot"""
    def __init__(self, words, length, errors, where):
        self.words, self.length, self.errors, self.where = words, length, errors, where

    def __call__(self, spec, what=""):
        if spec is None:
            return None
        if isinstance(spec, (int, float)):
            return float(spec)
        m = _TS.match(str(spec).strip().lower().replace(" ", ""))
        if not m:
            self.errors.append("%s: bad time '%s' %s" % (self.where, spec, what))
            return 0.0
        w, nth, off = m.group(1), int(m.group(2) or 0), float(m.group(3) or 0)
        if w == "end":
            return self.length + off
        k = 0
        for (tx, t0, d) in self.words:
            if _norm(tx) == w:
                if k == nth:
                    return t0 + off
                k += 1
        self.errors.append("%s: word '%s'%s not in the narration %s" % (self.where, w, "#%d" % nth if nth else "", what))
        return 0.0


# ================================================================ poses
def _pose(name, x, gy, h, t, arg=None, flip=1):
    """-> (pose dict, hands dict|None). Names: idle cheer point_up point thumbsup ears panic brace facepalm shrug wave hold think"""
    hd = None
    if name == "idle":
        P = pose()
    elif name == "cheer":
        P = pose(armL=(150, 25), armR=(150, 25))
    elif name == "point_up":
        P = pose(armR=(150, 20))
    elif name == "point":
        P = pose(armR=(95, 5))
    elif name == "thumbsup":
        P = pose(armL=(20, 20), armR=(150, 15))
    elif name == "ears":
        P, hd = pose(), {-1: (x - .11 * h, gy - .87 * h), 1: (x + .11 * h, gy - .87 * h)}
    elif name == "brace":
        P, hd = pose(legL=(16, 0), legR=(16, 0), shake=4), {-1: (x - .11 * h, gy - .87 * h), 1: (x + .11 * h, gy - .87 * h)}
    elif name == "panic":
        P = pose(armL=(100, -20), armR=(100, -20), shake=3)
    elif name == "facepalm":
        P, hd = pose(), {1: (x + flip * .057 * h, gy - .875 * h)}
    elif name == "shrug":
        P = pose(armL=(70, -60), armR=(70, -60))
    elif name == "wave":
        P = pose(armR=(150 + 15 * math.sin(t * 10), 25))
    elif name == "think":
        P, hd = pose(), {1: (x + flip * .06 * h, gy - .74 * h)}
    elif name == "drink":                     # hand (with cup, see prop(..., held=)) at the mouth
        P, hd = pose(), {1: (x + flip * .07 * h, gy - .70 * h)}
    elif name == "eat":
        P, hd = pose(), {1: (x + flip * .05 * h, gy - .69 * h - 6 * abs(math.sin(t * 9)))}
    elif name == "offer":                     # holds something out in front
        P, hd = pose(), {1: (x + flip * .30 * h, gy - .52 * h)}
    elif name == "hips":
        P, hd = pose(), {-1: (x - .13 * h, gy - .45 * h), 1: (x + .13 * h, gy - .45 * h)}
    elif name == "type":                      # both hands on the desk around arg = (x, y), fingers jittering
        ax, ay = tuple(arg(t) if callable(arg) else arg)
        P, hd = pose(), {-1: (ax - 36, ay + 3 * math.sin(t * 19)), 1: (ax + 36, ay + 3 * math.sin(t * 19 + 2.1))}
    elif name == "hold":                      # arg = (x, y) world point for the right hand
        P, hd = pose(armL=(20, 20)), {1: tuple(arg(t) if callable(arg) else arg)}
    else:
        raise StoryError("unknown pose '%s'" % name)
    return P, hd


POSES = "idle cheer point_up point thumbsup ears panic brace facepalm shrug wave think drink eat offer hips hold type".split()


# ================================================================ story building blocks (used by story files)
class Guy:
    def __init__(self, who, x, moods="smug", poses=(), jumps=(), flip=1, walk=None, soot=None, hat_off=None, look=None,
                 h=HC, seed=None, run=False, outfit=None, vibrate=None, hits=(), sit=0):
        self.who, self.x, self.moods, self.poses, self.jumps = who, x, moods, list(poses), list(jumps)
        self.flip, self.walk, self.soot, self.hat_off, self.look, self.h, self.run = flip, walk, soot, hat_off, look, h, run
        self.seed, self.outfit, self.vibrate, self.hits = seed, outfit, vibrate, list(hits)
        self.sit = sit

    def resolve(self, T, errs, where):
        w = "%s %s" % (where, self.who)
        if self.who not in CAST:
            errs.append("%s: unknown character '%s' (have: %s)" % (where, self.who, ", ".join(sorted(CAST))))
        seq = [(0.0, self.moods)] if isinstance(self.moods, str) else [(T(a, w), m) for a, m in self.moods]
        for _, m in seq:
            if m not in MOODS:
                errs.append("%s: unknown mood '%s'" % (w, m))
        self._seq = list(seq)
        self._poses = []
        for p in self.poses:
            tm, name = p[0], p[1]
            if name not in POSES:
                errs.append("%s: unknown pose '%s' (have: %s)" % (w, name, " ".join(POSES)))
            self._poses.append((T(tm, w), name, p[2] if len(p) > 2 else None))
        self._poses.sort(key=lambda q: q[0])
        self._jumps = [(T(j[0], w), j[1]) if isinstance(j, tuple) else (T(j, w), 90) for j in self.jumps]
        self._walk = [(T(a, w), x) for a, x in self.walk] if self.walk else None
        self._W = None
        if self._walk:
            (t0, x0), (t1, x1) = self._walk[0], self._walk[-1]
            self._W = MO.Walk(t0, x0, t1, x1, self.h, self.run)
        self._soot = T(self.soot, w)
        self._hat = T(self.hat_off, w)
        v = self.vibrate
        self._vib = None if v is None else ((T(v[0], w), T(v[1], w)) if isinstance(v, (tuple, list)) else (T(v, w), 1e9))
        self._hits = []
        for hh in self.hits:
            th, kind = T(hh[0], w), hh[1]
            o = hh[2] if len(hh) > 2 else {}
            if kind not in MO.HIT_KINDS:
                errs.append("%s: unknown hit '%s' (have: %s)" % (w, kind, " ".join(MO.HIT_KINDS)))
                continue
            d = o.get("dir", -self.flip)
            d = {"left": -1, "right": 1}.get(d, d)
            ho = MO.Hit(th, kind, 1 if d >= 0 else -1, o.get("force", 1.0), T(o.get("get_up"), w), self.h)
            self._hits.append(ho)
            back = mood_at(ho.end() + .3, seq)
            if kind == "knock":
                ex = [(th, "pain"), (th + ho.t1, "ko")] + ([(ho.get_up, "dizzy"), (ho.get_up + 1.2, back)] if ho.get_up is not None else [])
            elif kind == "bonk":
                ex = [(th, "pain"), (th + .25, "dizzy"), (th + 1.3, back)]
            else:
                ex = [(th, "shock"), (th + .62, "dizzy"), (th + 1.5, back)]
            self._seq = [q for q in self._seq if not (th <= q[0] <= ho.end())] + ex
        self._seq.sort(key=lambda q: q[0])

    # ---- pose with smooth switching
    def _base(self, t, x, flip):
        name, arg, tm, prev = "idle", None, None, ("idle", None)
        for (tq, nm, a) in self._poses:
            if t >= tq:
                prev, (name, arg), tm = (name, arg), (nm, a), tq
        cur = _pose(name, x, GY, self.h, t, arg, flip)
        if tm is None:
            return cur
        return MO.blend_pose(_pose(prev[0], x, GY, self.h, t, prev[1], flip), cur, t - tm)

    def shake(self, t):
        return sum(h.shake(t) for h in self._hits)

    def sounds(self):
        from sfx import thud, bonk, boing
        fn = dict(thud=thud, bonk=bonk, boing=boing)
        out = []
        for h in self._hits:
            out += [(tt, fn[n](), g) for tt, n, g in h.sounds()]
        for tj, hj in self._jumps:
            out.append((tj + .5, thud(170, .22), .3))
        return out

    def draw(self, cv, t, idx):
        x, flip, moving = self.x, self.flip, False
        W_ = self._W
        if W_:
            x = W_.x(t)
            if t >= W_.t0:
                flip = W_.sign
            moving = W_.moving(t)
        P, hd = self._base(t, x, flip)
        if moving:
            P, hd = W_.pose(t, pose()), None
        # jump: crouch, stretch, land
        sx_ = sy_ = 1.0
        lift = 0.0
        js = None
        for tj, hj in self._jumps:
            js = MO.jump_state(t, tj, hj)
            if js:
                break
        P = dict(P)
        if js and not moving:
            P = MO.jump_pose(P, js)
            lift, sx_, sy_ = js["lift"], js["sx"], js["sy"]
            P["bob"] = P.get("bob", 0) - lift
        if self._vib and self._vib[0] <= t < self._vib[1]:
            P["shake"] = max(P.get("shake", 0), 6)
            x += math.sin(t * 90) * 4
        kw = {}
        if self._soot is not None and t >= self._soot:
            kw["soot"] = 1
        o = dict(self.outfit or {})
        if self._hat is not None and t >= self._hat:
            o["hat"] = None
        if o:
            kw["outfit"] = o
        if self.look:
            kw["look"] = self.look
        seed = self.seed if self.seed is not None else idx * 3 + 1
        sway = 0 if moving else 1
        hs = None
        for ho in self._hits:
            hs = ho.state(t)
            if hs:
                break
        if hs:
            self._draw_hit(cv, t, x, flip, P, hd, hs, ho, seed, kw)
            return
        if sy_ != 1.0:
            cv.squash(x, GY - lift, sx_, sy_)
        actor(cv, self.who, x, GY + self.sit, t, self._seq, P, h=self.h, flip=flip, hands=hd, seed=seed, sway=sway, **({'shadow': False} if self.sit else {}), **kw)
        cv.unsquash()
        if js and js["lift"] == 0 and js["air"] == 0 and js["back"] == 0:        # landing dust
            u = t - (js_land(self._jumps, t))
            if 0 <= u < .45:
                k = u / .45
                for sd in (-1, 1):
                    for j, (dx, r0) in enumerate(((50, 16), (95, 12), (140, 9))):
                        px = x + sd * (dx + 110 * k * (1 + j * .3)) * self.h / 520
                        cv.dot(px, GY - 8 - 30 * k * (1 + j * .2), r0 * (1 - k * .5) * self.h / 520 * (1 + 1.4 * k), (226, 214, 190))

    def _draw_hit(self, cv, t, x, flip, P, hd, hs, ho, seed, kw):
        h = self.h
        xc = x + hs["dx"]
        ang, lift = hs["ang"], hs["lift"]
        cmh = ho.cm_height(ang) if ho.kind == "knock" else .4 * h
        cy = GY - cmh - lift                                  # centre-of-mass height on screen
        lying = clamp(abs(ang) / 95.0)
        cv.shadow(xc, GY + 3, (.2 + .12 * lying) * h / (1 + lift / 300.0), .026 * h, .3)
        P = dict(P)
        if ho.kind == "knock":
            u = hs["age"]
            if u < ho.t1 and not (ho.get_up is not None and t > ho.get_up):
                f = 25 * math.sin(t * 28)
                P.update(armL=(120 + f, 30), armR=(120 - f, 30), legL=(24, 30), legR=(24, 30))
            elif ho.get_up is None or t <= ho.get_up:
                P.update(armL=(65, 15), armR=(65, 15), legL=(14, 8), legR=(14, 8))
            hd = None
        elif ho.kind == "bonk" and hs["age"] > .09:
            P, hd = _pose("ears", xc, GY, h, t)
            P = dict(P)
        else:
            hd = None
        seq = self._seq
        gy_draw = cy + .4 * h                                 # draw upright with the body centre at cy
        if ho.kind == "knock":
            cv.squash(xc, cy, hs["sx"], hs["sy"])
            cv.spin(xc, cy, ang)
            actor(cv, self.who, xc, gy_draw, t, seq, P, h=h, flip=flip, hands=hd, seed=seed, sway=0, shadow=False, **kw)
            cv.unspin()
        else:
            cv.squash(xc, GY, hs["sx"], hs["sy"])
            cv.spin(xc, GY, ang)
            actor(cv, self.who, xc, GY - lift, t, seq, P, h=h, flip=flip, hands=hd, seed=seed, sway=0, shadow=False, **kw)
            cv.unspin()
        cv.unsquash()
        impact(cv, xc, GY - .6 * h, t, ho.th, r=95 * ho.f)
        if hs["stars"]:
            dizzy_stars(cv, xc, GY - 1.02 * h * hs["sy"] - lift, t, rx=.14 * h)


def js_land(jumps, t):
    """touchdown time of the jump that is landing at time t"""
    for tj, hj in jumps:
        if tj + .5 <= t <= tj + .5 + MO.LAND:
            return tj + .5
    return 1e9


def guy(who, x, moods="smug", **kw):
    """a character. moods = "happy" or [(time, mood), ...]; poses=[(time, name[, arg])]; jumps=[time or (time, height)];
    walk=[(time, x0), (time, x1)]; sit=pixels (lowers him behind a desk); soot=time (burnt face); hat_off=time; flip=-1 faces left; look=(dx, dy)"""
    return Guy(who, x, moods, **kw)


class boom(Ev):
    """explosion at (x, y): flash + sparks + smoke + light + camera shake + BANG sound + music dip"""
    times = ("t",)

    def __init__(self, t, x, y, R=120, big=True, text=None, text_xy=None, smoke_col=(176, 176, 182), seed=5):
        self.t, self.x, self.y, self.R, self.big, self.text, self.text_xy, self.sc, self.seed = t, x, y, R, big, text, text_xy, smoke_col, seed

    def bright(self, cv, t):
        if t >= self.t:
            FX.boom(cv, self.x, self.y, t, self.t, self.R, seed=self.seed, smoke_col=self.sc)

    def top(self, cv, t):
        if self.text:
            tx, ty = self.text_xy or (self.x, max(220, self.y - 520))
            FX.bang_text(cv, self.text, tx, ty, t, self.t, 130 if self.big else 100, self.t + 1.2, -8)
        flash(cv, t, self.t, .11)

    def lights(self, t):
        return [(self.x, self.y, 750 if self.big else 450, 1.5 * FX.burst_k(t, self.t, .8), (1.0, .85, .5))]

    def shake(self, t):
        return (16 if self.big else 8) * FX.burst_k(t, self.t, .7)

    def sounds(self):
        s = [(self.t, SX.bang(1.0), 1.0), (self.t, SX.big_boom(2.0 if self.big else 1.2), .8 if self.big else .5),
             (self.t + .05, SX.sparkle_tail(1.2, 30), .5)]
        return s

    def dips(self):
        return [self.t] if self.big else []


class text(Ev):
    """pop-in caption text in the scene (keep y < 1040). until = when it disappears"""
    times = ("t", "until")

    def __init__(self, t, s, x=360, y=300, size=70, until=None, rot=0, col=(255, 236, 160), ding=False):
        self.t, self.s, self.x, self.y, self.size, self.until, self.rot, self.col, self.ding = t, s, x, y, size, until, rot, col, ding

    def top(self, cv, t):
        label(cv, self.s, self.x, self.y, self.size, t, self.t, self.rot, self.col, self.until)

    def sounds(self):
        return [(self.t, SX.ding(1300, 1.0), .45)] if self.ding else []


class campfire(Ev):
    """fire on the ground all shot long, warm flicker light + crackle sound"""
    times = ("flare",)

    def __init__(self, x, y, size=92, flare=None):
        self.x, self.y, self.size, self.flare = x, y, size, flare

    def bright(self, cv, t):
        k = FX.burst_k(t, self.flare, .8) if self.flare is not None else 0
        fire(cv, self.x, self.y - 6, self.size + 120 * k, t)

    def lights(self, t):
        return [(self.x, self.y - 60, 430 + 15 * math.sin(t * 9), .8, (1.0, .6, .25))]

    def sounds(self):
        return [(0.0, SX.fire_crackle(self._len), .9)]

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._len = T.length


class cracker(Ev):
    """a firecracker tube at (x, y) (held or on the ground). fuse lit at `light`, explodes at `boom` (full boom event)"""
    times = ("light", "boom")

    def __init__(self, x, y, light, boom, angle=-30, size=22, col=RED, text="BOOM", text_xy=None, upright=False):
        self.x, self.y, self.light, self.boom, self.angle, self.size, self.col, self.upright = x, y, light, boom, angle, size, col, upright
        self._b = globals()["boom"](boom, x, y, 120, True, text, text_xy)

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._b.resolve(T, where)

    def _tip(self, t):
        a = math.radians(-90 if self.upright else self.angle)
        L = 70 if self.upright else 40
        return (self.x + math.cos(a) * L, self.y + math.sin(a) * L), a

    def front(self, cv, t):
        if t >= self.boom:
            return
        (tx, ty), a = self._tip(t)
        bx, by = self.x - math.cos(a) * (40 if self.upright else 32), self.y - math.sin(a) * (40 if self.upright else 32)
        FX.tube(cv, bx, by, tx, ty, self.size * (1.5 if self.upright else 1), self.col, nodes=False, band=GOLD)
        fl = clamp((t - self.light) / max(.01, self.boom - self.light)) if t > self.light else 0
        L = 32 * (1 - fl)
        fx_, fy_ = tx + math.cos(a) * L, ty + math.sin(a) * L
        cv.line([(tx, ty), (tx + math.cos(a) * 32, ty + math.sin(a) * 32)] if t <= self.light else [(tx, ty), (fx_, fy_)], 3, (60, 50, 40), wob=0)
        self._spark = (fx_, fy_)

    def bright(self, cv, t):
        if self.light <= t < self.boom:
            (tx, ty), a = self._tip(t)
            fl = clamp((t - self.light) / max(.01, self.boom - self.light))
            L = 32 * (1 - fl)
            FX.fuse_spark(cv, tx + math.cos(a) * L, ty + math.sin(a) * L, t)
        self._b.bright(cv, t)

    def top(self, cv, t): self._b.top(cv, t)

    def lights(self, t):
        return [(self.x, self.y, 300, .6 if self.light <= t < self.boom else 0, (1, .75, .4))] + self._b.lights(t)

    def shake(self, t): return self._b.shake(t)

    def sounds(self):
        return [(self.light - .1, SX.match_strike(), .7), (self.light, SX.hiss(max(.1, self.boom - self.light), 1.0), .9)] + self._b.sounds()

    def dips(self): return self._b.dips()


class firework(Ev):
    """rocket rises .7 s then bursts at (x, y) at time t. whistle + bang sound"""
    times = ("t",)

    def __init__(self, t, x, y, col=(255, 200, 60), R=170, seed=0):
        self.t, self.x, self.y, self.col, self.R, self.seed = t, x, y, col, R, seed

    def bright(self, cv, t):
        FX.firework(cv, self.x, self.y, t, self.t, self.col, 34, self.R, seed=self.seed)

    def lights(self, t):
        return [(self.x, self.y + 300, 650, .7 * FX.burst_k(t, self.t, 1.4), tuple(v / 255 for v in self.col))]

    def sounds(self):
        return [(self.t - .7, SX.whistle_up(.7), .35), (self.t, SX.bang(.7, 3500), .7), (self.t + .1, SX.sparkle_tail(1.6, 30), .5)]


class monsters(Ev):
    """glowing eyes in the dark appear at t, flee at flee (rumble + slide-whistle)"""
    times = ("t", "flee")

    def __init__(self, t, flee, pairs=((120, 520, 1.7), (610, 480, 1.5), (600, 680, 1.3), (115, 700, 1.4))):
        self.t, self.flee, self.pairs = t, flee, pairs

    def back(self, cv, t):
        FX.monster_eyes(cv, t, self.t, self.flee, self.pairs)

    def sounds(self):
        return [(self.t, SX.rumble(1.2, 3, .4, 200), .5), (self.flee, SX.slide(1400, 300, .6), .5), (self.flee + .1, SX.whoosh(.6, 2200), .5)]


class flying_cap(Ev):
    """a character's cap flies off at t from (x, y)"""
    times = ("t",)

    def __init__(self, t, x, y, col=(70, 112, 196)):
        self.t, self.x, self.y, self.col = t, x, y, col

    def front(self, cv, t):
        if t > self.t:
            d = t - self.t
            cx, cy = self.x + 120 * d, self.y - 700 * d + 900 * d * d
            if cy < GY - 10:
                cv.ellipse(cx, cy, 48, 26, fill=self.col, outline=INK, w=3, rot_deg=d * 500, wob=0)


class crate(Ev):
    """box of fireworks on the ground at x (label text optional)"""
    def __init__(self, x, label="MADE IN CHINA"):
        self.x, self.label = x, label

    def back(self, cv, t):
        x = self.x
        cv.poly([(x, GY - 40), (x + 130, GY - 40), (x + 130, GY - 130), (x, GY - 130)], fill=(170, 120, 70), outline=INK, w=4, wob=0)
        for i in range(5):
            FX.tube(cv, x + 14 + i * 25, GY - 128, x + 14 + i * 25, GY - 175 - (i % 2) * 18, 17, (210, 50, 40) if i % 2 else (60, 120, 200), nodes=False, band=GOLD)
        if self.label:
            FX.screen_text(cv, self.label, x + 65, GY - 85, 14, (60, 30, 20), (230, 200, 150), 0)


class cauldron(Ev):
    """bubbling pot at (x, y). boil = time it starts boiling hard (bubbling sound grows); empty = time it is blown empty"""
    times = ("boil", "empty")

    def __init__(self, x, y, liquid=(110, 200, 90), boil=None, empty=None, boil_col=(220, 80, 50)):
        self.x, self.y, self.liquid, self.boil, self.empty, self.bc = x, y, liquid, boil, empty, boil_col

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        self._len = T.length

    def _b(self, t):
        return clamp(t / self.boil) if self.boil else 0

    def back(self, cv, t):
        if self.empty is not None and t >= self.empty:
            FX.cauldron(cv, self.x, self.y, t, (50, 46, 46), .2)
        else:
            b = self._b(t)
            FX.cauldron(cv, self.x, self.y + math.sin(t * 50) * 3 * b, t, FX.mix_col(self.liquid, self.bc, b), 1 + 2.5 * b)

    def lights(self, t):
        if self.empty is not None and t >= self.empty:
            return []
        return [(self.x, self.y - 80, 300, .3 + .4 * self._b(t), (1, .5, .3))]

    def sounds(self):
        end = self.empty if self.empty is not None else self._len
        s = [(0.0, SX.bubbling(end, 4.0 + 5 * (self.boil is not None)), .55)]
        if self.boil:
            s.append((.8, SX.rumble(max(.1, end - .8), 9, 1.0, 300), .5))
        return s


class smoke(Ev):
    times = ("t",)

    def __init__(self, t, x, y, R=150, dur=3.5, col=(120, 116, 116), seed=13, rise=40):
        self.t, self.x, self.y, self.R, self.dur, self.col, self.seed, self.rise = t, x, y, R, dur, col, seed, rise

    def bright(self, cv, t):
        FX.smoke(cv, self.x, self.y, t, self.t, self.R, 7, self.dur, self.col, seed=self.seed, rise=self.rise)

    def sounds(self):
        return [(self.t, SX.hiss(1.6, .5), .5)]


class sound(Ev):
    """a raw sound effect at t. name = any function in studio/sfx.py (bonk ding thud whoosh boing gong trombone cheer ...)"""
    times = ("t",)

    def __init__(self, t, name, gain=.6, **args):
        self.t, self.name, self.gain, self.args = t, name, gain, args

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        fn = getattr(SX, self.name, None)
        if not callable(fn) or self.name.startswith("_") or self.name in _NOT_SOUNDS:
            T.errors.append("%s: unknown sound '%s' (have: %s)" % (where, self.name, " ".join(sound_names())))
        else:
            import inspect
            try:
                inspect.signature(fn).bind(**self.args)
            except TypeError as e:
                T.errors.append("%s: sound '%s' %s; it takes: %s" % (where, self.name, e, inspect.signature(fn)))

    def sounds(self):
        return [(self.t, getattr(SX, self.name)(**self.args), self.gain)]


class custom(Ev):
    """escape hatch: fn(cv, t, at) drawn at layer back|front|bright|top. `at` resolves time specs of this shot.
    sounds = [(time, "sfx name", gain, {args})]"""
    def __init__(self, fn, layer="front", sounds=(), light=None, shake=None):
        self.fn, self.layer, self.snd, self.light_fn, self.shake_fn = fn, layer, sounds, light, shake

    def resolve(self, T, where):
        self.at = T
        self._s = [(T(a), getattr(SX, n)(**(o[0] if o else {})), g) for a, n, g, *o in self.snd]

    def _maybe(self, layer, cv, t):
        if self.layer == layer:
            self.fn(cv, t, self.at)

    def back(self, cv, t): self._maybe("back", cv, t)
    def front(self, cv, t): self._maybe("front", cv, t)
    def bright(self, cv, t): self._maybe("bright", cv, t)
    def top(self, cv, t): self._maybe("top", cv, t)
    def lights(self, t): return self.light_fn(t, self.at) if self.light_fn else []
    def shake(self, t): return self.shake_fn(t, self.at) if self.shake_fn else 0.0
    def sounds(self): return self._s


class Shot:
    def __init__(self, line, bg, cast=(), events=(), zoom=1.25, camx=360, amb=1.0, night=False, tail=.6, fg=True, cam=None):
        self.line, self.bg, self.cast, self.events = line, bg, list(cast), list(events)
        self.zoom, self.camx, self.amb, self.night, self.tail, self.fg, self.cam = zoom, camx, amb, night, tail, fg, cam


def shot(line, bg, cast=(), events=(), **kw):
    """one narration line = one shot. zoom = 1.25 or [(time, zoom), ...]; camx = x or [(time, x)];
    amb < 1 darkens (night=True gives blue night tint); tail = extra seconds after the last word.
    cam = [(time, zoom, x, y[, how]), ...] camera cuts and moves: y = world y at the screen centre (None = keep the ground in
    place; a desk close-up is about y 800); how = "cut" (default, jumps) or seconds (eases there over that long)"""
    return Shot(line, bg, cast, events, **kw)


# ================================================================ story runtime
class Story:
    def __init__(self, path):
        self.path = os.path.abspath(path)
        self.dir = os.path.dirname(self.path)
        self.build = os.path.join(self.dir, "build")
        spec = importlib.util.spec_from_file_location("story_" + str(abs(hash(self.path))), self.path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.m = m
        self.shots = m.SHOTS
        self.music = getattr(m, "MUSIC", "pentatonic")
        self.voice_engine = getattr(m, "VOICE_ENGINE", "kokoro")    # kokoro (offline, commercial-safe) | edge (testing only)
        self.voice = getattr(m, "VOICE", None)
        self.errors, self.warnings = [], []
        self.ready = False
        self._paint_backgrounds(getattr(m, "BACKGROUNDS", {}))
        tj = os.path.join(self.build, "timing.json")
        if os.path.exists(tj):
            self._load_timing(json.load(open(tj, encoding="utf-8")))

    def _paint_backgrounds(self, specs):
        """BACKGROUNDS = {name: paint spec} in a story -> painted once, repainted when the spec changes"""
        if not specs:
            return
        import hashlib
        import paint as PT
        d = PT.OUT = os.path.join(self.dir, "backgrounds")
        os.makedirs(d, exist_ok=True)
        for name, spec in specs.items():
            h = hashlib.md5(repr(sorted(spec.items())).encode()).hexdigest()[:10]
            stamp = os.path.join(d, name + ".spec")
            if os.path.exists(os.path.join(d, name + ".png")) and os.path.exists(stamp) and open(stamp).read() == h:
                continue
            try:
                if "image" in spec:
                    PT.from_image(name, spec["image"])
                else:
                    PT.paint(name, dict(spec))
                open(stamp, "w").write(h)
                print("painted background", name)
            except Exception as e:
                self.errors.append("background '%s': %s" % (name, e))

    def _load_timing(self, D):
        errs = self.errors
        if [d["text"] for d in D] != [s.line for s in self.shots]:
            errs.append("narration changed since the last 'voice' run: run voice again")
            return
        self.WORDS = [[(w["w"], w["t"], w["d"]) for w in d["words"]] for d in D]
        self.LEN = [W_[-1][1] + W_[-1][2] + PAD + s.tail for W_, s in zip(self.WORDS, self.shots)]
        self.STARTS, acc = [], 0.0
        for L in self.LEN:
            self.STARTS.append(acc)
            acc += L
        self.TOTAL = acc
        self.ENDS = self.STARTS[1:] + [acc]
        self.CAPS = [_chunks(s.line) for s in self.shots]
        self.clocks = []
        for i, s in enumerate(self.shots):
            where = "shot %d" % (i + 1)
            T = Clock(self.WORDS[i], self.LEN[i], errs, where)
            self.clocks.append(T)
            if s.bg and not self.bg_file(s.bg):
                errs.append("%s: background '%s' not found (list built-ins: make.py - backgrounds; or paint it via BACKGROUNDS)" % (where, s.bg))
            s._fg = bool(s.fg and s.bg and self.bg_file(s.bg + "_fg"))
            s._zoom = [(T(a, where + " zoom"), z) for a, z in s.zoom] if isinstance(s.zoom, (list, tuple)) else [(0, s.zoom)]
            s._camx = [(T(a, where + " camx"), x) for a, x in s.camx] if isinstance(s.camx, (list, tuple)) else [(0, s.camx)]
            s._cam = None
            if s.cam:
                ks = []
                for k in s.cam:
                    how = k[4] if len(k) > 4 else "cut"
                    if how != "cut" and not isinstance(how, (int, float)):
                        errs.append("%s: cam how must be \"cut\" or seconds, got %r" % (where, how))
                        how = "cut"
                    ks.append((T(k[0], where + " cam"), k[1], k[2], k[3] if len(k) > 3 else None, how))
                ks.sort(key=lambda q: q[0])
                s._cam = ks
            for g in s.cast:
                g.resolve(T, errs, where)
            for e in s.events:
                e.resolve(T, where)
                for nm in e.times:
                    v = getattr(e, nm)
                    if v is not None and v > self.LEN[i] + .01:
                        errs.append("%s: %s.%s at %.2fs is after the shot ends (%.2fs): raise tail=" % (where, type(e).__name__, nm, v, self.LEN[i]))
                for a in ("y",):
                    if isinstance(e, text) and e.y > 1040:
                        errs.append("%s: text '%s' y=%d is under the captions (keep y < 1040)" % (where, e.s, e.y))
        self._camera_warnings()
        self.ready = True

    def _view(self, s, t):
        """camera at time t -> (zoom, x, y centre)"""
        z = key(s._zoom, t) if len(s._zoom) > 1 else s._zoom[0][1]
        x = key(s._camx, t) if len(s._camx) > 1 else s._camx[0][1]
        cy = GY - (1000 - 640) / z
        if s._cam:
            cur = (z, x, cy)
            for k in s._cam:
                if t < k[0]:
                    break
                tgt = (k[1], k[2], k[3] if k[3] is not None else GY - 360 / k[1])
                if k[4] == "cut" or t >= k[0] + k[4]:
                    cur = tgt
                else:
                    u = clamp((t - k[0]) / k[4])
                    u = u * u * (3 - 2 * u)
                    cur = tuple(lerp(a, b, u) for a, b in zip(cur, tgt))
                    break
            z, x, cy = cur
        return z, x, cy

    def _camera_warnings(self):
        """warn when the camera pushes a character's body off screen"""
        for i, s in enumerate(self.shots):
            for g in s.cast:
                bad = []
                n = int(self.LEN[i] / .25) + 1
                for k in range(n):
                    t = k * .25
                    z, cx, cyy = self._view(s, t)
                    if s._cam and abs(cyy - (GY - 360 / z)) > 40:
                        continue                                  # close-up on purpose
                    x = g.x
                    if g._walk:
                        (t0, x0), (t1, x1) = g._walk[0], g._walk[-1]
                        x = lerp(x0, x1, clamp((t - t0) / max(1e-6, t1 - t0)))
                    sx = (x - cx) * z + W / 2
                    half = .09 * g.h * z
                    if sx - half < 0 or sx + half > W:
                        bad.append(t)
                if bad:
                    self.warnings.append("shot %d: %s is cut off screen at %.1f-%.1fs (camx/zoom/x)" % (i + 1, g.who, bad[0], bad[-1]))

    def bg_file(self, name):
        """story-local backgrounds/NAME.png first, then the built-in assets/backgrounds"""
        for d in (os.path.join(self.dir, "backgrounds"), os.path.join(ROOT, "assets", "backgrounds")):
            p = os.path.join(d, name + ".png")
            if os.path.exists(p):
                return p
        return None

    def _preload_bg(self, name):
        import cast as CA
        from PIL import Image as _I
        if name in CA._bg:
            return
        p = self.bg_file(name)
        if p:
            im = _I.open(p)
            CA._bg[name] = im.convert("RGBA") if name.endswith("_fg") else im.convert("RGB")

    # ------------------------------------------------ picture
    def draw_shot(self, i, cv, t):
        s = self.shots[i]
        evs = s.events
        shk = sum(e.shake(t) for e in evs) + sum(g.shake(t) for g in s.cast if hasattr(g, 'shake'))
        z, x, cy = self._view(s, t)
        cv.cam(x, cy, z, shake=shk)
        if s.bg:
            self._preload_bg(s.bg)
            bg(cv, s.bg)
        for e in evs: e.back(cv, t)
        for k, g in enumerate(s.cast): g.draw(cv, t, k + i * 5)
        for e in evs: e.front(cv, t)
        lights = [l for e in evs for l in e.lights(t)]
        if s.amb < .999 or any(l[3] > 0 for l in lights):
            FX.lighting(cv, s.amb, lights, NIGHT_TINT if s.night else DAY_TINT)
        for e in evs: e.bright(cv, t)
        if s._fg:
            self._preload_bg(s.bg + "_fg")
            pf = self.bg_file(s.bg + "_fg")[:-4] + ".par"
            fg(cv, s.bg, par=float(open(pf).read()) if os.path.exists(pf) else 1.15)
        for e in evs: e.top(cv, t)

    def frame(self, tg):
        NS = len(self.shots)
        s = NS - 1
        for i in range(NS):
            if tg < self.ENDS[i]:
                s = i
                break
        t = tg - self.STARTS[s]
        cv = Cv(tg)
        self.draw_shot(s, cv, t)
        cv.unsquash()
        cv.cam(W / 2, H / 2, 1.0)
        cv.shk = (0, 0)
        cv.vignette(.3)
        if tg < .25:
            cv.tint((0, 0, 0), 1 - tg / .25)
        if s > 0 and t < .12:
            cv.tint((0, 0, 0), (1 - t / .12) * .8)
        if s < NS - 1 and self.ENDS[s] - tg < .12:
            cv.tint((0, 0, 0), (.12 - (self.ENDS[s] - tg)) / .12 * .8)
        if tg > self.TOTAL - .4:
            cv.tint((0, 0, 0), (tg - (self.TOTAL - .4)) / .4)
        captions(cv, self, s, t)
        return cv.out()

    # ------------------------------------------------ sound
    def mix(self):
        import wave, subprocess
        import music as MU
        SR = SX.SR
        N = int((self.TOTAL + .5) * SR)
        sfx_ = np.zeros(N)
        dips = []
        for i, s in enumerate(self.shots):
            for e in s.events:
                for (lt, x, g) in e.sounds():
                    SX.add(sfx_, self.STARTS[i] + lt, x, g)
                dips += [self.STARTS[i] + d for d in e.dips()]
            for g in s.cast:
                for (lt, x, gn) in g.sounds():
                    SX.add(sfx_, self.STARTS[i] + lt, x, gn)
        mus = getattr(MU, self.music)(N, self.TOTAL)
        dip = np.ones(N)
        for tb in dips:
            i0, i1 = int(tb * SR), int((tb + 1.2) * SR)
            if i0 < N:
                i1 = min(N, i1)
                seg = np.clip((np.arange(i1 - i0) / SR) / 1.2, 0, 1) ** 2
                dip[i0:i1] = np.minimum(dip[i0:i1], .15 + .85 * seg)
        mus *= dip
        sfx_ = MU.reverb(sfx_, .22, .9)
        mus = MU.reverb(mus, .12, 1.2)
        voice = np.zeros(N)
        for i in range(len(self.shots)):
            src = os.path.join(self.build, "voice-%02d.mp3" % (i + 1))
            wav = os.path.join(self.build, "voice-%02d.wav" % (i + 1))
            subprocess.run([SX.FF, "-y", "-i", src, "-ar", str(SR), "-ac", "1", wav], capture_output=True)
            with wave.open(wav) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
            last = self.WORDS[i][-1][1] + self.WORDS[i][-1][2] + .4
            x = x[:int(last * SR)]
            x[-int(.15 * SR):] *= np.linspace(1, 0, int(.15 * SR))
            SX.add(voice, self.STARTS[i], x, 1.0)
        e = SX.lowpass(np.abs(voice), 6.0)
        e = np.clip(e / (np.percentile(e, 95) + 1e-9), 0, 1)
        mix = voice * 1.25 + mus * .30 * (1 - .55 * e) + sfx_ * (.24 - .07 * e)
        end = int(self.TOTAL * SR)
        fade = np.ones(N)
        fi, fo = int(.3 * SR), int(.7 * SR)
        fade[:fi] = np.linspace(0, 1, fi)
        fade[end - fo:end] = np.linspace(1, 0, fo)
        fade[end:] = 0
        mix = np.tanh(mix * fade * 1.1) / np.tanh(1.1)
        mix = mix / (np.max(np.abs(mix)) + 1e-9) * .89
        out = os.path.join(self.build, "mix.wav")
        with wave.open(out, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((mix[:end] * 32767).astype(np.int16).tobytes())
        return out


def _chunks(text_):
    out, k = [], 0
    for ph in re.findall(r"[^.,!?]+[.,!?]?", text_):
        ws = ph.split()
        if not ws:
            continue
        parts = [ws] if len(ws) <= 6 else [ws[:len(ws) // 2 + len(ws) % 2], ws[len(ws) // 2 + len(ws) % 2:]]
        for p in parts:
            out.append((" ".join(p), k, len(p)))
            k += len(p)
    return out


_STORY = None


def worker_frame(i):
    """pool worker: story path comes from env STUDIO_STORY (Windows spawns fresh processes)"""
    global _STORY
    if _STORY is None:
        _STORY = Story(os.environ["STUDIO_STORY"])
    return _STORY.frame(i / 30)


# ================================================================ sounds list
_NOT_SOUNDS = {"tt", "add", "env", "lp", "lowpass", "tone", "noise", "hp"}


def sound_names():
    import inspect
    return sorted(n for n, f in vars(SX).items() if inspect.isfunction(f) and not n.startswith("_") and n not in _NOT_SOUNDS
                  and f.__module__ == SX.__name__)


# ================================================================ motion helper for props / animals
def _track(T, where, x, y, fly):
    """fly = [(time, (x, y)), ...] keyframes (arc=height via 3rd item). returns fn(t) -> (x, y)"""
    if not fly:
        return lambda t: (x, y)
    keys = [(T(f[0], where), f[1], f[2] if len(f) > 2 else 0) for f in fly]
    keys = [(keys[0][0] - 1e-3, (x, y), 0)] + keys if keys[0][1] != (x, y) else keys

    def pos(t):
        if t <= keys[0][0]:
            return keys[0][1]
        for (t0, p0, _), (t1, p1, arc) in zip(keys, keys[1:]):
            if t < t1:
                k = clamp((t - t0) / max(1e-6, t1 - t0))
                return lerp(p0[0], p1[0], k), lerp(p0[1], p1[1], k) - math.sin(math.pi * k) * arc
        return keys[-1][1]
    return pos


# ================================================================ animals
ANIMALS = ("goat", "dog", "cat", "chicken", "cow", "horse")
_ACOL = {"goat": (240, 236, 226), "dog": (196, 140, 84), "cat": (150, 150, 160), "chicken": (250, 250, 245),
         "cow": (250, 250, 250), "horse": (150, 96, 60)}


class animal(Ev):
    """side-view cartoon animal standing at x on the ground. kind: goat dog cat chicken cow horse.
    flip=-1 faces left; s = size; walk=[(time, x0), (time, x1)]; dance=time (bouncing from then on, or (t0, t1));
    jump=[times]; col=(r,g,b); eyes='happy'|'shock'|'dizzy'"""
    times = ()

    def __init__(self, kind, x, flip=1, s=1.0, walk=None, dance=None, jump=(), col=None, eyes="happy", eyes_at=None, y=None):
        self.kind, self.x, self.flip, self.s, self.walk, self.dance, self.jumps = kind, x, flip, s, walk, dance, list(jump)
        self.col, self.eyes, self.eyes_at, self.y = col or _ACOL.get(kind, (220, 220, 220)), eyes, eyes_at, y

    def resolve(self, T, where):
        if self.kind not in ANIMALS:
            T.errors.append("%s: unknown animal '%s' (have: %s)" % (where, self.kind, " ".join(ANIMALS)))
        self._walk = [(T(a, where), x) for a, x in self.walk] if self.walk else None
        d = self.dance
        self._dance = None if d is None else ((T(d[0], where), T(d[1], where)) if isinstance(d, (tuple, list)) else (T(d, where), 1e9))
        self._jumps = [T(j, where) for j in self.jumps]
        self._eyes = [(T(a, where), e) for a, e in self.eyes_at] if self.eyes_at else [(0, self.eyes)]

    def front(self, cv, t):
        x, f, moving = self.x, self.flip, False
        if self._walk:
            (t0, x0), (t1, x1) = self._walk[0], self._walk[-1]
            k = clamp((t - t0) / max(1e-6, t1 - t0))
            x, moving = lerp(x0, x1, k), 0 < k < 1
            if moving:
                f = 1 if x1 >= x0 else -1
        dn = self._dance and self._dance[0] <= t < self._dance[1]
        gy = self.y if self.y is not None else GY
        s = self.s * 1.4 * (1.5 if self.kind in ("cow", "horse") else .75 if self.kind in ("cat", "chicken") else 1)
        lift = sum(FX.jump(t, tj, .45, 70 * s) for tj in self._jumps) + (-abs(math.sin(t * 9 + x)) * 50 * s if dn else 0)
        y = gy + lift
        tilt = math.sin(t * 9 + x) * 14 if dn else 0
        c, ink = self.col, INK
        if self.kind == "chicken":
            cv.line([(x - 8 * s, y - 40 * s), (x - 8 * s, y)], 4, (230, 160, 40), wob=0)
            cv.line([(x + 8 * s, y - 40 * s), (x + 8 * s + (math.sin(t * 14) * 10 if moving or dn else 0), y)], 4, (230, 160, 40), wob=0)
            cv.ellipse(x, y - 70 * s, 42 * s, 34 * s, fill=c, outline=ink, w=3, wob=0)
            cv.poly([(x - f * 40 * s, y - 80 * s), (x - f * 66 * s, y - 104 * s), (x - f * 60 * s, y - 70 * s)], fill=c, outline=ink, w=3, wob=0)
            hx, hy = x + f * 34 * s, y - 112 * s + tilt
            cv.ellipse(hx, hy, 20 * s, 20 * s, fill=c, outline=ink, w=3, wob=0)
            cv.poly([(hx + f * 18 * s, hy - 4 * s), (hx + f * 36 * s, hy + 2 * s), (hx + f * 18 * s, hy + 8 * s)], fill=(240, 170, 40), outline=ink, w=2, wob=0)
            cv.ellipse(hx - f * 2 * s, hy - 22 * s, 8 * s, 8 * s, fill=(220, 50, 50), wob=0)
            self._eye(cv, hx + f * 6 * s, hy - 4 * s, s, t)
            return
        bl, bh = {"goat": (62, 34), "dog": (58, 30), "cat": (50, 24), "cow": (78, 44), "horse": (80, 40)}[self.kind]
        legl = {"goat": 46, "dog": 38, "cat": 32, "cow": 50, "horse": 72}[self.kind]
        by = y - (legl + bh * .5) * s
        for i, dx in enumerate((-bl * .62, -bl * .42, bl * .42, bl * .62)):    # legs
            sw = math.sin(t * 14 + i * math.pi) * 22 if (moving or dn) else 0
            col_ = c if i in (1, 2) else tuple(int(v * .85) for v in c)
            cv.line([(x + f * dx * s, by + bh * .4 * s), (x + f * (dx + sw) * s, y)], 9 * s, ink, wob=0)
            cv.line([(x + f * dx * s, by + bh * .4 * s), (x + f * (dx + sw) * s, y - 2)], 5.5 * s, col_, wob=0)
        tw = math.sin(t * (18 if self.kind == "dog" else 4)) * 14
        if self.kind == "horse":
            cv.line([(x - f * bl * s, by - 10 * s), (x - f * (bl + 26) * s, by + 40 * s + tw)], 12 * s, (80, 50, 30), wob=0)
        else:
            tl = {"goat": 14, "dog": 34, "cat": 46, "cow": 30}[self.kind]
            cv.line([(x - f * bl * s, by - 6 * s), (x - f * (bl + tl * .6) * s, by - (tl + tw) * s)], 6 * s, ink, wob=0)
            cv.line([(x - f * bl * s, by - 6 * s), (x - f * (bl + tl * .6) * s, by - (tl + tw) * s)], 3 * s, c, wob=0)
        cv.ellipse(x, by, bl * s, bh * s, fill=c, outline=ink, w=3.5, wob=0)
        if self.kind == "cow":
            for k_ in range(3):
                cv.ellipse(x + (k_ - 1) * 30 * s, by - (k_ % 2) * 12 * s, 14 * s, 10 * s, fill=INK, wob=0)
        nk = {"goat": (54, -40), "dog": (54, -34), "cat": (44, -28), "cow": (70, -30), "horse": (72, -62)}[self.kind]
        hx, hy = x + f * nk[0] * s, by + nk[1] * s + tilt
        if self.kind == "horse":
            cv.line([(x + f * 50 * s, by - 10 * s), (hx, hy)], 26 * s, ink, wob=0)
            cv.line([(x + f * 50 * s, by - 10 * s), (hx, hy)], 20 * s, c, wob=0)
            cv.line([(x + f * 40 * s, by - 30 * s), (hx - f * 6 * s, hy - 10 * s)], 6 * s, (60, 36, 20), wob=0)
        hr = {"goat": 24, "dog": 24, "cat": 22, "cow": 28, "horse": 22}[self.kind]
        cv.ellipse(hx, hy, hr * s, hr * .85 * s, fill=c, outline=ink, w=3, wob=0)
        sn = {"goat": 18, "dog": 22, "cat": 8, "cow": 20, "horse": 26}[self.kind]
        if sn > 10:
            cv.ellipse(hx + f * sn * s, hy + 6 * s, 14 * s, 11 * s, fill=tuple(int(v * .92) for v in c) if self.kind != "cow" else (240, 180, 180), outline=ink, w=2.5, wob=0)
            cv.dot(hx + f * (sn + 10) * s, hy + 2 * s, 3.5 * s, INK)
        if self.kind == "goat":
            cv.line([(hx - f * 6 * s, hy - 18 * s), (hx - f * 22 * s, hy - 42 * s)], 5 * s, (120, 100, 80), wob=0)
            cv.line([(hx + f * 22 * s, hy + 16 * s), (hx + f * 24 * s, hy + 34 * s)], 5 * s, (200, 196, 186), wob=0)
        if self.kind == "dog":
            cv.ellipse(hx - f * 14 * s, hy + 4 * s, 9 * s, 20 * s, fill=tuple(int(v * .7) for v in c), outline=ink, w=2.5, rot_deg=f * 20, wob=0)
        if self.kind == "cat":
            for e in (-1, 1):
                cv.poly([(hx + e * 14 * s, hy - 12 * s), (hx + e * 20 * s, hy - 34 * s), (hx + e * 4 * s, hy - 18 * s)], fill=c, outline=ink, w=2.5, wob=0)
            for e in (-1, 1):
                cv.line([(hx + f * 10 * s, hy + 6 * s), (hx + f * 34 * s, hy + (4 + e * 6) * s)], 1.5, INK, wob=0)
        if self.kind == "cow":
            for e in (-1, 1):
                cv.line([(hx + e * 14 * s, hy - 18 * s), (hx + e * 26 * s, hy - 32 * s)], 5 * s, (240, 230, 200), wob=0)
        self._eye(cv, hx + f * 6 * s, hy - 6 * s, s, t)

    def _eye(self, cv, x, y, s, t):
        e = self._eyes[0][1]
        for tt_, ee in self._eyes:
            if t >= tt_:
                e = ee
        if e == "shock":
            cv.ellipse(x, y, 9 * s, 9 * s, fill=(255, 255, 255), outline=INK, w=2, wob=0)
            cv.dot(x, y, 3 * s, INK)
        elif e == "dizzy":
            for k in range(2):
                cv.line([(x - 6 * s, y - 6 * s), (x + 6 * s, y + 6 * s)] if k else [(x - 6 * s, y + 6 * s), (x + 6 * s, y - 6 * s)], 2.5, INK, wob=0)
        else:
            cv.ellipse(x, y, 4.5 * s, 6 * s, fill=INK, wob=0)
            cv.dot(x + 1.5 * s, y - 2 * s, 1.5 * s, (255, 255, 255))


# ================================================================ props
PROPS = ("cup", "mug", "bush", "basket", "book", "phone", "moneybag", "coin", "sign", "rock", "box", "bottle", "bowl", "berry",
         "bomb", "lightbulb", "scroll", "sword", "apple", "letter")


def draw_prop(cv, kind, x, y, s=1.0, t=0.0, rot_=0.0, col=None, n=6, label_=None, steam=True):
    """draw one prop with its BOTTOM-CENTRE at (x, y)"""
    R = lambda dx, dy: (x + (dx * math.cos(math.radians(rot_)) - dy * math.sin(math.radians(rot_))) * s,
                        y + (dx * math.sin(math.radians(rot_)) + dy * math.cos(math.radians(rot_))) * s)
    if kind in ("cup", "mug"):
        c = col or ((250, 250, 245) if kind == "cup" else (200, 70, 60))
        if kind == "mug":
            cv.ellipse(*R(30, -26), 14 * s, 14 * s, fill=None, outline=INK, w=5 * s, wob=0)
        cv.poly([R(-26, -54), R(26, -54), R(20, 0), R(-20, 0)], fill=c, outline=INK, w=3.5, wob=0)
        cv.ellipse(*R(0, -53), 24 * s, 6 * s, fill=(96, 56, 30), wob=0)
        if steam:
            for i in range(3):
                ph = (t * .8 + i * .33) % 1
                px, py = R(-12 + i * 12 + math.sin(t * 3 + i) * 5, -64 - ph * 50)
                cv.ellipse(px, py, (5 + 6 * ph) * s, (5 + 6 * ph) * s, fill=(235, 235, 235), wob=0)
    elif kind == "bush":
        for dx, dy, r in ((-50, -40, 50), (50, -40, 50), (0, -70, 60), (0, -35, 55)):
            cv.ellipse(*R(dx, dy), r * s, r * .8 * s, fill=col or (60, 130, 56), outline=INK, w=3, wob=0)
        for i in range(n):
            cv.ellipse(*R(-60 + (i * 41) % 120, -100 + (i * 29) % 70), 9 * s, 9 * s, fill=(210, 36, 44), outline=INK, w=2, wob=0)
    elif kind == "basket":
        cv.poly([R(-50, -46), R(50, -46), R(40, 0), R(-40, 0)], fill=col or (186, 132, 70), outline=INK, w=3.5, wob=0)
        for k in range(3):
            cv.line([R(-46 + k * 4, -32 + k * 14), R(46 - k * 4, -32 + k * 14)], 2, (130, 90, 50), wob=0)
        for i in range(n):
            cv.ellipse(*R(-36 + i * 72 / max(1, n - 1), -50 - (i % 2) * 8), 9 * s, 9 * s, fill=(210, 36, 44), outline=INK, w=2, wob=0)
    elif kind == "book":
        cv.poly([R(-34, -60), R(34, -60), R(34, 0), R(-34, 0)], fill=col or (60, 90, 170), outline=INK, w=3.5, wob=0)
        cv.line([R(-26, -60), R(-26, 0)], 3, INK, wob=0)
    elif kind == "phone":
        cv.poly([R(-20, -76), R(20, -76), R(20, 0), R(-20, 0)], fill=(40, 40, 46), outline=INK, w=3, wob=0)
        cv.poly([R(-15, -68), R(15, -68), R(15, -8), R(-15, -8)], fill=col or (120, 200, 255), wob=0)
    elif kind == "moneybag":
        cv.ellipse(*R(0, -40), 44 * s, 40 * s, fill=col or (200, 170, 90), outline=INK, w=3.5, wob=0)
        cv.poly([R(-14, -86), R(14, -86), R(8, -74), R(-8, -74)], fill=col or (200, 170, 90), outline=INK, w=3, wob=0)
        FX.screen_text(cv, "$", *R(0, -38), 40 * s, (60, 120, 40), (200, 170, 90), 0)
    elif kind == "coin":
        cv.ellipse(*R(0, -18), 18 * s, 18 * s, fill=col or (250, 200, 50), outline=INK, w=3, wob=0)
    elif kind == "sign":
        cv.line([R(0, 0), R(0, -150)], 8 * s, (110, 80, 50), wob=0)
        cv.poly([R(-80, -210), R(80, -210), R(80, -130), R(-80, -130)], fill=col or (230, 200, 150), outline=INK, w=4, wob=0)
        if label_:
            FX.screen_text(cv, label_, *R(0, -170), 26 * s, (40, 30, 20), (230, 200, 150), 0)
    elif kind == "rock":
        cv.poly([R(-60, 0), R(-50, -46), R(-6, -66), R(44, -50), R(62, 0)], fill=col or (150, 146, 140), outline=INK, w=4, wob=0)
    elif kind == "box":
        cv.poly([R(-50, -90), R(50, -90), R(50, 0), R(-50, 0)], fill=col or (190, 140, 84), outline=INK, w=4, wob=0)
        cv.line([R(-50, -60), R(50, -60)], 3, (130, 90, 50), wob=0)
        if label_:
            FX.screen_text(cv, label_, *R(0, -32), 18 * s, (50, 30, 20), (190, 140, 84), 0)
    elif kind == "bottle":
        cv.poly([R(-18, -70), R(18, -70), R(18, 0), R(-18, 0)], fill=col or (80, 160, 90), outline=INK, w=3, wob=0)
        cv.poly([R(-7, -96), R(7, -96), R(7, -70), R(-7, -70)], fill=col or (80, 160, 90), outline=INK, w=3, wob=0)
    elif kind == "bowl":
        cv.poly([R(-50, -36), R(50, -36), R(30, 0), R(-30, 0)], fill=col or (230, 230, 225), outline=INK, w=3.5, wob=0)
    elif kind in ("berry", "apple"):
        r = 10 if kind == "berry" else 22
        cv.ellipse(*R(0, -r), r * s, r * s, fill=col or (210, 36, 44), outline=INK, w=2.5, wob=0)
        if kind == "apple":
            cv.line([R(0, -2 * r), R(4, -2 * r - 12)], 3, (90, 60, 30), wob=0)
    elif kind == "bomb":
        cv.ellipse(*R(0, -34), 34 * s, 34 * s, fill=col or (40, 40, 46), outline=INK, w=3, wob=0)
        cv.line([R(18, -62), R(30, -80)], 4, (90, 70, 50), wob=0)
    elif kind == "lightbulb":
        cv.ellipse(*R(0, -50), 28 * s, 30 * s, fill=col or (255, 236, 120), outline=INK, w=3, wob=0)
        cv.poly([R(-14, -22), R(14, -22), R(12, 0), R(-12, 0)], fill=(160, 160, 170), outline=INK, w=3, wob=0)
    elif kind == "scroll":
        cv.poly([R(-50, -60), R(50, -60), R(50, 0), R(-50, 0)], fill=col or (240, 220, 170), outline=INK, w=3, wob=0)
        for e in (-1, 1):
            cv.ellipse(*R(e * 52, -30), 8 * s, 34 * s, fill=(220, 196, 140), outline=INK, w=3, wob=0)
    elif kind == "sword":
        cv.line([R(0, 0), R(0, -120)], 8 * s, INK, wob=0)
        cv.line([R(0, -24), R(0, -120)], 5 * s, col or (210, 214, 222), wob=0)
        cv.line([R(-18, -24), R(18, -24)], 7 * s, (150, 110, 50), wob=0)
    elif kind == "letter":
        cv.poly([R(-40, -54), R(40, -54), R(40, 0), R(-40, 0)], fill=col or (250, 246, 236), outline=INK, w=3, wob=0)
        cv.line([R(-40, -54), R(0, -26), R(40, -54)], 2.5, INK, wob=0)


class prop(Ev):
    """an object. kind: cup mug bush basket book phone moneybag coin sign rock box bottle bowl berry bomb lightbulb scroll sword apple letter.
    (x, y) = bottom-centre. t = appears (pops in), until = disappears. fly=[(time, (x, y), arc_height), ...] moves it (throws, drops).
    spin = degrees per second while flying. n = berries count (bush/basket). label = text on sign/box. layer back|front
    PHYSICS: throw=(time, vx, vy) px/s (vy < 0 = up; (time, 0, 0) = just drop it) with real gravity, bounces and rolling:
      ground=y of the floor (default: start y), bounce=.45 (0 = dead, .8 = rubber), spin=deg/s while tumbling. Each landing thuds."""
    times = ("t", "until")

    def __init__(self, kind, x, y, t=None, until=None, s=1.0, fly=None, spin=0, rot=0, col=None, n=6, label=None, layer="front", pop_in=True,
                 throw=None, ground=None, bounce=.45):
        self.kind, self.x, self.y, self.t, self.until, self.s, self.fly, self.spin, self.rot = kind, x, y, t, until, s, fly, spin, rot
        self.col, self.n, self.label, self.layer, self.pop_in = col, n, label, layer, pop_in
        self.throw, self.ground, self.bounce = throw, ground, bounce

    def resolve(self, T, where):
        Ev.resolve(self, T, where)
        if self.kind not in PROPS:
            T.errors.append("%s: unknown prop '%s' (have: %s)" % (where, self.kind, " ".join(PROPS)))
        if self.layer not in ("back", "front"):
            T.errors.append("%s: prop layer must be back or front" % where)
        self._pos = _track(T, where, self.x, self.y, self.fly)
        self._f0 = T(self.fly[0][0], where) if self.fly else None
        self._B = None
        if self.throw:
            tt, vx, vy = self.throw
            self._B = MO.Ballistic(T(tt, where), self.x, self.y, vx, vy, self.ground, self.bounce, spin=self.spin,
                                   roll=self.kind in MO.ROUND, radius=26 * self.s)

    def _draw(self, cv, t):
        if self.t is not None and t < self.t:
            return
        if self.until is not None and t >= self.until:
            return
        k = pop(t, self.t, .3) if (self.t is not None and self.pop_in) else 1
        x, y = self._pos(t)
        r = self.rot + (self.spin * max(0, t - self._f0) if self._f0 is not None else 0)
        if self._B:
            x, y, rb = self._B.pos(t)
            r = self.rot + rb
        draw_prop(cv, self.kind, x, y, self.s * k, t, r, self.col, self.n, self.label)

    def back(self, cv, t):
        if self.layer == "back": self._draw(cv, t)

    def front(self, cv, t):
        if self.layer == "front": self._draw(cv, t)

    def sounds(self):
        s = [(self.t, SX.pop_(700), .5)] if (self.t is not None and self.pop_in and self.t > .05) else []
        if self.fly:
            s.append((self._f0, SX.whoosh(.4, 2000), .45))
        if self._B:
            if self.throw[1] or self.throw[2]:
                s.append((self._B.t0, SX.whoosh(.4, 2000), .4))
            s += [(ti, SX.thud(200 + 40 * (self.kind in ("rock", "box")), .18), min(.8, v / 1400.0)) for ti, v in self._B.impacts if v > 160]
        return s


class pile(Ev):
    """n copies of a prop appear one by one (every `every` s from t), stacked in rows of `cols`"""
    times = ("t",)

    def __init__(self, kind, x, y, n, t=0, every=.25, cols=3, dx=70, dy=56, s=1.0, col=None):
        self.kind, self.x, self.y, self.n, self.t, self.every, self.cols, self.dx, self.dy, self.s, self.col = kind, x, y, n, t, every, cols, dx, dy, s, col

    def front(self, cv, t):
        for i in range(self.n):
            ti = self.t + i * self.every
            if t >= ti:
                draw_prop(cv, self.kind, self.x + (i % self.cols) * self.dx, self.y - (i // self.cols) * self.dy,
                          self.s * pop(t, ti, .2), t, 0, self.col, steam=False)

    def sounds(self):
        return [(self.t + i * self.every, SX.pop_(600 + 60 * i), .4) for i in range(self.n)]


# ================================================================ map / route
class route(Ev):
    """travel map: a paper panel (box = x0,y0,x1,y1) with a dashed line growing through stops between t0 and t1.
    stops = [(x, y, "Name"), ...] in screen coords. Each stop pops with a whoosh. Keep the panel above y 1040."""
    times = ("t0", "t1", "until")

    def __init__(self, t0, t1, stops, box=(70, 170, 650, 760), until=None, col=(200, 40, 40), title=None):
        self.t0, self.t1, self.stops, self.box, self.until, self.col, self.title = t0, t1, stops, box, until, col, title

    def _times(self):
        n = len(self.stops)
        return [self.t0 + (self.t1 - self.t0) * i / max(1, n - 1) for i in range(n)]

    def top(self, cv, t):
        if t < self.t0 - .3 or (self.until is not None and t > self.until + .2):
            return
        k = pop(t, self.t0 - .3, .3)
        if self.until is not None and t > self.until:
            k *= clamp(1 - (t - self.until) / .2)
        if k < .02:
            return
        x0, y0, x1, y1 = self.box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        S = lambda p: (cx + (p[0] - cx) * k, cy + (p[1] - cy) * k)
        pts = [S((x0, y0)), S((x1, y0)), S((x1, y1)), S((x0, y1))]
        _screen_poly(cv, pts, (238, 222, 180), INK, 5)
        if self.title:
            cv.text(self.title, cx, y0 + 40 * k, 40 * k, fill=(90, 60, 30), stroke=(238, 222, 180), sw=0)
        ts = self._times()
        P = [S((x, y)) for (x, y, _) in self.stops]
        prog = clamp((t - self.t0) / max(.01, self.t1 - self.t0))
        tot = (len(P) - 1) * prog
        for i in range(len(P) - 1):
            seg = clamp(tot - i)
            if seg <= 0:
                break
            ax, ay = P[i]
            bx, by = P[i + 1]
            n = 14
            for j in range(int(n * seg)):
                if j % 2 == 0:
                    a, b = j / n, min(seg, (j + 1) / n)
                    _screen_line(cv, [(lerp(ax, bx, a), lerp(ay, by, a) - math.sin(math.pi * a) * 40),
                                      (lerp(ax, bx, b), lerp(ay, by, b) - math.sin(math.pi * b) * 40)], 6, self.col)
        for i, ((x, y), (_, _, name), ti) in enumerate(zip(P, self.stops, ts)):
            kk = pop(t, ti, .3)
            if kk > .02:
                _screen_dot(cv, x, y, 13 * kk, self.col)
                cv.text(name, x, y - 38, 34 * kk, fill=(255, 255, 255), stroke=INK, sw=6)

    def sounds(self):
        return [(ti, SX.whoosh(.35, 2200), .4) for ti in self._times()] + [(ti + .05, SX.pop_(800), .4) for ti in self._times()]


def _screen_poly(cv, pts, fill, outline, w):
    cv.d.polygon([(x * SS, y * SS) for x, y in pts], fill=fill, outline=outline, width=int(w * SS))


def _screen_line(cv, pts, w, col):
    cv.d.line([(x * SS, y * SS) for x, y in pts], fill=col, width=int(w * SS))


def _screen_dot(cv, x, y, r, col):
    cv.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=col, outline=INK, width=int(3 * SS))


from kit_desk import *   # noqa: E402,F401,F403  (laptop phone planner timer sign_card desk_lamp floaters)
