"""The deer curve on weald's seedling stage on weald's mended bracken, and how far the mend moved the earlier runs; from futures.py's runs, written to tree-lib's reports/rannoch-futures-stage.md.
uv run --no-sync python tools/rannoch/stage.py"""

import os
from pathlib import Path

import numpy as np

os.environ.setdefault("BRACKEN", "nobog")  # futures.py asks for it by name
from tell import CREDIT, load, say
from tell import WOODED as LEAST

DEER, SEEDS = (0, 1, 2, 3, 5, 7, 10), (1, 2, 3)
FORECAST = {("hill", ""): (8, 5, 2.5, 1, 0.1, 0, 0), ("hill", "-thin"): (10, 6, 3, 1, 0.2, 0, 0), ("lowland", ""): (23, 18, 13, 8, 3, 1, 0.2), ("lowland", "-thin"): (30, 23, 16, 10, 4, 1.2, 0.2)}  # % wooded, written before the runs
HALF = {"hill": 1.4, "lowland": 2.2}
MOVED = {2: 1.0, 5: 1.5, 10: 0.3}  # points of wooded share that the mend adds
HOLDS = {("hill", 0): 4.5, ("hill", 2): 0.3, ("lowland", 0): 12, ("lowland", 2): 5.5}  # % wooded with the ground plants holding seedlings back
BANDS = ((0, 450), (450, 600), (600, 750), (750, 2000))


def wooded(name):
    """% of open ground wooded at the end, all of it and by height, and of today's wood; None while the run is not done."""
    r = load("run3", name)
    if r is None:
        return None
    on, h = r["cover"][-1] >= LEAST, r["height"]
    return [100 * on[r["open"] & w].mean() for w in (h >= 0, *((h >= a) & (h < b) for a, b in BANDS))] + [100 * on[r["wood"]].mean()]


def half(v):
    """Deer a km² at which the share first falls to half of no deer's, straight between the numbers run."""
    v = np.asarray(v) / v[0]
    i = int(np.flatnonzero(v <= 0.5)[0])
    return DEER[i - 1] + (DEER[i] - DEER[i - 1]) * (v[i - 1] - 0.5) / (v[i - 1] - v[i])


def main():
    out, lost = ["# Rannoch on weald's seedling stage, bracken as weald mended it: BEFORE MAR LODGE", "", "Every row with deer waits for wights' mend: these deer bite small pines about three times too often and these small pines grow too fast, by Mar Lodge's counts. The rows without deer stand.", "", "% of all open ground with a fifth or more under crowns after 100 years, mapped peat, tree line on. Mean of the seeds and their range. Bracken creeps 0.4 m a year, needs warmth and leaves shade (weald a95d6a7), and is barred from mapped bog by us (BRACKEN=nobog).", ""], []
    halves = ["## Deer a km² at which the share is half of no deer's", "", "| seedlings | trees on bog | deer | forecast |", "|" + "---|" * 4]
    curve = ["## The curve", "", "| seedlings | trees on bog | deer | seeds | wooded % | of no deer's | forecast % | " + " | ".join(f"{a} to {b} m" if b < 2000 else f"over {a} m" for a, b in BANDS) + " | today's wood still wooded |", "|" + "---|" * (8 + len(BANDS))]
    for (end, k), told in FORECAST.items():
        v = {(s, d): wooded(f"{s}-mapped{k}-{end}-nobog-{d}") for s in SEEDS for d in DEER}
        lost += [f"{s}{k}-{end}-{d}" for (s, d), x in v.items() if x is None]
        none = [v[s, 0][0] for s in SEEDS if v[s, 0]]
        for d, f in zip(DEER, told, strict=True):
            if q := [v[s, d] for s in SEEDS if v[s, d]]:
                q = np.array(q)
                curve.append(f"| {end} | {k[1:] or 'none'} | {d} | {len(q)} | {say(q[:, 0], 1)} | {q[:, 0].mean() / np.mean(none):.2f} | {f} | " + " | ".join(f"{x:.0f}" for x in q[:, 1:].mean(0)) + " |")
        if whole := [[v[s, d][0] for d in DEER] for s in SEEDS if all(v[s, d] for d in DEER)]:
            halves.append(f"| {end} | {k[1:] or 'none'} | {say([half(x) for x in whole], 1)} | {HALF[end]} |")
    held = ["## What the mend did, nothing else changed (6 years to 1.3 m)", "", "| trees on bog | deer | old spread | mended | change, seed by seed | forecast | ranges part |", "|" + "---|" * 7]
    for k in ("", "-thin"):
        for d, f in MOVED.items():
            both = [(wooded(f"{s}-mapped{k}-{d}"), wooded(f"{s}-mapped{k}-nobog-{d}")) for s in SEEDS]
            lost += [f"{s}{k}-nobog-{d}" for s, x in zip(SEEDS, both, strict=True) if None in x]
            if both := [(a[0], b[0]) for a, b in both if a and b]:
                a, b = np.array(both).T
                held.append(f"| {k[1:] or 'none'} | {d} | {say(a, 1)} | {say(b, 1)} | {', '.join(f'{x:+.1f}' for x in b - a)} | {f:+g} | {'yes' if b.min() > a.max() or a.min() > b.max() else 'no'} |")
    holds = ["## Ground plants holding seedlings back, nothing else changed, no trees on bog", "", "| seedlings | deer | without | with | change, seed by seed | forecast | ranges part |", "|" + "---|" * 7]
    for (end, d), f in HOLDS.items():
        both = [(wooded(f"{s}-mapped-{end}-nobog-{d}"), wooded(f"{s}-mapped-{end}-nobog-holds-{d}")) for s in SEEDS]
        if both := [(a[0], b[0]) for a, b in both if a and b]:
            a, b = np.array(both).T
            holds.append(f"| {end} | {d} | {say(a, 1)} | {say(b, 1)} | {', '.join(f'{x:+.1f}' for x in b - a)} | {f} | {'yes' if b.min() > a.max() or a.min() > b.max() else 'no'} |")
    out += [*([f"NOT DONE, {len(lost)}: {', '.join(lost)}", ""] if lost else []), *halves, "", *curve, "", *held, "", *holds, "", "Seedling ends, thin trees on bog and the depth of peat, 1 m, are guesses. Checked against no real hill; every date too early. " + CREDIT + " Peat: Carbon and Peatland 2016, NatureScot, with James Hutton Institute data, Open Government Licence v3.0."]
    (Path(os.environ["REPORTS"]) / "rannoch-futures-stage.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
