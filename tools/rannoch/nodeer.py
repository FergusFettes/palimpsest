"""What matters at Rannoch without deer: six guesses, each at two ends, every combination once, a seed to each, 200 years.
nodeer.py one N [YEARS]     run N, 0 to 63; to $RANNOCH/nodeer/N.npz
nodeer.py tell              tree-lib's reports/rannoch-no-deer.md"""

import json
import os
import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np

os.environ["BRACKEN"] = "nobog"
ENDS = {"seedlings": ("hill", "lowland"), "plants_hold": (0, 1), "tree_line": (-1.0, 1.0), "outside_seed": (1 / 3, 3.0), "bog_trees": (0.0, 0.1), "growth": (0.7, 1.4)}
SAY = {"seedlings": "seedling stage: hill to lowland end", "plants_hold": "ground plants hold seedlings back: off to on", "tree_line": "tree line: mild to hard", "outside_seed": "seed from outside: a third to three times", "bog_trees": "trees on bog: none to thin", "growth": "growth pace: 0.7 to 1.4"}
FORECAST = {"seedlings": (9, 12), "growth": (8, 10), "tree_line": (-4, -8), "plants_hold": (-3.5, -5), "outside_seed": (2, 3), "bog_trees": (1, 5)}  # points of wooded share, 100 and 200 years, written before the runs
YEARS = (0, 25, 50, 75, 100, 125, 150, 175, 200)


def setting(i):
    return {k: v[i >> j & 1] for j, (k, v) in enumerate(ENDS.items())}


def one(i, years=200):
    import futures as F
    from what import lay

    v, t0 = setting(i), time.time()
    F.STAGE, F.HOLDS, F.LINE = v["seedlings"], bool(v["plants_hold"]), v["tree_line"]
    used = lay(dict(seedling_years=6.0, hainich=0, seed_reach=1, hard_shade=0, bog_trees=v["bog_trees"], peat_m=1.0, one_day=0, growth=v["growth"]))
    F.seedlings_stand()
    F.bracken_held(False)
    start = list(F.begun(F.BOX, 3000 + i, "mapped", 0))
    start[4] = start[4] * v["outside_seed"]
    r = F.one(F.BOX, 3000 + i, "mapped", tuple(start), 0, years)
    if not used:
        raise SystemExit("the growth pace was not laid")
    out = F.HOME / "nodeer"
    out.mkdir(parents=True, exist_ok=True)
    keep = [int(np.flatnonzero(r["years"] == y)[0]) for y in YEARS if y <= years]
    head = json.loads(str(r["head"])) | {"setting": v, "n": i, "took_s": round(time.time() - t0)}
    np.savez_compressed(out / f".{i}.part.npz", **{k: r[k] for k in ("taxa", "open", "wood", "bog", "height")}, years=r["years"][keep], cover=r["cover"][keep].astype("f2"), tall=r["tall"][keep].astype("f4"), head=json.dumps(head))
    (out / f".{i}.part.npz").rename(out / f"{i}.npz")
    o = r["open"]
    print(f"{i}: {json.dumps(v)} wooded " + ", ".join(f"{y} y {100 * (r['cover'][k][o] >= 0.2).mean():.1f}" for y, k in zip(YEARS, keep, strict=False)) + f"; {time.time() - t0:.0f} s", flush=True)


def tell():
    from futures import HOME

    n = len(ENDS)
    x = np.array([[1 if i >> j & 1 else -1 for j in range(n)] for i in range(2**n)])
    y, low = [], []
    for i in range(2**n):
        with np.load(HOME / f"nodeer/{i}.npz") as z:
            on, o = z["cover"] >= 0.2, z["open"]
            y.append(100 * on[:, o].mean(1))
            low.append(100 * on[:, o & (z["height"] >= 450)].mean(1))
    y, low, names = np.array(y), np.array(low), list(ENDS)
    terms = {c: np.prod(x[:, list(c)], 1) for m in range(1, n + 1) for c in combinations(range(n), m)}
    out = ["# What moves Rannoch's new wood when there are no deer", "", "64 runs, every combination of six guesses at two ends, a seed each, 200 years, mapped peat, weald's mended bracken barred from bog. % of open ground with a fifth or more under crowns. An effect is the mean over the other five guesses; its error comes from the terms of three guesses and more, so it holds the seeds' chance and what is tangled past pairs.", ""]
    for at in (100, 200):
        k, v = YEARS.index(at), y[:, YEARS.index(at)]
        effect = {c: 2 * (t * v).mean() for c, t in terms.items()}
        error = np.sqrt(np.mean([e**2 for c, e in effect.items() if len(c) > 2]))
        whole = ((v - v.mean()) ** 2).mean()
        out += [f"## At {at} years: mean {v.mean():.1f} %, from {v.min():.1f} to {v.max():.1f}; over 450 m {low[:, k].mean():.1f}", "", f"Error of an effect {error:.1f} points.", "", "| guess | moves the wooded share by, points | forecast | share of all the spread % |", "|" + "---|" * 4]
        for j in sorted(range(n), key=lambda j: -abs(effect[j,])):
            out.append(f"| {SAY[names[j]]} | {effect[j,]:+.1f} | {FORECAST[names[j]][at == 200]:+g} | {100 * effect[j,] ** 2 / 4 / whole:.0f} |")
        pairs = sorted((c for c in effect if len(c) == 2 and abs(effect[c]) > 3 * error), key=lambda c: -abs(effect[c]))
        out += ["", "Pairs that move it beyond three errors: " + ("; ".join(f"{names[a]} with {names[b]} {effect[a, b]:+.1f}" for a, b in pairs) or "none") + ".", ""]
    out += ["## The hill through time, %", "", "| | " + " | ".join(map(str, YEARS)) + " |", "|" + "---|" * (len(YEARS) + 1)]
    for name, pick in (("all 64", np.ones(64, bool)), ("hill end, plants hold", (x[:, 0] < 0) & (x[:, 1] > 0)), ("hill end, plants do not", (x[:, 0] < 0) & (x[:, 1] < 0)), ("lowland end, plants hold", (x[:, 0] > 0) & (x[:, 1] > 0)), ("lowland end, plants do not", (x[:, 0] > 0) & (x[:, 1] < 0))):
        out.append(f"| {name} | " + " | ".join(f"{q:.1f}" for q in y[pick].mean(0)) + " |")
    text = "\n".join(out) + "\n\nThe ends are guesses, not measured bounds: a wider end would look to matter more. Closed old wood overfills in this weald (its own finding, 26 December), so read the new wood, not today's. A trial of our rules, checked against no real hill.\n"
    Path("rannoch-no-deer.md").expanduser().write_text(text)
    print(text)


if __name__ == "__main__":
    one(int(sys.argv[2]), *map(int, sys.argv[3:])) if sys.argv[1] == "one" else tell()
