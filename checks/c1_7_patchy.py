"""1.7 What a fire burns where only a share of the ground can, against fires sent from patch to patch over drawn ground."""

import sys
from pathlib import Path

import numpy as np

from palimpsest.models import fire

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import joined  # noqa: E402

CHECK = dict(id="1.7", mark="within 5 points of the most that burns, at every share and size", data=[], licence="none needed", kind="open", expected="under 4 points; the rule before it 10 to 20", levels=["quick"], minutes=0.6)
PATCH, SHARES = 25.0, (0.3, 0.5, 0.6, 0.65, 0.7, 0.8, 0.9)


def run(level, data):
    parts, plain = {}, []
    for reach in (5, 10, 20, 40):
        true = joined.row(reach, SHARES, first=100_000) ** 2 * SHARES
        n = 2 * int(reach * PATCH / 100 * 1.3) + 5
        round_ = fire.Ellipse(*(np.full((n, n), v) for v in (1.0, 1.0, 0.0, 0.0, 1.0)))
        middle = (n / 2 * 100,) * 2
        ha = [fire.spread(round_, np.full((n, n), p), 100.0, middle, reach * PATCH)[0].sum() * p for p in (*SHARES, 1.0)]
        got = np.array(ha[:-1]) / ha[-1]
        parts |= {f"{reach} patches, {p:.2f} dry": float(g - t) for p, g, t in zip(SHARES, got, true, strict=True)}
        plain += [abs(p**3 * (p >= 0.593) - t) for p, t in zip(SHARES, true, strict=True)]
    worst = max(parts, key=lambda k: abs(parts[k]))
    return dict(value=abs(parts[worst]), unit="share of the most that burns", n=len(parts), baseline=float(max(plain)), passed=abs(parts[worst]) < 0.05, parts=parts,
                note=f"worst at {worst}; baseline is the rule of 22 December, speed as the share and nothing under 0.593")
