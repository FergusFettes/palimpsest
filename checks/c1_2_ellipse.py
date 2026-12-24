"""1.2 A fire on even ground, against the ellipse its own speeds give."""

import numpy as np

from palimpsest.models.fire import Weather, ellipses, spread

CHECK = dict(id="1.2", mark="area within 3 % at 100 and 250 m, in wind and on a slope", data=[], licence="none needed", kind="open", expected="under 3 %, as the tests hold", levels=["quick"], minutes=0.5)


def run(level, data):
    off, square = {}, {}
    w = Weather(3, 14, 15.0, 2.0, 6.0, 225.0)
    for cell in (100.0, 250.0):
        for name, slope in (("flat", 0.0), ("slope", 0.3)):
            n = int(12_000 / cell)
            mix = np.zeros((n, n, 3))
            mix[..., 0] = 1
            e = ellipses(mix, np.full((n, n), slope), np.zeros((n, n)), w)
            one = e.at((0, 0))
            minutes = 3000 / (one.a + one.c)
            share, _ = spread(e, np.ones((n, n)), cell, (6000.0, 6000.0), minutes)
            true = np.pi * one.a * one.b * minutes**2
            off[f"{name} {cell:g} m"] = float(share.sum() * cell**2 / true - 1)
            square[name] = float(4 / np.pi - 1)
    worst = max(off, key=lambda k: abs(off[k]))
    return dict(value=abs(off[worst]), unit="largest error in area", n=len(off), baseline=max(square.values()), passed=abs(off[worst]) < 0.03, parts=off, note=f"worst on {worst}; baseline is the box around the ellipse")
