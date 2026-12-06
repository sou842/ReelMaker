# -*- coding: utf-8 -*-
"""Music presets. Each preset is fn(N samples, total seconds) -> mono array. Set MUSIC = "name" in a story file."""
import numpy as np
from sfx import SR, tt, add, env, tone, thud, rs


def mf(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def pluck(f, d=.9):
    t = tt(d)
    x = (np.sin(2 * np.pi * f * t) + .5 * np.sin(4 * np.pi * f * t) + .25 * np.sin(6 * np.pi * f * t)) * np.exp(-t * 5)
    x *= 1 + .004 * np.sin(2 * np.pi * 5.5 * t)
    return x * env(len(t), .003, .2)


def pentatonic(N, total, bpm=100):
    """light Chinese-style plucks + drone + woodblock (firecracker video)"""
    beat = 60.0 / bpm
    mus = np.zeros(N)
    PENT = [62, 64, 67, 69, 72, 74, 76, 79]
    MEL = [0, 2, 3, 4, 3, 2, 1, 0, 2, 4, 5, 4, 3, 2, 3, -1, 4, 5, 6, 5, 4, 3, 2, 3, 0, 1, 2, 3, 2, 1, 0, -1]
    for b in range(int((total + .5) / beat) + 1):
        t0 = b * beat
        for h in (0, 1):
            n = MEL[(b * 2 + h) % len(MEL)]
            if n >= 0 and not ((b * 2 + h) % 7 == 6):
                add(mus, t0 + h * beat * .5, pluck(mf(PENT[n]), .8), .32)
        if b % 4 == 0:
            t = tt(4 * beat)
            root = 50 if (b // 8) % 2 == 0 else 48
            dr = (np.sin(2 * np.pi * mf(root) * t) + .6 * np.sin(2 * np.pi * mf(root + 7) * t)) / 1.6
            add(mus, t0, dr * env(len(t), .5, .8) * .22, 1.0)
        add(mus, t0, tone(1200, .05, "sin", 80) * .5 + tone(800, .05, "sin", 80) * .3, .35 if b % 2 else .5)
        if b % 8 == 0:
            add(mus, t0, thud(65, .3), .4)
    return mus


def none(N, total):
    return np.zeros(N)


def reverb(x, wet=.2, d=1.0):
    n = int(d * SR)
    ir = rs.randn(n) * np.exp(-np.arange(n) / SR * 5.0)
    ir /= np.sqrt(np.sum(ir ** 2))
    L = 1
    while L < len(x) + n:
        L *= 2
    y = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)[:len(x)]
    return x * (1 - wet * .5) + y * wet
