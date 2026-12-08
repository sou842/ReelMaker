# -*- coding: utf-8 -*-
"""Sound synth library (numpy). Taken from projects/firecracker/audio.py. Every function returns a mono float array."""
import os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
try:                                  # ffmpeg ships inside the imageio-ffmpeg package on every OS
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FF = "ffmpeg"
rs = np.random.RandomState(7)
def tt(d):
    return np.arange(int(d * SR)) / SR


def add(buf, t0, x, g=1.0):
    i = int(t0 * SR)
    if i < 0 or i >= len(buf):
        return
    x = x[:len(buf) - i]
    buf[i:i + len(x)] += x * g


def env(n, a=.005, r=.2):
    e = np.ones(n)
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def lp(x, k):  # simple one-pole lowpass
    y = np.zeros_like(x)
    a = 0.0
    for i in range(len(x)):
        a += k * (x[i] - a)
        y[i] = a
    return y


def lowpass(x, cutoff):
    k = 1 - math.exp(-2 * math.pi * cutoff / SR)
    # vectorised via scipy if present
    try:
        from scipy.signal import lfilter
        return lfilter([k], [1, -(1 - k)], x)
    except Exception:
        return lp(x, k)


def tone(f, d, shape="sin", dec=6.0):
    t = tt(d)
    ph = 2 * np.pi * f * t
    w = {"sin": np.sin(ph), "tri": 2 / np.pi * np.arcsin(np.sin(ph)), "sq": np.sign(np.sin(ph)) * .6}[shape]
    return w * np.exp(-dec * t)


def noise(d):
    return rs.randn(int(d * SR))


# ---------------------------------------------------------------- sfx
def thud(f0=120, d=.35, g=1.0):
    t = tt(d)
    x = np.sin(2 * np.pi * (f0 * np.exp(-t * 9) + 40) * t) * np.exp(-t * 11)
    x += lowpass(noise(d), 900) * np.exp(-t * 30) * .6
    return x * g


def bonk():
    t = tt(.7)
    x = np.sin(2 * np.pi * (260 * np.exp(-t * 6) + 70) * t) * np.exp(-t * 7) * .9
    x += np.sin(2 * np.pi * 520 * t) * np.exp(-t * 14) * .3
    x += lowpass(noise(.7), 3000) * np.exp(-t * 60) * .8
    return x


def boing(f0=300, d=.5):
    t = tt(d)
    f = f0 * (1 + .5 * np.sin(2 * np.pi * 6 * t) * np.exp(-t * 5)) * (1 + .6 * t)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) * .5


def whoosh(d=.7, f=1800):
    t = tt(d)
    n = noise(d)
    n = lowpass(n, f) - lowpass(n, 200)
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return n * e * 2.0


def slide(f0, f1, d=.8, shape="sin"):
    t = tt(d)
    f = f0 * (f1 / f0) ** (t / d)
    ph = 2 * np.pi * np.cumsum(f) / SR
    w = np.sin(ph) + .2 * np.sin(2 * ph)
    return w * np.sin(np.pi * np.clip(t / d, 0, 1)) ** .5 * .4


def pop_(f=700, d=.12):
    t = tt(d)
    return np.sin(2 * np.pi * (f * np.exp(-t * 25) + 300) * t) * np.exp(-t * 28) * .8


def chop():
    t = tt(.25)
    x = lowpass(noise(.25), 3500) * np.exp(-t * 55)
    x += np.sin(2 * np.pi * 180 * t) * np.exp(-t * 28) * .8
    x += np.sin(2 * np.pi * 900 * t) * np.exp(-t * 60) * .3
    return x


def ding(f=1320, d=1.1):
    t = tt(d)
    return (np.sin(2 * np.pi * f * t) + .4 * np.sin(2 * np.pi * f * 2.76 * t)) * np.exp(-t * 3.5) * .35


def snap():
    t = tt(.12)
    return lowpass(noise(.12), 6000) * np.exp(-t * 80) * 1.2


def horn(d=.35, f=420):
    t = tt(d)
    x = np.sign(np.sin(2 * np.pi * f * t)) * .25 + np.sign(np.sin(2 * np.pi * f * 1.26 * t)) * .22
    return lowpass(x, 2500) * env(len(t), .01, .05)


def rumble(d, rate=6.0, g=1.0, bright=500):
    t = tt(d)
    n = lowpass(noise(d), bright)
    am = .55 + .45 * np.abs(np.sin(2 * np.pi * rate * t / 2))
    low = np.sin(2 * np.pi * 55 * t) * .25
    return (n * 2.2 * am + low) * env(len(t), .15, .25) * g


def scrape(d, rate=2.2):
    t = tt(d)
    n = lowpass(noise(d), 1400) - lowpass(noise(d), 200)
    am = (np.sin(2 * np.pi * rate * t) > -.2) * (.6 + .4 * np.sin(2 * np.pi * rate * t))
    return n * am * env(len(t), .2, .3) * 1.4


