# -*- coding: utf-8 -*-
"""Motion + physics for stickguy characters and props. EVERY function is a pure function of time
(frames are rendered out of order in a pool): no random, no saved state.

  spring(s)              0 -> 1 with a small overshoot (s = seconds since start)
  blend_pose(...)        smooth switch between two poses (arms overshoot, IK hands blend in/out)
  jump_state(...)        crouch -> stretch -> hang -> land squash, parabolic arc
  walk_state(...)        speed ramps up/down, stride locked to distance (no foot sliding), leans into it
  hit_state(...)         bonk / knock / flatten reactions with real gravity, bounce and slide
  Ballistic              thrown / dropped prop: gravity, bounces, rolling
"""
import math
from lib import clamp, lerp, ease, mix_pose, pose, walk_cycle, run_cycle

G = 2400.0            # px / s^2 (characters are ~520 px tall, so this is a snappy cartoon gravity)


def spring(s, damp=7.0, freq=11.0):
    """0 at s<=0, overshoots ~13%, settles at 1 after ~0.7 s"""
    if s <= 0:
        return 0.0
    return 1.0 - math.exp(-damp * s) * math.cos(freq * s)


# ------------------------------------------------------------------ 1. pose blending
BLEND = .6          # seconds a pose switch is animated


def blend_pose(prev, cur, dt):
    """prev/cur = (P, hands|None); dt = seconds since the switch. -> (P, hands|None)"""
    (P0, H0), (P1, H1) = prev, cur
    if dt >= BLEND:
        return P1, H1
    P = mix_pose(P0, P1, spring(dt))
    k = ease(dt / .3)
    hands, ikw = {}, {}
    for sd in (-1, 1):
        a = H0.get(sd) if H0 else None
        b = H1.get(sd) if H1 else None
        if a and b:
            hands[sd], ikw[sd] = (lerp(a[0], b[0], k), lerp(a[1], b[1], k)), 1.0
        elif b:
            hands[sd], ikw[sd] = b, k
        elif a:
            hands[sd], ikw[sd] = a, 1 - k
    P["ikw"] = ikw
    return P, (hands or None)


# ------------------------------------------------------------------ 2. jumps
CROUCH, LAND = .16, .30


def jump_window(tj, dur=.5):
    return tj - CROUCH, tj + dur + LAND


def jump_state(t, tj, hj, dur=.5):
    """-> None (not jumping) or dict(lift, sx, sy, air=0..1, land=time of touchdown|None).
    lift in px (>=0, up). Takeoff happens AT tj (the crouch is the 0.16 s before it)."""
    t0 = tj - CROUCH
    land = tj + dur
    if t < t0 or t > land + LAND:
        return None
    if t < tj:                                              # anticipation: sink down, arms swing back
        d = ease((t - t0) / CROUCH)
        sy = 1 - .17 * d
        return dict(lift=0.0, sx=1 / math.sqrt(sy), sy=sy, air=0.0, back=d)
    if t <= land:                                           # flight: parabola, stretch at takeoff, tuck at the top
        d = (t - tj) / dur
        lift = hj * 4 * d * (1 - d)
        sy = 1 + .14 * max(0.0, 1 - d * 3.5) + .05 * max(0.0, (d - .8) / .2)
        return dict(lift=lift, sx=1 / math.sqrt(sy), sy=sy, air=min(1.0, d * 8, (1 - d) * 8), back=0.0)
    u = t - land                                            # landing: squash and wobble back
    a = math.exp(-9 * u) * math.cos(15 * u)
    sy = 1 - .24 * a
    return dict(lift=0.0, sx=1 / math.sqrt(sy), sy=sy, air=0.0, back=0.0)


JUMP_AIR = dict(armL=(135, 25), armR=(135, 25), legL=(14, 26), legR=(14, 26))
JUMP_BACK = dict(armL=(-25, 10), armR=(-25, 10))


def jump_pose(P, js):
    """apply the jump's arm/leg shapes on top of pose P"""
    if js["air"] > 0:
        Q = dict(P)
        for k, v in JUMP_AIR.items():
            Q[k] = tuple(lerp(a, b, ease(js["air"])) for a, b in zip(P[k], v))
        return Q
    if js["back"] > 0:
        Q = dict(P)
        for k, v in JUMP_BACK.items():
            Q[k] = tuple(lerp(a, b, js["back"]) for a, b in zip(P[k], v))
        return Q
    return P


