# -*- coding: utf-8 -*-
"""Stick guy (character look chosen 2026-12-06): big round white head, simple doodle face (black oval eyes, thin brows,
small smirk, hair strands), thin double-line stick limbs, outfit (t-shirt, cuffed shorts, sneakers). Fully code-drawn and
posable, drawn straight through the Cv camera (zoom/pan/shake work).

guy(cv, x, gy, h, t, mood="smug", P=None, char="tika", flip=1, pockets=(0,0), **face_overrides)
  x, gy  : feet centre / ground line (world px);  h : height from head top to ground (world px)
  P      : lib.pose(...) dict (armL/armR/legL/legR (deg from straight down, bend), bob, lean, tilt, shake)
  pockets: (left, right) 1 = that hand in the shorts pocket (arm angles ignored)
  hands  : optional dict side(-1/1) -> world target point for that hand (2-bone IK), e.g. to hold a leash
Face: moods in MOODS; any face key can be overridden per frame (lid, look, browL, browR, mouth, eye, sweat, tear, blush)."""
import math
from lib import INK, rot, clamp, lerp, pose as _pose

WHITE = (252, 252, 250)
HSHADE = (229, 230, 234)

OUTFITS = {
    "tika":  dict(shirt=(34, 34, 37), fold=(84, 84, 90), shorts=(78, 122, 174), cuff=(98, 144, 196), seam=(46, 80, 126),
                  shoe=WHITE, sole=(212, 214, 220), hair="strands", hat=None, beard=False),
    "bro":   dict(shirt=(226, 76, 62), fold=(172, 48, 42), shorts=(72, 74, 84), cuff=(94, 96, 108), seam=(40, 42, 50),
                  shoe=WHITE, sole=(212, 214, 220), hair=None, hat="cap", beard=False),
    "monk":  dict(shirt=(232, 132, 40), fold=(190, 96, 26), shorts=(226, 120, 34), cuff=(200, 100, 28), seam=(160, 80, 20),
                  shoe=(120, 84, 56), sole=(80, 56, 38), hair=None, hat=None, beard=False),
    "alchemist": dict(shirt=(60, 70, 120), fold=(40, 48, 90), shorts=(52, 58, 96), cuff=(70, 78, 120), seam=(30, 34, 60),
                  shoe=(50, 44, 40), sole=(30, 26, 24), hair=None, hat="scholar", beard=True),
    "elder": dict(shirt=(126, 100, 72), fold=(90, 70, 50), shorts=(92, 90, 86), cuff=(112, 110, 106), seam=(60, 58, 56),
                  shoe=(96, 64, 42), sole=(62, 42, 30), hair=None, hat=None, beard=True),
    "pharaoh": dict(shirt=(244, 240, 226), fold=(206, 196, 172), shorts=(244, 238, 214), cuff=(232, 182, 58), seam=(180, 160, 120),
                  shoe=(170, 118, 60), sole=(120, 80, 40), hair=None, hat="nemes", beard="pharaoh", collar=True),
    "emperor": dict(shirt=(34, 32, 40), fold=(200, 160, 60), shorts=(34, 32, 40), cuff=(214, 170, 60), seam=(120, 100, 50),
                  shoe=(40, 36, 40), sole=(20, 18, 20), hair=None, hat="crown", beard=False, collar=False),
    "soldier": dict(shirt=(170, 60, 44), fold=(120, 40, 30), shorts=(84, 70, 60), cuff=(110, 92, 78), seam=(60, 50, 44),
                  shoe=(70, 54, 40), sole=(46, 36, 28), hair=None, hat="helmet", beard=False),
    "astronaut": dict(shirt=(240, 240, 244), fold=(200, 202, 210), shorts=(240, 240, 244), cuff=(220, 90, 60), seam=(190, 192, 200),
                  shoe=(236, 236, 240), sole=(180, 182, 190), hair="strands", hat="astro", beard=False),
    "raider": dict(shirt=(130, 96, 64), fold=(96, 68, 44), shorts=(84, 66, 50), cuff=(110, 88, 66), seam=(60, 46, 34),
                  shoe=(80, 56, 38), sole=(50, 36, 24), hair=None, hat="fur", beard=True),
}

FACE0 = dict(eye="oval", lid=1.0, squint=(1.0, 1.0), look=(0.0, 0.0), esz=1.0, pr=.34, browL=(0.0, 0.0, 0.0),
             browR=(0.0, 0.0, 0.0), mouth="smile", sweat=0, tear=0, cry=0, blush=0, bags=0, vein=0, gloom=0, soot=0)
