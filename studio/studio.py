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
from stickguy import MOODS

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
def _pose(name, x, gy, h, t, arg=None):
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
        P, hd = pose(), {1: (x + .057 * h, gy - .875 * h)}
    elif name == "shrug":
        P = pose(armL=(70, -60), armR=(70, -60))
    elif name == "wave":
        P = pose(armR=(150 + 15 * math.sin(t * 10), 25))
    elif name == "think":
        P, hd = pose(), {1: (x + .06 * h, gy - .74 * h)}
    elif name == "hold":                      # arg = (x, y) world point for the right hand
        P, hd = pose(armL=(20, 20)), {1: tuple(arg(t) if callable(arg) else arg)}
    else:
        raise StoryError("unknown pose '%s'" % name)
    return P, hd


POSES = "idle cheer point_up point thumbsup ears panic brace facepalm shrug wave think hold".split()


# ================================================================ story building blocks (used by story files)
class Guy:
    def __init__(self, who, x, moods="smug", poses=(), jumps=(), flip=1, walk=None, soot=None, hat_off=None, look=None,
                 h=HC, seed=None, run=False, outfit=None):
        self.who, self.x, self.moods, self.poses, self.jumps = who, x, moods, list(poses), list(jumps)
        self.flip, self.walk, self.soot, self.hat_off, self.look, self.h, self.run = flip, walk, soot, hat_off, look, h, run
        self.seed, self.outfit = seed, outfit

    def resolve(self, T, errs, where):
        w = "%s %s" % (where, self.who)
        if self.who not in CAST:
            errs.append("%s: unknown character '%s' (have: %s)" % (where, self.who, ", ".join(sorted(CAST))))
        seq = [(0.0, self.moods)] if isinstance(self.moods, str) else [(T(a, w), m) for a, m in self.moods]
        for _, m in seq:
            if m not in MOODS:
                errs.append("%s: unknown mood '%s'" % (w, m))
        self._seq = seq
        self._poses = []
        for p in self.poses:
            tm, name = p[0], p[1]
            if name not in POSES:
                errs.append("%s: unknown pose '%s' (have: %s)" % (w, name, " ".join(POSES)))
            self._poses.append((T(tm, w), name, p[2] if len(p) > 2 else None))
        self._jumps = [(T(j[0], w), j[1]) if isinstance(j, tuple) else (T(j, w), 90) for j in self.jumps]
        self._walk = [(T(a, w), x) for a, x in self.walk] if self.walk else None
        self._soot = T(self.soot, w)
        self._hat = T(self.hat_off, w)
        self._x_of = self.x

    def draw(self, cv, t, idx):
        x, flip, P, hd, moving = self.x, self.flip, None, None, False
        if self._walk:
            (t0, x0), (t1, x1) = self._walk[0], self._walk[-1]
            k = clamp((t - t0) / max(1e-6, t1 - t0))
            x = lerp(x0, x1, k)
            moving = 0 < k < 1
            if moving:
                flip = 1 if x1 >= x0 else -1
                cyc = run_cycle(t, 9.8) if self.run else walk_cycle(t, 7.0)
                P = pose(**cyc, lean=(8 if self.run else 3) * flip)
        if P is None:
            name, arg = "idle", None
            for (tm, nm, a) in self._poses:
                if t >= tm:
                    name, arg = nm, a
            P, hd = _pose(name, x, GY, self.h, t, arg)
        P = dict(P)
        P["bob"] = P.get("bob", 0) + sum(FX.jump(t, tj, .5, hj) for tj, hj in self._jumps)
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
        actor(cv, self.who, x, GY, t, self._seq, P, h=self.h, flip=flip, hands=hd, seed=self.seed if self.seed is not None else idx * 3 + 1,
              sway=0 if moving else 1, **kw)


def guy(who, x, moods="smug", **kw):
    """a character. moods = "happy" or [(time, mood), ...]; poses=[(time, name[, arg])]; jumps=[time or (time, height)];
    walk=[(time, x0), (time, x1)]; soot=time (burnt face); hat_off=time; flip=-1 faces left; look=(dx, dy)"""
    return Guy(who, x, moods, **kw)


class Ev:
    """one event. Subclasses override any of: back(cv,t) front(cv,t) bright(cv,t) top(cv,t) lights(t) shake(t) sounds() dips()"""
    times = ()          # names of time attributes to resolve

    def resolve(self, T, where):
        for a in self.times:
            setattr(self, a, T(getattr(self, a), "(%s)" % type(self).__name__.lower()))

    def back(self, cv, t): pass
    def front(self, cv, t): pass
    def bright(self, cv, t): pass
    def top(self, cv, t): pass
    def lights(self, t): return []
    def shake(self, t): return 0.0
    def sounds(self): return []      # [(local time, array, gain)]
    def dips(self): return []        # local times where the music dips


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
        if not callable(getattr(SX, self.name, None)):
            T.errors.append("%s: unknown sound '%s'" % (where, self.name))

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
    def __init__(self, line, bg, cast=(), events=(), zoom=1.25, camx=360, amb=1.0, night=False, tail=.6, fg=True):
        self.line, self.bg, self.cast, self.events = line, bg, list(cast), list(events)
        self.zoom, self.camx, self.amb, self.night, self.tail, self.fg = zoom, camx, amb, night, tail, fg


def shot(line, bg, cast=(), events=(), **kw):
    """one narration line = one shot. zoom = 1.25 or [(time, zoom), ...]; camx = x or [(time, x)];
    amb < 1 darkens (night=True gives blue night tint); tail = extra seconds after the last word"""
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
        self.voice = getattr(m, "VOICE", "en-US-GuyNeural")
        self.errors = []
        self.ready = False
        tj = os.path.join(self.build, "timing.json")
        if os.path.exists(tj):
            self._load_timing(json.load(open(tj, encoding="utf-8")))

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
            if s.bg and not os.path.exists(os.path.join(ROOT, "assets", "backgrounds", s.bg + ".png")):
                errs.append("%s: background '%s' not found in assets/backgrounds" % (where, s.bg))
            s._fg = s.fg and os.path.exists(os.path.join(ROOT, "assets", "backgrounds", s.bg + "_fg.png"))
            s._zoom = [(T(a, where + " zoom"), z) for a, z in s.zoom] if isinstance(s.zoom, (list, tuple)) else [(0, s.zoom)]
            s._camx = [(T(a, where + " camx"), x) for a, x in s.camx] if isinstance(s.camx, (list, tuple)) else [(0, s.camx)]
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
        self.ready = True

    # ------------------------------------------------ picture
    def draw_shot(self, i, cv, t):
        s = self.shots[i]
        evs = s.events
        shk = sum(e.shake(t) for e in evs)
        z = key(s._zoom, t) if len(s._zoom) > 1 else s._zoom[0][1]
        x = key(s._camx, t) if len(s._camx) > 1 else s._camx[0][1]
        cv.cam(x, GY - (1000 - 640) / z, z, shake=shk)
        if s.bg:
            bg(cv, s.bg)
        for e in evs: e.back(cv, t)
        for k, g in enumerate(s.cast): g.draw(cv, t, k + i * 5)
        for e in evs: e.front(cv, t)
        lights = [l for e in evs for l in e.lights(t)]
        if s.amb < .999 or any(l[3] > 0 for l in lights):
            FX.lighting(cv, s.amb, lights, NIGHT_TINT if s.night else DAY_TINT)
        for e in evs: e.bright(cv, t)
        if s._fg:
            fg(cv, s.bg, par=1.15)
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
