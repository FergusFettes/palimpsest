"""What matters at Rannoch without deer: seven guesses, each at two ends, 64 of the 128 combinations, a seed to each, on weald's preset for boxes (single trees), plantations on peat drained.
The seventh's end is the product of the other six, so an effect is mixed only with terms of six guesses, and a pair with terms of five.
nodeer.py one N [YEARS]     run N, 0 to 63; to $RANNOCH/nodeer/N.npz
nodeer.py tell [YEAR]       tree-lib's reports/rannoch-no-deer.md"""

import json
import os
import sys
import time
from itertools import combinations
from pathlib import Path

import numpy as np

os.environ |= {"BRACKEN": "nobog", "SINGLE": "1", "STORMS": "1", "START": "fair", "BOXES": "1", "DRAINED": "1"}
ENDS = {"seedlings": ("hill", "lowland"), "plants_hold": (0, 1), "tree_line": (-1.0, 1.0), "outside_seed": (1 / 3, 3.0), "bog_trees": (0.0, 0.1), "growth": (0.7, 1.4), "entry": ("low", "high")}
SAY = {"seedlings": "seedling stage: hill to lowland end", "plants_hold": "ground plants hold seedlings back: off to on", "tree_line": "tree line: mild to hard", "outside_seed": "seed from outside: a third to three times", "bog_trees": "trees on bog: none to thin", "growth": "growth pace: 0.7 to 1.4", "entry": "young trees a seed gives: low to high count"}
FORECAST = {"entry": 7, "growth": 7, "seedlings": 6, "bog_trees": 4, "tree_line": -4, "plants_hold": -2, "outside_seed": 1}  # points of wooded share at 100 years, written before the runs
YEARS = (0, 25, 50, 75, 100, 125, 150, 175, 200)
X = np.array([[1 if i >> j & 1 else -1 for j in range(6)] for i in range(64)])
X = np.c_[X, X.prod(1)]


def setting(i):
    return {k: v[int(X[i, j] > 0)] for j, (k, v) in enumerate(ENDS.items())}


def one(i, years=100):
    import futures as F
    from what import lay

    v, t0 = setting(i), time.time()
    F.STAGE, F.HOLDS, F.LINE, F.ENTRY = v["seedlings"], bool(v["plants_hold"]), v["tree_line"], v["entry"]
    used = lay(dict(seedling_years=6.0, hainich=0, seed_reach=1, hard_shade=0, bog_trees=v["bog_trees"], peat_m=1.0, one_day=0, growth=v["growth"]))
    F.seedlings_stand()
    F.by_seed()
    F.rules.TODAY |= {"storm_spread": 0.25}
    F.drained()
    F.preset()
    F.bracken_held(False)
    start = list(F.begun(F.BOX, 4000 + i, "mapped", 0))
    start[4] = start[4] * v["outside_seed"]
    r = F.one(F.BOX, 4000 + i, "mapped", tuple(start), 0, years)
    if not used:
        raise SystemExit("the growth pace was not laid")
    out = F.HOME / "nodeer"
    out.mkdir(parents=True, exist_ok=True)
    keep = [int(np.flatnonzero(r["years"] == y)[0]) for y in YEARS if y <= years]
    head = json.loads(str(r["head"])) | {"setting": v, "n": i, "took_s": round(time.time() - t0)}
    np.savez_compressed(out / f".{i}.part.npz", **{k: r[k] for k in ("taxa", "open", "wood", "bog", "height", "was", "full")}, years=r["years"][keep], cover=r["cover"][keep].astype("f2"), tall=r["tall"][keep].astype("f4"), basal=r["basal"][keep].astype("f4"), kinds=r["kinds"][keep].astype("f4"), head=json.dumps(head))
    (out / f".{i}.part.npz").rename(out / f"{i}.npz")
    o = r["open"]
    print(f"{i}: {json.dumps(v)} wooded " + ", ".join(f"{y} y {100 * (r['cover'][k][o] >= 0.2).mean():.1f}" for y, k in zip(YEARS, keep, strict=False)) + f"; {time.time() - t0:.0f} s", flush=True)