# eye: oval (ref look: black ovals) | white (white eye + pupil; pr = pupil size, esz = eye size) | wince (> <) |
#      closed (^ ^) | down (u u, crying) | dash | x | spiral.   lid: 1 open .. 0 shut (heavy upper lid), squint per eye
# brow = (raise, tilt, arch): tilt > 0 inner end lower (angry), < 0 inner end higher (worried); raise < -5 hides it
# mouth: smirk smile grin open_smile tongue flat hmm frown wobble o ugh scream aaa wail grimace none
MOODS = {
    # calm / ref look (black oval eyes)
    "smug":       dict(look=(.25, 0), browL=(.7, -.5, .55), browR=(.0, .25, .1), mouth="smirk"),
    "happy":      dict(browL=(.25, -.1, .3), browR=(.25, -.1, .3), mouth="smile"),
    "joy":        dict(eye="closed", browL=(.4, -.1, .3), browR=(.4, -.1, .3), mouth="open_smile", blush=1),
    "proud":      dict(eye="closed", browL=(.3, .1, .2), browR=(.3, .1, .2), mouth="grin"),
    "deadpan":    dict(lid=.5, browL=(0, 0, 0), browR=(0, 0, 0), mouth="flat"),
    "unimpressed": dict(eye="white", lid=.45, pr=.42, look=(.5, 0), browL=(.05, .1, 0), browR=(.25, -.1, .1), mouth="hmm", bags=1),
    "think":      dict(look=(.4, -.7), browL=(.15, .2, .1), browR=(.6, -.3, .3), mouth="hmm"),
    "sly":        dict(lid=.55, look=(.6, 0), browL=(.1, .5, .2), browR=(.35, .1, .3), mouth="grin"),
    "suspicious": dict(squint=(.45, .9), look=(.6, 0), browL=(-.1, .6, 0), browR=(.45, -.1, .3), mouth="flat"),
    "excited":    dict(eye="white", esz=1.15, pr=.45, browL=(.6, -.2, .4), browR=(.6, -.2, .4), mouth="open_smile", blush=1),
    "embarrassed": dict(look=(-.6, .3), browL=(.35, -.6, .1), browR=(.35, -.6, .1), mouth="wobble", blush=1, sweat=1),
    "nervous":    dict(eye="white", pr=.3, look=(-.4, 0), browL=(.4, -.7, .1), browR=(.4, -.7, .1), mouth="grimace", sweat=2),
    # chaos (white eyes, big mouths: target-video acting)
    "shock":      dict(eye="white", esz=1.2, pr=.2, browL=(.85, -.2, .4), browR=(.85, -.2, .4), mouth="o"),
    "scream":     dict(eye="white", esz=1.3, pr=.16, browL=(1.0, -.5, .3), browR=(1.0, -.5, .3), mouth="scream", sweat=2),
    "panic":      dict(eye="white", esz=1.25, pr=.14, look=(-.3, -.2), browL=(.9, -.8, .1), browR=(.9, -.8, .1), mouth="aaa", sweat=3),
    "pain":       dict(eye="wince", browL=(-.05, .7, 0), browR=(-.05, .7, 0), mouth="grimace", sweat=1),
    "angry":      dict(lid=.8, browL=(-.2, 1.0, 0), browR=(-.2, 1.0, 0), mouth="grimace", vein=1),
    "furious":    dict(eye="white", pr=.18, lid=.8, browL=(-.25, 1.2, 0), browR=(-.25, 1.2, 0), mouth="aaa", vein=1),
    "dizzy":      dict(eye="spiral", browL=(.3, -.3, 0), browR=(.3, -.3, 0), mouth="ugh"),
    "ko":         dict(eye="x", browL=(.2, 0, 0), browR=(.2, 0, 0), mouth="ugh"),
    # low (heavy lids, bags: target-video "defeated" look)
    "tired":      dict(eye="white", lid=.42, pr=.4, look=(0, .3), browL=(.2, -.5, 0), browR=(.2, -.5, 0), mouth="ugh", bags=1),
    "defeated":   dict(eye="white", lid=.5, pr=.38, look=(-.2, .5), browL=(.35, -.9, 0), browR=(.35, -.9, 0), mouth="frown", bags=1, gloom=1),
    "sad":        dict(look=(0, .4), browL=(.35, -.85, 0), browR=(.35, -.85, 0), mouth="frown", tear=1),
    "cry":        dict(eye="down", browL=(.45, -.9, 0), browR=(.45, -.9, 0), mouth="wail", cry=1),
    "worried":    dict(look=(-.3, .1), browL=(.45, -.75, .1), browR=(.45, -.75, .1), mouth="wobble", sweat=1),
    "dots":       dict(eye="dash", browL=(-9, 0, 0), browR=(-9, 0, 0), mouth="none"),      # ref-2 minimal face
}


def face_of(mood):
    """full face dict for a mood name (guy() also accepts such a dict instead of a name)"""
    F = dict(FACE0)
    F.update(MOODS[mood])
    return F


def mix_face(a, b, k):
    """blend two face dicts: numbers/tuples interpolate, eye/mouth types switch halfway"""
    out = {}
    for n, v in a.items():
        w = b.get(n, v)
        if isinstance(v, tuple):
            out[n] = tuple(x + (y - x) * k for x, y in zip(v, w))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out[n] = v + (w - v) * k
        else:
            out[n] = w if k >= .5 else v
    if a["eye"] != b["eye"]:          # eye style change: quick blink through it
        out["lid"] = min(out["lid"], abs(k - .5) * 2)
    return out

# body proportions as fraction of h (head top -> ground)
LT, LS, SHOE = .17, .19, .05          # thigh, shin, ankle height above ground
TORSO, NECK, HR = .29, .03, .115      # hip->neck base, neck, head radius
LU, LF = .16, .155                   # upper arm, forearm
HIPW, SHW = .05, .1                   # leg spacing from centre, shirt half width


def _ik(a, b, l1, l2, bend):
    dx, dy = b[0] - a[0], b[1] - a[1]
    d = max(1e-6, min(math.hypot(dx, dy), (l1 + l2) * .999))
    base = math.atan2(dy, dx)
    k = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)
    ang = base + bend * math.acos(k)
    e = (a[0] + l1 * math.cos(ang), a[1] + l1 * math.sin(ang))
    f = math.atan2(b[1] - e[1], b[0] - e[0])
    return e, (e[0] + l2 * math.cos(f), e[1] + l2 * math.sin(f))


def _norm(v):
    l = math.hypot(*v) or 1.0
    return v[0] / l, v[1] / l