def sigh(d=.9):
    t = tt(d)
    n = lowpass(noise(d), 1200) - lowpass(noise(d), 300)
    return n * np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2 * 1.5



def engine(d, rough=1.0, pitch=62, rise=.6, g=1.0):
    t = tt(d)
    f = pitch * (1 + rise * t / d)
    saw = 2 * ((np.cumsum(f) / SR) % 1) - 1
    am = 1 - .45 * rough * (np.sin(2 * np.pi * (11 + 6 * t / d) * t) > 0)
    x = lowpass(saw, 700) * am + lowpass(noise(d), 500) * .25
    return x * env(len(t), .15, .25) * g


def sputter(d):
    x = np.zeros(int(d * SR))
    ts = 0.0
    while ts < d - .1:
        b = thud(70 + 30 * rs.rand(), .18, .9) * (.6 + .4 * rs.rand())
        i = int(ts * SR)
        x[i:i + len(b)] += b[:len(x) - i]
        ts += .09 + .14 * rs.rand() * (1 - ts / d)
    return x


def wind(d, g=1.0, rise=0.0):
    t = tt(d)
    n = lowpass(noise(d), 1100) - lowpass(noise(d), 120)
    e = (0.35 + rise * (t / d)) * env(len(t), .3, .4)
    return n * e * 2.2 * g


def fall_whistle(d, f0=1500, f1=380):
    t = tt(d)
    f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), .05, .12) * .3


def flap(d):
    x = np.zeros(int(d * SR))
    ts = 0.0
    while ts < d - .08:
        b = lowpass(noise(.07), 2500) * np.exp(-tt(.07) * 45) * 1.2
        i = int(ts * SR)
        x[i:i + len(b)] += b[:len(x) - i]
        ts += .1 - .04 * ts / d
    return x * .5


def splash_sfx():
    t = tt(1.0)
    x = lowpass(noise(1.0), 3500) * np.exp(-t * 4.5) * 1.3
    x += lowpass(noise(1.0), 400) * np.exp(-t * 8) * 1.2
    for k in range(7):
        f0 = 500 + 600 * rs.rand()
        tt0 = .1 + .5 * rs.rand()
        i = int(tt0 * SR)
        b = np.sin(2 * np.pi * (f0 + 900 * np.arange(int(.08 * SR)) / SR) * np.arange(int(.08 * SR)) / SR) * np.exp(-np.arange(int(.08 * SR)) / SR * 40) * .35
        x[i:i + len(b)] += b
    return x


def trombone():
    out = np.zeros(int(2.5 * SR))
    for k, (f0, f1, st, d) in enumerate(((233, 220, 0, .55), (220, 208, .6, .55), (208, 196, 1.2, .5), (196, 110, 1.75, .55))):
        t = tt(d)
        f = f0 * (f1 / f0) ** (t / d) * (1 + .012 * np.sin(2 * np.pi * 6 * t))
        saw = 2 * ((np.cumsum(f) / SR) % 1) - 1
        x = lowpass(saw, 1100) * env(len(t), .03, .1) * .5
        i = int(st * SR)
        out[i:i + len(x)] += x[:len(out) - i]
    return out


def cheer(d):
    t = tt(d)
    n = lowpass(noise(d), 2600) - lowpass(noise(d), 700)
    am = .6 + .4 * np.abs(np.sin(2 * np.pi * 3.1 * t) * np.sin(2 * np.pi * 1.3 * t))
    return n * am * env(len(t), .2, .5) * 2.2


def jet(d):
    t = tt(d)
    n = noise(d)
    sweep = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5
    x = (lowpass(n, 1800) - lowpass(n, 150)) * sweep * 2.2
    x += np.sin(2 * np.pi * 110 * t) * .15 * sweep
    return x


def chord_hit(freqs, d=2.0, g=1.0):
    t = tt(d)
    x = np.zeros(len(t))
    for f in freqs:
        saw = 2 * ((f * t) % 1) - 1
        x += saw
    x = lowpass(x / len(freqs), 2200) * np.exp(-t * 1.6) * env(len(t), .01, .4)
    return x * g


def tick(d=.03):
    t = tt(d)
    return np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 160) * .5


def fan(d, g=1.0):
    t = tt(d)
    return (np.sin(2 * np.pi * 95 * t) * .3 + lowpass(noise(d), 800) * .6 * (.7 + .3 * np.sin(2 * np.pi * 22 * t))) * env(len(t), .3, .4) * g


def waves(d, g=1.0):
    t = tt(d)
    n = lowpass(noise(d), 700)
    return n * (.4 + .6 * np.abs(np.sin(2 * np.pi * .18 * t))) * env(len(t), .6, .6) * 1.6 * g


def belt(d, g=1.0):
    t = tt(d)
    return (lowpass(noise(d), 250) * 1.4 + np.sin(2 * np.pi * 48 * t) * .2) * env(len(t), .3, .3) * g


