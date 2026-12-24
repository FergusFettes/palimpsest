"""The shock bench: what one written event does to a grown wood, and how it recovers, beside the same wood without it. It cannot say how often events come.
Run: uv run python tools/shock.py grow lakes 1000 1 600 [name]     one start: box, cell in metres, seed, years
     uv run python tools/shock.py run NAME [years]                 every event on one start, kept as runs/shock/NAME.json
     uv run python tools/shock.py tell NAME NAME NAME              the events over several starts, one a seed, as pairs with their range"""

import json
import sys
import time

import numpy as np

from palimpsest import history, starts
from palimpsest.build import build
from palimpsest.commands import Blow, Light
from palimpsest.parts import YEAR

BOXES = {"lakes": (327_000, 507_000), "humber": (480_000, 418_000), "breckland": (582_000, 278_000), "rannoch": (253_270, 749_202)}  # south-west corners of the four 10 km boxes every package shares
DROUGHT = [1976, 1995]
GALE = 40.0  # m/s, one gust over the whole box: about the strongest inland in October 1987, laid on every box alike
FIRE = dict(month=4, dry_days=20, wind=8.0, source=225.0, hours=6.0)  # a spring fire: broadleaves in leaf do not carry one
EVENTS = {"none": {}, "drought": {"lived": DROUGHT}, "winter 1963": {"lived": [1963]}, "gale": {"gust": GALE}, "drought and fire": {"lived": DROUGHT, "fire": FIRE}}
AT = (1, 2, 3, 5, 10, 20, 30)


def grow(box, cell, seed, years, name=""):
    t0, cell, name = time.time(), int(cell), name or f"{box}-{cell}-s{seed}"
    x, y = (round(v / cell) * cell for v in BOXES[box])  # cells follow the national grid
    w = build(dict(world="place", box=[x, y, x + 10_000, y + 10_000], size=cell, precision="float32", seed=int(seed), deer=-1))
    w.advance(int(years) * YEAR)
    print(starts.keep(w, name), look(w)["ba"], f"m2/ha, {time.time() - t0:.0f} s")


def look(w) -> dict:
    trees = next(p for p in w.parts if p.name == "trees")
    s, land = trees._see(), w.grid.land
    each = s["ba"][land].mean(0)
    return dict(ba=round(float(each.sum()), 3), cover=round(float(s["cover"][land].mean()), 4), stems=round(float(s["stems"][land].mean()), 1), cells=np.round(s["ba"].sum(-1)[land], 3).tolist(), by={t: round(float(v), 3) for t, v in zip(trees.taxa, each, strict=True)})


def burn(w, how) -> dict:
    """Light one fire where needles are thickest; the next cell if that one will not carry it."""
    f, c = w.board.now("cover_needle"), w.grid.cell_m
    for k in np.argsort(-np.where(w.grid.land, f, -1), axis=None)[:50]:
        j, i = divmod(int(k), w.grid.nx)
        if (e := w.light(Light(w.t, ((i + 0.5) * c, (j + 0.5) * c), how)))["ok"]:
            return e["did"]
    return {"ha": 0.0, "why": e["reason"]}


def run(name, years=30):
    t0, out, base = time.time(), {}, starts.settings(name) | {"seed": starts.head(name)["seed"], "deer": -1, "disturbance": "fire", "starts": 0.0}
    for event, how in EVENTS.items():
        w = build(base | {"lived": how.get("lived", [])})
        r = {"at": {0: look(w)}, "did": {}}
        if "gust" in how:
            r["did"] = w.blow(Blow(0, {"gust": how["gust"]}))["did"]
        for y in range(1, int(years) + 1):
            if "fire" in how and y == len(how["lived"]) + 1:
                r["did"] = burn(w, how["fire"])
            w.advance(y * YEAR)
            r["at"][y] = look(w)
        out[event] = r
        print(f"{name} {event}: {r['did']} {time.time() - t0:.0f} s", flush=True)
    path = history.ROOT / "shock" / f"{name}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out))


def tell(*names):
    runs = [json.loads((history.ROOT / "shock" / f"{n}.json").read_text()) for n in names]
    print(f"{len(runs)} starts. Basal area against the same start without the event, % of it: mean (lowest to highest)")
    print(f"{'':18s}" + "".join(f"{f'year {y}':>22s}" for y in AT))
    for event in EVENTS:
        cells = []
        for y in map(str, AT):
            if y not in runs[0]["none"]["at"]:
                continue
            v = [r[event]["at"][y]["ba"] if event == "none" else 100 * (r[event]["at"][y]["ba"] / r["none"]["at"][y]["ba"] - 1) for r in runs]
            cells.append(f"{np.mean(v):.1f} ({min(v):.1f} to {max(v):.1f})")
        print(f"{event + (', m2/ha' if event == 'none' else ''):18s}" + "".join(f"{c:>22s}" for c in cells))
    dry, lit = "drought", "drought and fire"
    kept = [y for y in map(str, AT) if y in runs[0]["none"]["at"] and int(y) > len(DROUGHT)]
    lost = []
    for r in runs:
        a, b = ({y: np.array(r[e]["at"][y]["cells"]) for y in kept} for e in (dry, lit))
        burned = b[kept[0]] < 0.99 * a[kept[0]]  # cells are the smallest ground a fire can be told on: the part of one that burned is less
        lost.append([100 * (b[y][burned].sum() / a[y][burned].sum() - 1) if burned.any() else np.nan for y in kept] + [int(burned.sum())])
    print("the fire alone, against the same droughts, on the cells it thinned:", ", ".join(f"year {y} {np.nanmean(v):.1f} ({np.nanmin(v):.1f} to {np.nanmax(v):.1f})" for y, v in zip(kept, np.array(lost).T)), "| cells", [x[-1] for x in lost], "| ha", [r[lit]["did"].get("ha") for r in runs])
    print("Nothing clears ground by chance in these thirty years, in either arm, so the wood left alone goes on filling up.")
    last = max(runs[0]["none"]["at"], key=int)
    for event in list(EVENTS)[1:]:
        moved = {t: np.mean([r[event]["at"][last]["by"][t] - r["none"]["at"][last]["by"][t] for r in runs]) for t in runs[0]["none"]["at"][last]["by"]}
        print(f"  {event}, year {last}, m2/ha by species:", ", ".join(f"{t} {v:+.2f}" for t, v in sorted(moved.items(), key=lambda x: -abs(x[1]))[:4]))


if __name__ == "__main__":
    {"grow": grow, "run": run, "tell": tell}[sys.argv[1]](*sys.argv[2:])