def guy(cv, x, gy, h, t, mood="smug", P=None, char="tika", flip=1, pockets=(0, 0), hands=None, blink=True, seed=0,
        shadow=True, outfit=None, **face_ov):
    s = float(h)
    P = P or _pose()
    O = dict(OUTFITS[char]); O.update(outfit or {})
    lw = .0058 * s
    lo, li = .019 * s, .0095 * s                     # limb outer / inner width
    shx = P.get("shake", 0) * math.sin(t * 60 + seed)
    shy = P.get("shake", 0) * math.cos(t * 47 + seed)

    # --- legs (hip-local, y down) -> pick hip height so the lowest ankle sits on the shoe
    legs = {}
    for sd, k in ((-1, "legL"), (1, "legR")):
        a1, a2 = P[k]
        hp = (sd * HIPW * s, 0.0)
        kn = (hp[0] + math.sin(math.radians(a1)) * sd * LT * s, math.cos(math.radians(a1)) * LT * s)
        a3 = a1 + a2
        an = (kn[0] + math.sin(math.radians(a3)) * sd * LS * s, kn[1] + math.cos(math.radians(a3)) * LS * s)
        legs[sd] = (hp, kn, an)
    hipx = x + shx
    hipy = gy - SHOE * s - max(legs[-1][2][1], legs[1][2][1]) + P.get("bob", 0) + shy
    lean = P.get("lean", 0.0)

    W_ = lambda p: (hipx + flip * p[0], hipy + p[1])               # hip-local -> world
    U_ = lambda p: W_(rot(p, lean))                                # upper body (leaned) -> world
    if shadow:
        lift = clamp(-P.get("bob", 0) / (.25 * s), 0, 1)
        cv.shadow(hipx, gy + .004 * s, .2 * s * (1 - .3 * lift), .026 * s, .3 * (1 - .5 * lift))

    def limb(pts):
        cv.line(pts, lo, INK, wob=0)
        cv.line(pts, li, WHITE, wob=0)

    # legs + shoes
    for sd in (-1, 1):
        hp, kn, an = legs[sd]
        limb([W_(hp), W_(kn), W_(an)])
        _shoe(cv, W_(an), sd * flip, s, lw, O)

    # hands-in-pocket / IK targets (computed now, arms drawn after shirt)
    arms = {}
    for sd, k in ((-1, "armL"), (1, "armR")):
        sp = (sd * .074 * s, -(TORSO - .05) * s)
        spw = rot(sp, lean)
        pk = pockets[0 if sd < 0 else 1]
        if pk:
            tgt = (sd * .066 * s, .06 * s)
            e, hd = _ik(spw, tgt, LU * s, LF * s, -sd)
        else:
            a1, a2 = P[k]
            e = (spw[0] + math.sin(math.radians(a1)) * sd * LU * s, spw[1] + math.cos(math.radians(a1)) * LU * s)
            a3 = a1 + a2
            hd = (e[0] + math.sin(math.radians(a3)) * sd * LF * s, e[1] + math.cos(math.radians(a3)) * LF * s)
            if hands and sd in hands:
                wx, wy = hands[sd]
                tgt = ((wx - hipx) * flip, wy - hipy)
                e2, hd2 = _ik(spw, tgt, LU * s, LF * s, -sd if tgt[1] > spw[1] else sd)
                w = P.get("ikw", {}).get(sd, 1.0)          # 1 = hand on its target, 0 = plain pose angles (used while blending)
                e = (lerp(e[0], e2[0], w), lerp(e[1], e2[1], w))
                hd = (lerp(hd[0], hd2[0], w), lerp(hd[1], hd2[1], w))
        arms[sd] = (spw, e, hd, pk)

    # shorts: one polygon, legs hang from it
    sh_pts = [(-.094 * s, -.035 * s), (.094 * s, -.035 * s)]
    cuffs, ends = [], {}
    for sd in (1, -1):
        hp, kn, an = legs[sd]
        dth = _norm((kn[0] - hp[0], kn[1] - hp[1]))
        dsh = _norm((an[0] - kn[0], an[1] - kn[1]))
        ext = .03 * s
        end = (kn[0] + dsh[0] * ext, kn[1] + dsh[1] * ext)
        hw = .058 * s
        nk = _norm((-(dth[1] + dsh[1]), dth[0] + dsh[0]))
        ne = (-dsh[1], dsh[0])
        if nk[0] * sd < 0: nk = (-nk[0], -nk[1])
        if ne[0] * sd < 0: ne = (-ne[0], -ne[1])
        ko, ki = (kn[0] + nk[0] * hw, kn[1] + nk[1] * hw), (kn[0] - nk[0] * hw, kn[1] - nk[1] * hw)
        eo, ei = (end[0] + ne[0] * hw, end[1] + ne[1] * hw), (end[0] - ne[0] * hw, end[1] - ne[1] * hw)
        if sd == 1:
            sh_pts += [ko, eo, ei, ki]
        else:
            sh_pts += [ki, ei, eo, ko]
        c0 = (end[0] - dsh[0] * .04 * s, end[1] - dsh[1] * .04 * s)
        hw2 = hw * 1.08
        cuffs.append([(c0[0] + ne[0] * hw2, c0[1] + ne[1] * hw2), (end[0] + ne[0] * hw2, end[1] + ne[1] * hw2),
                      (end[0] - ne[0] * hw2, end[1] - ne[1] * hw2), (c0[0] - ne[0] * hw2, c0[1] - ne[1] * hw2)])
        ends[sd] = (c0, end, ne, hw2)
        if sd == 1:
            sh_pts.append((0.0, .075 * s))   # crotch
    cv.poly([W_(p) for p in sh_pts], fill=O["shorts"], outline=INK, w=lw, wob=0)
    cv.line([W_((0, -.01 * s)), W_((-.004 * s, .06 * s))], lw * .7, O["seam"], smooth=False, wob=0)   # fly
    for sd in (-1, 1):
        cv.line([W_((sd * .05 * s, .03 * s)), W_((sd * .07 * s, .07 * s)), W_((sd * .1 * s, .085 * s))], lw * .7, O["seam"], wob=0)
    for cf in cuffs:
        cv.poly([W_(p) for p in cf], fill=O["cuff"], outline=INK, w=lw, wob=0)
        m0 = ((cf[0][0] + cf[1][0]) / 2, (cf[0][1] + cf[1][1]) / 2)
        m1 = ((cf[3][0] + cf[2][0]) / 2, (cf[3][1] + cf[2][1]) / 2)
        cv.line([W_(m0), W_(m1)], lw * .6, O["seam"], smooth=False, wob=0)

    # pocket arms go under the shirt hem? no: over shirt, tucked into the pocket below the hem
    # shirt body
    hem = .035 * s
    body = [(-.032, -TORSO + .005), (-.068, -TORSO + .024), (-.084, -TORSO + .045), (-.088, -.17), (-.096, -.02),
            (-.104, hem / s), (-.05, hem / s + .01), (0, hem / s + .014), (.05, hem / s + .01), (.104, hem / s),
            (.096, -.02), (.088, -.17), (.084, -TORSO + .045), (.068, -TORSO + .024), (.032, -TORSO + .005)]
    body = [(px * s, py * s) for px, py in body]
    collar = [(-.034 * s, (-TORSO + .006) * s), (-.018 * s, (-TORSO + .03) * s), (.018 * s, (-TORSO + .03) * s), (.034 * s, (-TORSO + .006) * s)]
    cv.poly([U_(p) for p in body] + [U_(p) for p in collar[::-1][1:-1]], fill=O["shirt"], outline=INK, w=lw, wob=0)
    cv.line([U_(p) for p in collar], lw * .8, O["fold"], wob=0)
    for f in (((-.05, -.06), (-.03, .0)), ((.045, -.1), (.06, -.04)), ((-.01, .0), (.012, .03))):
        cv.line([U_((f[0][0] * s, f[0][1] * s)), U_((f[1][0] * s, f[1][1] * s))], lw * .6, O["fold"], smooth=False, wob=0)
    if O.get("wrap") == "body":        # bandage strips over the shirt
        for k in range(6):
            y0_ = (-TORSO + .05 + k * .05) * s
            cv.line([U_((-.1 * s, y0_ + .02 * s)), U_((.1 * s, y0_ - .02 * s))], lw * 1.3, (176, 170, 150), smooth=False, wob=0)
    if O.get("collar"):                  # broad gold + blue collar (pharaoh)
        for k, (rr, col) in enumerate(((.082, (232, 182, 58)), (.064, (52, 92, 170)), (.048, (232, 182, 58)))):
            arc = [(math.sin(a_) * rr * s, (-TORSO + .004) * s + (1 - math.cos(a_)) * 0 + math.cos(a_) * rr * .75 * s)
                   for a_ in [math.radians(-80 + 160 * i / 16) for i in range(17)]]
            cv.poly([U_(p) for p in arc] + [U_((.03 * s, (-TORSO + .004) * s)), U_((-.03 * s, (-TORSO + .004) * s))][::-1][::-1],
                    fill=col, outline=INK, w=lw * .8, wob=0)

    # arms + sleeves + hands
    for sd in (-1, 1):
        spw, e, hd, pk = arms[sd]
        if pk:
            d = _norm((hd[0] - e[0], hd[1] - e[1]))
            hd2 = (hd[0] + d[0] * .02 * s, hd[1] + d[1] * .02 * s)
            limb([W_(spw), W_(e), W_(hd2)])
            px, py = hd
            lip = [(px - sd * .03 * s, py - .006 * s), (px + sd * .028 * s, py + .006 * s), (px + sd * .028 * s, py + .04 * s), (px - sd * .03 * s, py + .04 * s)]
            cv.poly([W_(p) for p in lip], fill=O["shorts"], wob=0)
            cv.line([W_(lip[0]), W_(lip[1])], lw, INK, smooth=False, wob=0)
        else:
            limb([W_(spw), W_(e), W_(hd)])
            q = W_(hd)
            cv.ellipse(q[0], q[1], .02 * s, .02 * s, fill=WHITE, outline=INK, w=lw, wob=0, n=20)
        du = _norm((e[0] - spw[0], e[1] - spw[1]))
        n = (-du[1], du[0])
        S0 = spw
        E = (spw[0] + du[0] * .085 * s, spw[1] + du[1] * .085 * s)
        w0, w1 = .03 * s, .029 * s
        cap = [(S0[0] + w0 * math.cos(a_) * n[0] - w0 * math.sin(a_) * du[0], S0[1] + w0 * math.cos(a_) * n[1] - w0 * math.sin(a_) * du[1])
               for a_ in [math.pi * i / 10 for i in range(11)]]
        a, b = (E[0] - n[0] * w1, E[1] - n[1] * w1), (E[0] + n[0] * w1, E[1] + n[1] * w1)
        cv.poly([W_(p) for p in cap + [a, b]], fill=O["shirt"], outline=INK, w=lw, wob=0)
        cv.line([W_(E), W_((E[0] - du[0] * .03 * s + n[0] * sd * .01 * s, E[1] - du[1] * .03 * s + n[1] * sd * .01 * s))], lw * .6, O["fold"], smooth=False, wob=0)

    # neck + head
    nb = (0.0, -TORSO * s)
    ang = lean + P.get("tilt", 0.0)
    hc_l = (nb[0] + rot((0, -(NECK * s + HR * s * .92)), ang - lean)[0], nb[1] + rot((0, -(NECK * s + HR * s * .92)), ang - lean)[1])
    limb([U_(nb), U_((nb[0], nb[1] - NECK * s - .03 * s))])
    hc = U_(hc_l)
    lid_bl = None
    if blink and (t + seed * 1.37) % 3.4 < .13:
        lid_bl = 0.0
    F = dict(mood) if isinstance(mood, dict) else face_of(mood)
    F.update(face_ov)
    if lid_bl is not None and F["eye"] in ("oval", "white"):
        F["lid"] = lid_bl
    _head(cv, hc, HR * s, ang, flip, lw, F, O, t, seed)