def tell(at=100):
    from futures import HOME

    n, names, k = len(ENDS), list(ENDS), YEARS.index(at)
    y, wood, full = {q: [] for q in ("open", "off peat", "on peat", "over 450 m")}, [], []
    for i in range(64):
        with np.load(HOME / f"nodeer/{i}.npz") as z:
            on, o, b = z["cover"][: k + 1] >= 0.2, z["open"], z["bog"].astype(bool)
            for q, where in (("open", o), ("off peat", o & ~b), ("on peat", o & b), ("over 450 m", o & (z["height"] >= 450))):
                y[q].append(100 * on[:, where].mean(1))
            wood.append(z["basal"][k][(z["was"] >= 0) & (z["was"] < 2) & ~b].mean())
            full.append(z["full"].max())
    y, wood = {q: np.array(v) for q, v in y.items()}, np.array(wood)
    terms = {c: X[:, list(c)].prod(1) for m in (1, 2, 3) for c in combinations(range(n), m)}  # 7, 21 and 35: all 63 there are

    def effects(v):
        e = {c: 2 * (t * v).mean() for c, t in terms.items()}
        return e, np.sqrt(np.mean([q**2 for c, q in e.items() if len(c) == 3]))

    v = y["open"][:, k]
    (effect, error), whole = effects(v), v.var()
    off, on, old = (effects(q) for q in (y["off peat"][:, k], y["on peat"][:, k], wood))
    out = ["# What moves Rannoch's new wood when there are no deer", "", f"64 runs of {at} years, seven guesses at two ends, a seed each: weald's preset for boxes, single trees, mapped peat with plantations drained, no deer. % of open ground with a fifth or more under crowns. An effect is the mean over the other six guesses; its error comes from the terms of three guesses. Most stands without a place left in any year: {100 * max(full):.2f} %.", "",
           f"Mean {v.mean():.1f} %, from {v.min():.1f} to {v.max():.1f}; off peat {y['off peat'][:, k].mean():.1f}, on peat {y['on peat'][:, k].mean():.1f}, over 450 m {y['over 450 m'][:, k].mean():.1f}. Today's native wood off peat {wood.mean():.0f} m2/ha, from {wood.min():.0f} to {wood.max():.0f}.", "",
           "| guess | moves the wooded share by, points | forecast | share of all the spread % | off peat | on peat | today's native wood, m2/ha |", "|" + "---|" * 7]
    for j in sorted(range(n), key=lambda j: -abs(effect[j,])):
        out.append(f"| {SAY[names[j]]} | {effect[j,]:+.1f} | {FORECAST[names[j]]:+g} | {100 * effect[j,] ** 2 / 4 / whole:.0f} | {off[0][j,]:+.1f} | {on[0][j,]:+.1f} | {old[0][j,]:+.1f} |")
    out.append(f"| error of any | {error:.1f} | | | {off[1]:.1f} | {on[1]:.1f} | {old[1]:.1f} |")
    pairs = sorted((c for c in effect if len(c) == 2 and abs(effect[c]) > 3 * error), key=lambda c: -abs(effect[c]))
    out += ["", "Pairs that move it beyond three errors: " + ("; ".join(f"{names[a]} with {names[b]} {effect[a, b]:+.1f}" for a, b in pairs) or "none") + ".", "", "## The hill through time, %", "", "| | " + " | ".join(map(str, YEARS[: k + 1])) + " |", "|" + "---|" * (k + 2)]
    for q, v in y.items():
        out.append(f"| {q} | " + " | ".join(f"{a:.1f}" for a in v.mean(0)) + " |")
    text = "\n".join(out) + "\n\nThe ends are guesses, not measured bounds: a wider end would look to matter more. Pine carries too much trunk for its crown in closed wood (weald's own finding, 26 December). A trial of our rules, checked against no real hill.\n"
    (Path(os.environ["TO"]) if "TO" in os.environ else Path(os.environ["REPORTS"]) / "rannoch-no-deer.md").write_text(text)
    print(text)


if __name__ == "__main__":
    one(int(sys.argv[2]), *map(int, sys.argv[3:])) if sys.argv[1] == "one" else tell(*map(int, sys.argv[2:]))
