"""The wooded share by number of deer, from futures.py's runs, written to tree-lib's reports/rannoch-futures-curve.md.
uv run --no-sync python tools/rannoch/curve.py"""

from pathlib import Path

import os
import numpy as np
from tell import BOGS, CREDIT, HIGH, TREES, load, say
from tell import WOODED as LEAST

SIX, TWELVE = (0, 1, 2, 3, 4, 5, 7, 10), (0, 2, 3, 5)
FORECAST = {("dry", "", 6): (3.5, {1: 54, 3: 35, 4: 24, 7: 6}), ("dry", "-thin", 6): (3.2, {1: 68, 3: 40, 4: 28, 7: 7}), ("wet", "", 6): (2.3, {1: 19, 3: 8, 4: 4, 7: 0.6}),
            ("wet", "-thin", 6): (2.2, {1: 32, 3: 14, 4: 6, 7: 0.6}), ("dry", "", 12): (2.7, {0: 58, 2: 37, 3: 25, 5: 9}), ("wet", "", 12): (1.7, {0: 22, 2: 9, 3: 5, 5: 1})}  # half at so many deer; % wooded; written before the runs


def share(name):
    r = load("run2", name)
    if r is None:
        raise SystemExit(f"not done: {name}")
    return 100 * (r["cover"][-1][r["open"] & (r["height"] < HIGH)] >= LEAST).mean()


def half(deer, v):
    """Deer a km² at which the share first falls to half of no deer's, straight between the numbers run."""
    v = np.asarray(v) / v[0]
    i = int(np.flatnonzero(v <= 0.5)[0])
    return deer[i - 1] + (deer[i] - deer[i - 1]) * (v[i - 1] - 0.5) / (v[i - 1] - v[i])


def main():
    out = ["# Rannoch: wooded share by number of deer", "", f"% of open ground below {HIGH} m with a fifth or more under crowns after 100 years. Mean of three seeds and their range. Thin trees on bog are a guess; 10 deer is a stand-in for today, not a count.", ""]
    halves = ["## Deer a km² at which the share is half of no deer's", "", "| bog | trees on bog | years to 1.3 m | deer | forecast |", "|" + "---|" * 5]
    out += ["## The curve", "", "| bog | trees on bog | years to 1.3 m | deer | wooded % | of no deer's | forecast % |", "|" + "---|" * 7]
    for (b, k, pace), (point, told) in FORECAST.items():
        deer, tag = (SIX, "") if pace == 6 else (TWELVE, "-pace12")
        v = np.array([[share(f"{s}-{b}{k}{tag}-{d}") for d in deer] for s in (1, 2, 3)])
        for i, d in enumerate(deer):
            out.append(f"| {b} | {k[1:] or 'none'} | {pace} | {d} | {say(v[:, i], 1)} | {v[:, i].mean() / v[:, 0].mean():.2f} | {told.get(d, '')} |")
        halves.append(f"| {b} | {k[1:] or 'none'} | {pace} | {say([half(deer, q) for q in v], 1)} | {point} |")
    more = ["## Three more seeds", "", "Forecast: 5 deer moves by less than the first three seeds' range on every bog.", "", "| bog | trees on bog | deer | seeds 1 to 3 | seeds 4 to 6 | all six | the new mean lies |", "|" + "---|" * 7]
    for b in BOGS:
        for k in TREES.values():
            for d in (2, 5):
                a, c = ([share(f"{s}-{b}{k}-{d}") for s in q] for q in ((1, 2, 3), (4, 5, 6)))
                more.append(f"| {b} | {k[1:] or 'none'} | {d} | {say(a, 1)} | {say(c, 1)} | {say(a + c, 1)} | {'inside' if min(a) <= np.mean(c) <= max(a) else 'OUTSIDE'} the first three's range |")
    text = "\n".join([*out[:4], *halves, "", *more, "", *out[4:], "", "A trial of our rules, checked against no real hill; no tree line in the model; every date too early. Open fault: at 5 deer ground near the box's edge is some 9 points more wooded than like ground inside.", CREDIT]) + "\n"
    (Path(os.environ["REPORTS"]) / "rannoch-futures-curve.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