def _shoe(cv, a, o, s, lw, O):
    """white sneaker, ankle point a, toe direction o (+1 right / -1 left)"""
    base = a[1] + SHOE * s
    S = lambda u, v: (a[0] + o * u * 1.08 * s, base + v * 1.4 * s)
    prof = [(-.035, -.004), (-.04, -.03), (-.03, -.05), (-.006, -.056), (.018, -.05), (.05, -.036), (.08, -.026),
            (.092, -.012), (.088, .0), (.06, .004), (-.03, .004)]
    cv.poly([S(u, v) for u, v in prof], fill=O["shoe"], outline=INK, w=lw, wob=0)
    cv.poly([S(-.037, -.012), S(.09, -.012), S(.088, .0), S(.06, .004), S(-.03, .004), S(-.036, -.004)], fill=O["sole"], wob=0)
    cv.line([S(-.037, -.012), S(.09, -.012)], lw * .8, INK, smooth=False, wob=0)
    cv.poly([S(u, v) for u, v in prof], outline=INK, w=lw, wob=0)
    for i in range(3):
        u = .0 + i * .016
        cv.line([S(u, -.05 + i * .005), S(u + .012, -.036 + i * .004)], lw * .7, INK, smooth=False, wob=0)
    cv.line([S(-.02, -.051), S(.004, -.046)], lw * .7, INK, smooth=False, wob=0)   # collar