# ------------------------------------------------------------------ 3. walking / running
class Walk:
    """one walk from (t0, x0) to (t1, x1). Trapezoid speed: eases in, cruises, eases out.
    The stride follows the DISTANCE walked, so feet never slide and the step rate follows the speed."""

    def __init__(self, t0, x0, t1, x1, h, run=False):
        self.t0, self.x0, self.t1, self.x1, self.h, self.run = t0, x0, t1, x1, h, run
        self.T = max(1e-3, t1 - t0)
        self.D = abs(x1 - x0)
        self.sign = 1 if x1 >= x0 else -1
        self.a = min(.45 if run else .35, self.T * .3)
        self.vmax = self.D / max(1e-3, self.T - self.a)
        self.stride = (.78 if run else .46) * h          # distance of one full leg cycle (two steps)

    def s(self, t):
        """distance walked at time t"""
        u = clamp(t - self.t0, 0, self.T)
        a, v = self.a, self.vmax
        if u < a:
            return v * u * u / (2 * a)
        if u < self.T - a:
            return v * a / 2 + v * (u - a)
        r = self.T - u
        return self.D - v * r * r / (2 * a)

    def v(self, t):
        u = t - self.t0
        if u <= 0 or u >= self.T:
            return 0.0
        a = self.a
        return self.vmax * min(1.0, u / a, (self.T - u) / a)

    def acc(self, t):
        u = t - self.t0
        if u <= 0 or u >= self.T:
            return 0.0
        return 1.0 if u < self.a else (-1.0 if u > self.T - self.a else 0.0)

    def x(self, t):
        return self.x0 + self.sign * self.s(t)

    def moving(self, t):
        return self.t0 < t < self.t1

    def pose(self, t, rest):
        """-> P (walk cycle blended with `rest` by speed, leaning into the movement)"""
        ph = self.s(t) * 2 * math.pi / self.stride
        vn = self.v(t) / self.vmax if self.vmax else 0.0
        m = ease(vn * 2.5)
        cyc = run_cycle(ph, 1.0) if self.run else walk_cycle(ph, 1.0)
        P = mix_pose(rest, pose(**cyc), m)
        base = 9.0 if self.run else 3.0
        P["lean"] = self.sign * (base * vn + (5.0 if self.run else 3.0) * self.acc(t) * (.4 + .6 * vn))
        return P


# ------------------------------------------------------------------ 5. hit reactions
HIT_KINDS = ("bonk", "knock", "flatten")


def _slide(u, v0, k=5.0):
    """distance slid in u seconds with exponential friction"""
    return v0 * (1 - math.exp(-k * u)) / k


class Hit:
    """one reaction. kind: bonk (head hit, hop back + dizzy) | knock (launched, tumbles, lies) | flatten (pancake, pops back)
    direction d = +1 knocked to the right, -1 to the left. force scales speed. get_up = time to stand up again (knock)."""

    def __init__(self, th, kind="knock", d=1, force=1.0, get_up=None, h=520):
        self.th, self.kind, self.d, self.f, self.get_up, self.h = th, kind, d, force, get_up, h
        f = force
        # knock flight: up speed vy, sideways vx; lands, bounces once (e=.32), then slides and rests
        self.vx, self.vy = d * 430 * f, 640 * f
        self.t1 = 2 * self.vy / G                                  # first touchdown (s after hit)
        self.vy2 = self.vy * .32
        self.t2 = self.t1 + 2 * self.vy2 / G                       # second touchdown
        self.x_land1 = self.vx * self.t1
        self.vs = self.vx * .55                                    # slide speed after the bounce
        self.rest = self.t2 + .5                                   # fully down (for the get-up / mood)

    def end(self):
        if self.kind == "knock":
            return (self.get_up + .7) if self.get_up is not None else 1e9
        return self.th + (1.3 if self.kind == "flatten" else 1.2)

    def sounds(self):
        th, f = self.th, self.f
        if self.kind == "knock":
            return [(th, "bonk", .8), (th + self.t1, "thud", .9 * min(1, f)), (th + self.t2, "thud", .5 * min(1, f))]
        if self.kind == "flatten":
            return [(th, "thud", 1.0), (th + .62, "boing", .5)]
        return [(th, "bonk", .9)]

    def shake(self, t):
        u = t - self.th
        if u < 0:
            return 0.0
        a = 11 * self.f * math.exp(-13 * u) if u < .5 else 0.0
        if self.kind == "knock":
            for tl in (self.t1, self.t2):
                v = u - tl
                if 0 <= v < .4:
                    a += 7 * self.f * math.exp(-14 * v) * (1 if tl == self.t1 else .5)
        return a

    def state(self, t):
        """-> None (inactive) or dict(dx, lift, ang, sx, sy, mood, stars, impact_age)
        dx = sideways offset px, lift = px above ground (centre of mass), ang = body rotation deg (clockwise), squash sx, sy"""
        u = t - self.th
        if u < -.001 or t > self.end():
            return None
        out = dict(dx=0.0, lift=0.0, ang=0.0, sx=1.0, sy=1.0, mood=None, stars=False, age=u)
        if self.kind == "bonk":
            if u < .09:                                       # squished flat from the top
                sy = 1 - .26 * ease(u / .09)
            else:
                sy = 1 - .26 * math.exp(-8 * (u - .09)) * math.cos(16 * (u - .09))
            out.update(sy=sy, sx=1 / math.sqrt(sy), dx=-self.d * (1 - math.exp(-9 * u)) * 46 * self.f,
                       lift=max(0.0, math.sin(clamp(u / .35) * math.pi)) * 26, mood="dizzy", stars=(.2 < u < 1.2))
            out["ang"] = -self.d * 7 * math.exp(-5 * u) * math.sin(14 * u)
            return out
        if self.kind == "flatten":
            if u < .06:
                sy = 1 - .82 * ease(u / .06)
            elif u < .62:
                sy = .18
            else:
                sy = .18 + .82 * spring(u - .62, 6.5, 12)
            out.update(sy=sy, sx=min(2.4, 1 / math.sqrt(max(sy, .1))), mood="ko" if u < .62 else "dizzy", stars=(u > 1.0))
            return out
        # knock
        if u < self.t1:
            dx, lift = self.vx * u, self.vy * u - .5 * G * u * u
        elif u < self.t2:
            v = u - self.t1
            dx, lift = self.x_land1 + self.vx * .6 * v, self.vy2 * v - .5 * G * v * v
        else:
            v = u - self.t2
            dx, lift = self.x_land1 + self.vx * .6 * (self.t2 - self.t1) + _slide(v, self.vs), 0.0
        lying = ease((u - .02) / (self.t1 + .1))                 # rotates onto its back while flying
        ang = self.d * (95 * lying + 20 * math.sin(clamp(u / self.t1) * math.pi))
        sy = sx = 1.0
        if self.t1 < u < self.t1 + .2:                            # touchdown squash
            sy = 1 - .12 * math.sin((u - self.t1) / .2 * math.pi)
            sx = 1 / math.sqrt(sy)
        mood = "pain" if u < self.t1 else "ko"
        if self.get_up is not None and t > self.get_up:           # stand up: rotate back, small hop, dizzy
            r = (t - self.get_up) / .7
            ang = self.d * 95 * (1 - ease(r))
            mood = "dizzy"
            out["stars"] = r > .7
        out.update(dx=dx, lift=lift, ang=ang, sx=sx, sy=sy, mood=mood)
        return out

    def cm_height(self, ang):
        """height of the body's centre above the ground for rotation ang (0 = standing, 95 = lying)"""
        a = math.radians(min(abs(ang), 95))
        return .40 * self.h * math.cos(a) + .075 * self.h * math.sin(a)