# ---------------------------------------------------------------- extra sfx for the firecracker video
def hp(x, cutoff):
    return x - lowpass(x, cutoff)


def bang(g=1.0, bright=7000):
    t = tt(.9)
    x = lowpass(noise(.9), bright) * np.exp(-t * 22) * 1.1
    x += np.sin(2 * np.pi * (90 * np.exp(-t * 7) + 38) * t) * np.exp(-t * 6) * 1.2
    x[:int(.004 * SR)] *= np.linspace(0, 1, int(.004 * SR))
    return x * g


def big_boom(d=2.4):
    t = tt(d)
    x = np.sin(2 * np.pi * (60 * np.exp(-t * 3) + 28) * t) * np.exp(-t * 2.2) * 1.4
    x += lowpass(noise(d), 500) * np.exp(-t * 1.8) * 1.2
    x += lowpass(noise(d), 5000) * np.exp(-t * 14) * .9
    return x


def small_pop(f=1.0):
    t = tt(.25)
    x = hp(noise(.25), 900) * np.exp(-t * 60) * .9
    x += np.sin(2 * np.pi * 180 * f * t) * np.exp(-t * 30) * .5
    return x


def hiss(d, g=1.0):
    t = tt(d)
    x = hp(noise(d), 4000) * (.6 + .4 * np.sin(2 * np.pi * 13 * t) ** 2)
    return x * env(len(t), .05, .1) * .35 * g


def fire_crackle(d, density=7):
    x = lowpass(noise(d), 700) * .12
    r = np.random.RandomState(11)
    for k in range(int(d * density)):
        add(x, r.rand() * d, small_pop(.6 + r.rand()) * (.15 + .25 * r.rand()), 1.0)
    return x


def bubbling(d, rate=5.0, g=1.0):
    x = np.zeros(int(d * SR))
    r = np.random.RandomState(5)
    tp = 0.0
    while tp < d:
        f = 180 + r.rand() * 260
        b = tt(.09)
        add(x, tp, np.sin(2 * np.pi * (f + 900 * b) * b) * np.exp(-b * 40) * .5, 1.0)
        tp += r.exponential(1 / rate)
    return x * g


def pour(d):
    t = tt(d)
    return lowpass(hp(noise(d), 1500), 6000) * env(len(t), .1, .2) * .3


def whistle_up(d=.7, f0=700, f1=2600):
    t = tt(d)
    f = f0 + (f1 - f0) * t / d
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * .35 + hp(noise(d), 3000) * .15
    return x * env(len(t), .03, .05)


def sparkle_tail(d=1.4, n=40):
    x = np.zeros(int(d * SR))
    r = np.random.RandomState(3)
    for k in range(n):
        tp = r.rand() ** .7 * d
        add(x, tp, small_pop(1.5 + r.rand() * 2) * .2 * (1 - tp / d), 1.0)
    return x


def gong(f=98, d=3.0):
    t = tt(d)
    x = sum(np.sin(2 * np.pi * f * m * t + m) * np.exp(-t * (1.2 + m * .9)) / (1 + m) for m in (1, 2.38, 3.1, 4.47, 5.9))
    x *= 1 + .3 * np.sin(2 * np.pi * 4 * t)
    return x * env(len(t), .01, .4) * .8


def shimmer(d=1.0):
    x = np.zeros(int(d * SR))
    for k, f in enumerate((1568, 1760, 2093, 2349, 2637)):
        add(x, k * .08, tone(f, .6, "sin", 6), .25)
    return x


def match_strike():
    a, b = scrape(.6, 9) * .6, hiss(.4, .8)
    a[:len(b)] += b
    return a



# ---------------------------------------------------------------- desk sounds
def key_click(f=1900):
    """one soft laptop key press"""
    t = tt(.05)
    return (lowpass(noise(.05), 5000) * np.exp(-t * 90) * .7 + np.sin(2 * np.pi * f * t) * np.exp(-t * 120) * .25) * .8


def buzz(d=.38):
    """phone vibrating on a desk"""
    t = tt(d)
    return np.sin(2 * np.pi * 150 * t) * (np.sin(2 * np.pi * 26 * t) > 0) * np.exp(-t * 3) * .8 + lowpass(noise(d), 1500) * .12 * np.exp(-t * 5)


def notify(f=1180):
    """two-note message ping"""
    t = tt(.5)
    a = np.sin(2 * np.pi * f * t) * np.exp(-t * 9)
    b = np.sin(2 * np.pi * f * 1.5 * t) * np.exp(-np.maximum(t - .09, 0) * 9) * (t > .09)
    return (a + b) * .4


def click():
    """lamp switch / button"""
    t = tt(.08)
    return (np.sin(2 * np.pi * 900 * t) * np.exp(-t * 90) + lowpass(noise(.08), 4000) * np.exp(-t * 70)) * .6


def page(d=.3):
    """paper rustle"""
    t = tt(d)
    return lowpass(noise(d), 5200) * np.exp(-t * 12) * (1 - np.exp(-t * 80)) * .5