def _head(cv, hc, r, ang, flip, lw, F, O, t, seed):
    def HP(dx, dy):
        q = rot((dx * r, dy * r), ang)
        return hc[0] + flip * q[0], hc[1] + q[1]

    def ell(cx, cy, rx, ry, n=28, a0=0, a1=360, raw=False, clip=None):
        """ellipse points in head units -> world (raw=True keeps head units). clip=y: keep only the part below y"""
        pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
               for i in range(n + (0 if a1 - a0 >= 360 else 1))]
        if clip is not None:
            pts = [(x, max(y, clip)) for x, y in pts]
        return pts if raw else [HP(*q) for q in pts]

    W2 = lw * 1.3
    # hair behind outline base
    soot = F.get("soot", 0) > .5
    if O.get("hair") == "strands":
        jig = math.sin(t * 5 + seed) * .04
        for bx, tx_, ty, cx_ in ((-.2, -.42, -1.42, -.38), (-.04, -.12, -1.55, -.14), (.1, .14, -1.4, .02)):
            if soot:   # frizzed, burnt
                cv.line([HP(bx + (.06 if k % 2 else -.06), -.96 - k * .1) for k in range(6)], lw * 1.05, INK, smooth=False, wob=0)
            else:
                cv.line([HP(bx, -.96), HP(cx_ + jig, -1.25), HP(tx_ + jig * 1.5, ty)], lw * 1.05, INK, wob=0)
    if O.get("hat") == "nemes":       # striped side lappets hang behind/beside the face
        for sd in (-1, 1):
            lap = [HP(sd * .7, -.55), HP(sd * 1.16, -.1), HP(sd * 1.12, 1.5), HP(sd * .62, 1.5), HP(sd * .62, .6)]
            cv.poly(lap, fill=(236, 190, 64), outline=INK, w=lw, wob=0)
            for k in range(1, 6):
                y_ = -.05 + k * .27
                cv.line([HP(sd * .64, y_), HP(sd * 1.15, y_ - .02)], lw * 2.2, (46, 84, 160), smooth=False, wob=0)
    cv.poly(ell(0, 0, 1, 1, 40), fill=WHITE, wob=0)
    sh = ell(0, 0, 1, 1, 18, -40, 130) + ell(-.09, -.07, .9, .9, 18, 130, -40)
    cv.poly(sh, fill=HSHADE, wob=0)
    cv.poly(ell(0, 0, 1, 1, 40), outline=INK, w=W2, wob=0)
    if soot:   # black smudges over the face
        for (sx, sy, rx, ry) in ((-.45, .1, .32, .22), (.4, -.25, .28, .2), (.1, .55, .35, .18), (-.2, -.55, .3, .16), (.6, .3, .2, .16)):
            cv.poly(ell(sx, sy, rx, ry, 16), fill=(92, 88, 90), wob=0)
            cv.poly(ell(sx + .05, sy + .03, rx * .55, ry * .5, 12), fill=(70, 66, 68), wob=0)
    if O.get("beard") == "pharaoh":
        bp = [HP(-.13, .9), HP(.13, .9), HP(.11, 1.62), HP(-.11, 1.62)]
        cv.poly(bp, fill=(52, 92, 170), outline=INK, w=lw, wob=0)
        for k in range(1, 4):
            cv.line([HP(-.12, .9 + k * .18), HP(.12, .9 + k * .18)], lw * 1.6, (236, 190, 64), smooth=False, wob=0)
    elif O.get("beard"):
        bp = [(-.82, .35), (-.6, .95), (0, 1.5), (.6, .95), (.82, .35), (.38, .62), (0, .58), (-.38, .62)]
        if soot:
            bp = [(x + (.05 if i % 2 else -.05), y + (.06 if i % 2 else 0)) for i, (x, y) in enumerate(bp)]
        cv.poly([HP(*q) for q in bp], fill=(120, 116, 112) if soot else (236, 236, 232), outline=INK, w=lw, wob=0)

    if O.get("wrap"):                 # mummy bandages around the head (eyes left free)
        for k, y_ in enumerate((-.86, -.64, -.42, .3, .52, .74, .92)):
            hw_ = math.sqrt(max(0, 1 - y_ * y_)) * 1.02
            tl = .1 if k % 2 else -.1
            a, b = HP(-hw_, y_ + tl), HP(hw_, y_ - tl)
            cv.line([a, b], lw * 5.2, INK, smooth=False, wob=0)
            cv.line([a, b], lw * 3.4, (236, 230, 212), smooth=False, wob=0)
    _face(cv, HP, ell, r, lw, F, t, seed)
    if O.get("shades"):               # black sunglasses
        for sd in (-1, 1):
            cv.poly(ell(sd * .36, .0, .27, .2, 20), fill=(20, 20, 26), outline=INK, w=lw, wob=0)
            cv.poly(ell(sd * .36 - .09, -.07, .07, .04, 8), fill=(120, 130, 160), wob=0)
        cv.line([HP(-.12, -.05), HP(.12, -.05)], lw * 1.6, INK, smooth=False, wob=0)
        for sd in (-1, 1):
            cv.line([HP(sd * .62, -.04), HP(sd * .97, -.16)], lw * 1.4, INK, smooth=False, wob=0)
    if soot:   # smoke curling off the head
        for k in range(4):
            ph = (t * .9 + k * .25 + seed * .1) % 1
            cv.poly(ell(-.3 + k * .2 + .15 * math.sin(ph * 6 + k), -1.1 - ph * 1.3, .12 + ph * .22, .1 + ph * .18, 14), fill=(150, 150, 154), wob=0)
    if O.get("hat") == "scholar":     # black scholar hat with side wings
        cv.poly(ell(0, -.62, .78, .5, 22, 180, 360) + [HP(.78, -.62), HP(-.78, -.62)], fill=(34, 34, 40), outline=INK, w=lw, wob=0)
        cv.poly([HP(-.82, -.66), HP(.82, -.66), HP(.86, -.52), HP(-.86, -.52)], fill=(50, 50, 60), outline=INK, w=lw, wob=0)
        for sd in (-1, 1):
            cv.poly([HP(sd * .7, -.9), HP(sd * 1.35, -.98), HP(sd * 1.38, -.86), HP(sd * .72, -.8)], fill=(34, 34, 40), outline=INK, w=lw, wob=0)
    if O.get("hat") == "nemes":
        dome = ell(0, -.18, 1.08, .98, 24, 180, 360)
        cv.poly(dome + [HP(1.08, -.18), HP(.96, -.3), HP(-.96, -.3), HP(-1.08, -.18)], fill=(236, 190, 64), outline=INK, w=lw, wob=0)
        for k in (-.62, -.3, 0, .3, .62):          # blue stripes over the dome
            cv.line([HP(k * 1.05, -.3), HP(k * .9, -.75), HP(k * .55, -1.05)], lw * 2.4, (46, 84, 160), wob=0)
        cv.poly([HP(-1.0, -.36), HP(1.0, -.36), HP(.98, -.22), HP(-.98, -.22)], fill=(46, 84, 160), outline=INK, w=lw, wob=0)
        cv.poly([HP(-.1, -.36), HP(0, -.66), HP(.1, -.36)], fill=(236, 190, 64), outline=INK, w=lw * .8, wob=0)    # cobra
        cv.ellipse(*HP(0, -.66), .07 * r, .07 * r, fill=(236, 190, 64), outline=INK, w=lw * .8, wob=0)
    if O.get("hat") == "crown":       # mianguan: flat board on top, bead strings hanging in front
        cv.poly(ell(0, -.55, .62, .5, 20, 180, 360) + [HP(.62, -.55), HP(-.62, -.55)], fill=(30, 28, 34), outline=INK, w=lw, wob=0)
        cv.poly([HP(-.66, -.62), HP(.66, -.62), HP(.66, -.5), HP(-.66, -.5)], fill=(214, 170, 60), outline=INK, w=lw * .8, wob=0)
        cv.poly([HP(-1.25, -1.22), HP(1.25, -1.12), HP(1.25, -.98), HP(-1.25, -1.08)], fill=(30, 28, 34), outline=INK, w=lw, wob=0)
        cv.line([HP(0, -1.05), HP(0, -.95)], lw * 2, INK, smooth=False, wob=0)
        sw_ = math.sin(t * 3 + seed) * .03
        for sd in (-1, 1):
            for k in range(4):
                x_ = sd * (.35 + k * .25)
                y0_ = -1.1 + (.05 if sd > 0 else -.05) * (k + 1) * .5
                cv.line([HP(x_, y0_), HP(x_ + sw_, y0_ + .48)], lw * .8, INK, smooth=False, wob=0)
                for j in range(3):
                    cv.ellipse(*HP(x_ + sw_ * (j + 1) / 3, y0_ + .14 + j * .14), .045 * r, .045 * r,
                               fill=(214, 60, 50) if j % 2 else (240, 200, 80), outline=INK, w=lw * .5, wob=0)
    if O.get("hat") == "fur":         # fluffy fur hat with ear flaps
        for sd in (-1, 1):
            cv.poly([HP(sd * .7, -.4), HP(sd * 1.12, -.25), HP(sd * 1.05, .45), HP(sd * .78, .4)], fill=(150, 110, 70), outline=INK, w=lw, wob=0)
        pts = []
        for i in range(25):
            a_ = math.radians(180 + 180 * i / 24)
            rr = 1.12 + .07 * math.sin(i * 2.6)
            pts.append(HP(math.cos(a_) * rr, -.3 + math.sin(a_) * rr * .9))
        cv.poly(pts, fill=(150, 110, 70), outline=INK, w=lw, wob=0)
        cv.poly([HP(-1.15, -.45), HP(1.15, -.45), HP(1.18, -.22), HP(-1.18, -.22)], fill=(214, 200, 176), outline=INK, w=lw, wob=0)
    if O.get("hat") == "helmet":      # soldier helmet + red plume
        cv.poly([HP(-.08, -1.1), HP(.0, -1.65), HP(.28, -1.5), HP(.1, -1.08)], fill=(214, 50, 40), outline=INK, w=lw, wob=0)
        dome = ell(0, -.25, 1.1, .95, 22, 180, 360)
        cv.poly(dome + [HP(1.1, -.25), HP(1.16, -.05), HP(-1.16, -.05), HP(-1.1, -.25)], fill=(120, 112, 104), outline=INK, w=lw, wob=0)
        cv.poly([HP(-1.18, -.3), HP(1.18, -.3), HP(1.2, -.12), HP(-1.2, -.12)], fill=(90, 84, 78), outline=INK, w=lw, wob=0)
        for k in (-.5, 0, .5):
            cv.dot(*HP(k, -.22), .05 * r, (214, 170, 60))
    if O.get("hat") == "astro":       # glass bubble helmet
        cv.poly(ell(0, .05, 1.45, 1.5, 44), outline=INK, w=lw * 1.4, wob=0)
        cv.line(ell(0, .05, 1.3, 1.35, 14, 200, 250), lw * 2.2, (255, 255, 255), wob=0)
        cv.poly([HP(-1.1, 1.05), HP(1.1, 1.05), HP(1.2, 1.35), HP(-1.2, 1.35)], fill=(200, 202, 210), outline=INK, w=lw, wob=0)
    if O.get("hat") == "cap":
        dome = ell(0, -.1, 1.04, .98, 20, 180, 360)
        cv.poly(dome + [HP(1.04, -.1), HP(-1.04, -.1)], fill=(70, 112, 196), outline=INK, w=lw, wob=0)
        cv.poly([HP(.4, -.16), HP(1.55, -.12), HP(1.5, -.02), HP(.4, -.02)], fill=(50, 90, 170), outline=INK, w=lw, wob=0)
        cv.poly(ell(0, -1.05, .1, .05, 10), fill=(50, 90, 170), wob=0)