# ------------------------------------------------------------------ 4. prop physics
ROUND = ("apple", "coin", "bomb", "berry", "rock", "lightbulb")


class Ballistic:
    """object thrown/dropped at t0 with velocity (vx, vy) px/s (screen axes: vy < 0 is up).
    ground = y of the floor (default: start y). Bounces with `bounce`, then rolls (round things) or settles flat.
    pos(t) -> (x, y, rot_deg); impacts = [(time, speed)] for sound."""

    def __init__(self, t0, x, y, vx, vy, ground=None, bounce=.45, g=G * .9, spin=0.0, roll=True, radius=24):
        self.t0, self.x0, self.y0, self.vx0 = t0, x, y, vx
        self.floor = y if ground is None else ground
        self.g, self.e, self.spin, self.roll, self.r = g, bounce, spin, roll, radius
        h0 = max(0.0, self.floor - y)                          # start height above the floor
        vy_up = -vy
        segs, impacts = [], []                                  # (t_start, dur, x_start, vx, lift0, vy_up)
        tt, xx, vv = 0.0, 0.0, vx
        for _ in range(7):
            disc = vy_up * vy_up + 2 * self.g * h0
            tf = (vy_up + math.sqrt(disc)) / self.g
            segs.append((tt, tf, xx, vv, h0, vy_up))
            vimp = math.sqrt(disc)
            impacts.append((t0 + tt + tf, vimp))
            tt, xx = tt + tf, xx + vv * tf
            vy_up = vimp * self.e
            vv *= .8
            h0 = 0.0
            if vy_up < 70:
                break
        self.segs, self.impacts = segs, impacts
        self.t_rest, self.x_rest, self.v_roll = tt, xx, vv
        self.krl = 2.4 if roll else 9.0

    def pos(self, t):
        u = t - self.t0
        if u <= 0:
            return self.x0, self.y0, 0.0
        for (ts, tf, xs, vv, h0, vy) in self.segs:
            if u < ts + tf:
                v = u - ts
                lift = h0 + vy * v - .5 * self.g * v * v
                return self.x0 + xs + vv * v, self.floor - max(0.0, lift), self._rot(u)
        v = u - self.t_rest
        return self.x0 + self.x_rest + _slide(v, self.v_roll, self.krl), self.floor, self._rot(u)

    def _rot(self, u):
        t1 = self.segs[0][0] + self.segs[0][1]
        if u < t1:
            return self.spin * u
        r_land = self.spin * t1
        if self.roll and self.vx0:                              # round: rolls, angle follows distance
            return r_land + math.degrees((self._dist(u) - self._dist(t1)) / self.r)
        w = ((r_land + 180) % 360) - 180                        # flat things settle onto the nearest side
        return w * math.exp(-5 * (u - t1))

    def _dist(self, u):
        for (ts, tf, xs, vv, h0, vy) in self.segs:
            if u < ts + tf:
                return xs + vv * (u - ts)
        return self.x_rest + _slide(u - self.t_rest, self.v_roll, self.krl)
