"""1.1 How much more burns as the ground dries by little steps, with everything else alike."""

import numpy as np

from palimpsest.models.fire import OPEN, Weather, ellipses, spread

CHECK = dict(id="1.1", mark="no step of 5 points in the share of dry ground adds over 15 % of what burns when all is dry", data=[], licence="none needed", kind="open",
             expected="fails: about 36 % at once between 0.55 and 0.60, where a cell is first held to join up", levels=["quick"], minutes=0.5)


def run(level, data):
    n, cell = 80, 100.0
    mix = np.zeros((n, n, 3))
    mix[..., OPEN] = 1
    shape = ellipses(mix, np.zeros((n, n)), np.zeros((n, n)), Weather(3, 14, 15.0, 2.0, 6.0, 225.0))
    dry = np.round(np.arange(0.2, 1.001, 0.05), 2)
    minutes = 2500 / float((shape.a + shape.c)[0, 0])
    ha = np.array([(spread(shape, np.full((n, n), p), cell, (4000.0, 4000.0), minutes)[0] * p).sum() for p in dry])
    ha = ha / ha[-1]
    step = np.diff(ha)
    k = int(step.argmax())
    return dict(value=float(step[k]), unit="share of the most that burns", n=len(step), passed=float(step[k]) < 0.15, parts={f"{p:.2f} dry": float(v) for p, v in zip(dry, ha, strict=True)},
                note=f"largest step from {dry[k]:.2f} to {dry[k + 1]:.2f}. Were speed alone to fall evenly with the share, the largest step would be {float(np.diff(dry**3).max()):.2f}")