DARK = (64, 20, 24)
TONGUE = (220, 100, 108)
WATER, WATER_L = (170, 215, 255), (80, 130, 190)


def _face(cv, HP, ell, r, lw, F, t, seed):
    """all face features, in head units (r = 1). HP maps head units -> world."""
    L = lambda pts, w=1.1, col=INK, sm=True: cv.line([HP(*q) for q in pts], lw * w, col, smooth=sm, wob=0)
    lx, ly = F["look"]
    eye, esz = F["eye"], F["esz"]
    for i, (sd, bk) in enumerate(((-1, "browL"), (1, "browR"))):
        cx_, cy_ = sd * .34, .0
        lid = clamp(F["lid"] * F["squint"][i], 0, 1.2)
        if eye == "oval":
            cx_ += lx * .08; cy_ += ly * .07
            rx, ry = .12, .17
            if lid < .22:
                cv.line(ell(cx_, cy_ + .03, rx * 1.15, .07, 10, 200, 340), lw * 1.2, INK, wob=0)
            else:
                top = cy_ - ry + 2 * ry * (1 - min(lid, 1))
                cv.poly(ell(cx_, cy_, rx, ry, 30, clip=top), fill=INK, wob=0)
                if lid < .92:
                    L([(cx_ - rx * 1.3, top + sd * .0), (cx_ + rx * 1.3, top)], 1.2, sm=False)
                else:
                    cv.poly(ell(cx_ - .035, cy_ - .07, .035, .045, 10), fill=WHITE, wob=0)
        elif eye == "white":
            rx, ry = .16 * esz, .19 * esz
            cy_ -= .02 * (esz - 1)
            if lid < .22:
                cv.line(ell(cx_, cy_ + .03, rx, .07, 10, 200, 340), lw * 1.2, INK, wob=0)
            else:
                top = cy_ - ry + 2 * ry * (1 - min(lid, 1))
                cv.poly(ell(cx_, cy_, rx, ry, 36, clip=top), fill=WHITE, wob=0)
                pr = F["pr"] * rx
                px, py = cx_ + lx * (rx - pr) * .8, cy_ + ly * (ry - pr) * .8
                pup = [(x, y) for x, y in ell(px, py, pr, pr * 1.1, 18, raw=True)]
                pup = [(x, max(y, top)) for x, y in pup]
                cv.poly([HP(*q) for q in pup], fill=INK, wob=0)
                if pr > .03 and lid > .7:
                    cv.poly(ell(px - pr * .35, py - pr * .4, pr * .28, pr * .3, 8), fill=WHITE, wob=0)
                cv.poly(ell(cx_, cy_, rx, ry, 36, clip=top), outline=INK, w=lw * 1.0, wob=0)
                if lid < .95:
                    L([(cx_ - rx * 1.15, top), (cx_ + rx * 1.15, top)], 1.35, sm=False)
        elif eye == "wince":
            L([(cx_ - sd * .13, cy_ - .1), (cx_ + sd * .08, cy_), (cx_ - sd * .13, cy_ + .08)], 1.3, sm=False)
        elif eye == "closed":
            cv.line(ell(cx_, cy_ + .07, .13, .11, 12, 200, 340), lw * 1.3, INK, wob=0)
        elif eye == "down":
            cv.line(ell(cx_, cy_ - .04, .13, .09, 12, 20, 160), lw * 1.3, INK, wob=0)
        elif eye == "dash":
            L([(cx_ * .7, cy_ - .1), (cx_ * .7, cy_ + .1)], 1.6, sm=False)
        elif eye == "x":
            L([(cx_ - .1, cy_ - .1), (cx_ + .1, cy_ + .1)], 1.3, sm=False)
            L([(cx_ - .1, cy_ + .1), (cx_ + .1, cy_ - .1)], 1.3, sm=False)
        elif eye == "spiral":
            cv.line([HP(cx_ + (k / 70) * .16 * math.cos(k * .27 * sd + t * 9), cy_ + (k / 70) * .16 * math.sin(k * .27 * sd + t * 9))
                     for k in range(70)], lw * .9, INK, smooth=False, wob=0)
        if F["bags"]:
            ey_ = .19 * (esz if eye == "white" else 1) + .05
            cv.line(ell(cx_, cy_ + ey_ - .06, .13, .05, 10, 30, 150), lw * .8, (120, 122, 130), wob=0)
        # brow
        rs, tl, ar = F[bk]
        if rs > -5:
            lift = .2 * (esz - 1) if eye == "white" else 0
            by = cy_ - .33 - lift - rs * .16
            inner = (cx_ - sd * .14, by + tl * .085)
            outer = (cx_ + sd * .15, by - tl * .085)
            mid = ((inner[0] + outer[0]) / 2, (inner[1] + outer[1]) / 2 - ar * .12 - .02)
            L([inner, mid, outer], 1.45)
        if F["blush"]:
            cv.poly(ell(sd * .56, .3, .14, .065, 14), fill=(246, 184, 184), wob=0)
        if F["tear"] and sd == 1:
            cv.poly([HP(.38, .2), HP(.33, .34), HP(.38, .42), HP(.43, .34)], fill=WATER, outline=WATER_L, w=lw * .7, wob=0)
        if F["cry"]:
            ph = t * 10 + sd
            cv.line([HP(cx_ + sd * .02 + .025 * math.sin(ph + k), .1 + k * .1) for k in range(8)], lw * 2.6, WATER, wob=0)
    # mouth
    m, my = F["mouth"], .45
    if m == "smirk":
        L([(-.2, my + .02), (-.02, my + .05), (.16, my + .02), (.27, my - .06), (.31, my - .13)])
        L([(.27, my - .12), (.35, my - .1)], .9, sm=False)
    elif m == "smile":
        cv.line(ell(.02, my - .1, .24, .13, 14, 20, 160), lw * 1.15, INK, wob=0)
    elif m == "grin":                       # closed teeth grin
        cv.poly(ell(.03, my - .08, .27, .19, 16, 0, 180), fill=WHITE, outline=INK, w=lw, wob=0)
        L([(-.23, my - .08), (.3, my - .08)], .8, sm=False)
    elif m in ("open_smile", "tongue"):
        cv.poly(ell(.0, my - .08, .26, .22, 18, 0, 180), fill=DARK, wob=0)
        cv.poly(ell(.0, my - .08, .26, .22, 18, 0, 180)[:0] + [HP(-.25, my - .08), HP(.25, my - .08), HP(.23, my - .02), HP(-.23, my - .02)], fill=WHITE, wob=0)
        cv.poly(ell(.0, my + .09, .12, .05, 12), fill=TONGUE, wob=0)
        cv.poly(ell(.0, my - .08, .26, .22, 18, 0, 180), outline=INK, w=lw, wob=0)
        if m == "tongue":
            cv.poly(ell(.07, my + .14, .08, .1, 12, -10, 190) , fill=TONGUE, outline=INK, w=lw * .8, wob=0)
    elif m == "flat":
        L([(-.14, my), (.14, my - .01)], sm=False)
    elif m == "hmm":
        L([(-.02, my + .01), (.1, my), (.2, my + .03)])
    elif m == "frown":
        cv.line(ell(.0, my + .1, .2, .1, 14, 200, 340), lw * 1.15, INK, wob=0)
    elif m == "wobble":
        L([(-.18 + k * .045, my + (.025 if k % 2 else -.025)) for k in range(9)], 1.0, sm=False)
    elif m == "o":
        cv.poly(ell(.0, my + .03, .085, .11, 14), fill=DARK, outline=INK, w=lw, wob=0)
    elif m == "ugh":                       # small lopsided open mouth (tired / hurt)
        pts = [(-.16, my + .04), (-.03, my - .03), (.15, my - .02), (.2, my + .06), (.05, my + .12), (-.1, my + .11)]
        cv.poly([HP(*q) for q in pts], fill=DARK, outline=INK, w=lw, wob=0)
    elif m in ("scream", "aaa", "wail"):
        if m == "scream":
            cx_, cy_, rx, ry = 0, my + .08, .25, .3
            out = ell(cx_, cy_, rx, ry, 30, raw=True)
        elif m == "aaa":
            cx_, cy_, rx, ry = 0, my + .04, .33, .19
            out = ell(cx_, cy_, rx, ry, 30, raw=True)
            out = [(x, y - .05 * (1 - (x / rx) ** 2) if y < cy_ else y) for x, y in out]
        else:
            rx = .27
            top = [(x, my + .1 - .13 * (1 - (x / rx) ** 2)) for x in [-rx + 2 * rx * k / 14 for k in range(15)]]
            bot = [(x, my + .2 - .03 * (1 - (x / rx) ** 2)) for x in [rx - 2 * rx * k / 14 for k in range(15)]]
            out = top + bot
            cy_, ry = my + .12, .1
        cv.poly([HP(*q) for q in out], fill=DARK, wob=0)
        ys = [q[1] for q in out]
        y0, y1 = min(ys), max(ys)
        teeth = [(x, min(y, y0 + (y1 - y0) * .3)) for x, y in out]
        if m != "wail":
            cv.poly([HP(*q) for q in teeth], fill=WHITE, wob=0)
        tg = [(x, max(y, y1 - (y1 - y0) * .32)) for x, y in out]
        cv.poly([HP(*q) for q in tg], fill=TONGUE, wob=0)
        cv.poly([HP(*q) for q in out], outline=INK, w=lw * 1.1, wob=0)
    elif m == "grimace":
        pts = [(-.27, my - .04), (.27, my - .06), (.25, my + .1), (-.25, my + .1)]
        cv.poly([HP(*q) for q in pts], fill=WHITE, outline=INK, w=lw, wob=0)
        L([(-.26, my + .025), (.26, my + .02)], .7, sm=False)
        for k in (-.13, 0, .13):
            L([(k, my - .05), (k, my + .1)], .7, sm=False)
    # extras
    for k in range(int(F["sweat"])):
        bx, by = (.8, -.45) if k == 0 else (-.82, -.35) if k == 1 else (.62, -.75)
        dy = (t * 1.5 + k * .37 + seed) % 1 * .12
        cv.poly([HP(bx, by + dy), HP(bx - .07, by + .16 + dy), HP(bx, by + .25 + dy), HP(bx + .07, by + .16 + dy)],
                fill=WATER, outline=WATER_L, w=lw * .7, wob=0)
    if F["vein"]:
        vx, vy, q = .55, -.58, .09 * (1 + .12 * math.sin(t * 14))
        red = (214, 46, 46)
        for ax, ay in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            cv.line([HP(vx + ax * q * .4, vy + ay * q * 1.3), HP(vx + ax * q * .35, vy + ay * q * .35), HP(vx + ax * q * 1.3, vy + ay * q * .4)],
                    lw * 1.2, red, wob=0)
    if F["gloom"]:
        for k in range(4):
            x_ = -.45 + k * .12
            L([(x_, -.88 + .03 * k), (x_, -.55)], .9, (120, 128, 176), sm=False)


