"""2.1 Seed sent into a box by the larger cells around it, against weald's dispersal curve summed over small squares."""

import numpy as np

from palimpsest.models.drift import ring

CHECK = dict(id="2.1", mark="within 1 % in every cell", data=[], licence="none needed", kind="open", expected="under 1 %", levels=["quick"], minutes=0.5)


def run(level, data):
    rng = np.random.default_rng(3)
    crown, u, cell, big, n = rng.random((7, 7, 2)) * 1e4, np.array([40.0, 150.0]), 100.0, 1000.0, 10
    got = ring((n, n), cell, crown, big, u, np.ones(2))
    step, worst, off = 10.0, 0.0, {}
    at = (np.arange(int(7 * big / step)) + 0.5) * step - 3 * big
    sy, sx = np.meshgrid(at, at, indexing="ij")
    inside = (sx > 0) & (sx < big) & (sy > 0) & (sy < big)
    row, col = ((sy + 3 * big) // big).astype(int), ((sx + 3 * big) // big).astype(int)
    for k in range(2):
        source = np.where(inside, 0.0, crown[row, col, k] / 1e4)
        for j, i in ((0, 0), (0, 9), (5, 5), (9, 3)):
            total = 0.0
            for oy in (12.5, 37.5, 62.5, 87.5):
                for ox in (12.5, 37.5, 62.5, 87.5):
                    r2 = (sx - i * cell - ox) ** 2 + (sy - j * cell - oy) ** 2
                    total += (source / (np.pi * u[k] ** 2) / (1 + r2 / u[k] ** 2) ** 2).sum() * step**2 / 16
            off[f"reach {u[k]:g} m, cell {j},{i}"] = abs(got[j, i, k] / total - 1)
    worst = max(off.values())
    return dict(value=float(worst), unit="largest error", n=len(off), passed=worst < 0.01, parts={k: float(v) for k, v in off.items()}, note="the curve is weald's; whether trees seed so is weald's card")