# ---------------------------------------------------------------- export art: python stickguy.py [ROOT]
def _render_rgba(draw):
    """draw(cv) twice (black + white bg) -> RGBA image with true transparency"""
    import numpy as np
    from PIL import Image
    from lib import Cv, W, H
    outs = []
    for bgc in ((0, 0, 0), (255, 255, 255)):
        cv = Cv(1.0); cv.fill_bg(bgc); draw(cv)
        im = cv.im.resize((W, H), Image.LANCZOS)
        outs.append(np.asarray(im, dtype=np.float32))
    b, w = outs
    a = np.clip(255 - (w - b).mean(axis=2), 0, 255)
    rgb = np.where(a[..., None] > 0, b / np.maximum(a[..., None], 1) * 255, 0)
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a]).astype(np.uint8), "RGBA")


def export(root):
    """writes assets/characters/<name>/<name>_full.png and faces/<mood>.png + faces/_sheet.png for every outfit"""
    import os
    from PIL import Image, ImageDraw
    from lib import W, font, FONT_B
    for name in OUTFITS:
        d = os.path.join(root, name, "faces")
        os.makedirs(d, exist_ok=True)
        full = _render_rgba(lambda cv: guy(cv, W / 2, 1200, 1050, 1.0, "smug" if name == "tika" else "happy", _pose(legL=(2, 0), legR=(4, 0)),
                                           char=name, pockets=(1, 1), blink=False, shadow=False))
        full.crop(full.getbbox()).save(os.path.join(root, name, name + "_full.png"))
        names = list(MOODS)
        cols, cw, ch = 6, 260, 290
        sheet = Image.new("RGB", (cols * cw, ((len(names) + cols - 1) // cols) * ch), (236, 214, 178))
        sd = ImageDraw.Draw(sheet)
        f = font(FONT_B, 24)
        for i, nm in enumerate(names):
            im = _render_rgba(lambda cv: guy(cv, W / 2, 1100, 1000, 1.0, nm, _pose(), char=name, blink=False, shadow=False))
            head = im.crop((int(W / 2 - 175), 0, int(W / 2 + 175), 402))
            head = head.crop(head.getbbox())
            head.save(os.path.join(d, nm + ".png"))
            th = head.copy(); th.thumbnail((cw - 20, ch - 50))
            x, y = (i % cols) * cw, (i // cols) * ch
            sheet.paste(th, (x + (cw - th.width) // 2, y + (ch - 40 - th.height) // 2 + 5), th)
            sd.text((x + cw / 2, y + ch - 22), nm, font=f, fill=(30, 30, 30), anchor="mm")
        sheet.save(os.path.join(d, "_sheet.png"))
        print(name, len(names), "faces")


if __name__ == "__main__":
    import os, sys
    export(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "characters"))
