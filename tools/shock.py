"""The shock bench: what one written event does to a grown wood, and how it recovers, beside the same wood without it. It cannot say how often events come.
Run: uv run python tools/shock.py grow lakes 1000 1 600 [name]     one start: box, cell in metres, seed, years
     uv run python tools/shock.py run NAME [years]                 every event on one start, kept as runs/shocks/NAME.json
     uv run python tools/shock.py tell NAME NAME NAME              the events over several starts, one a seed, as pairs with their range"""

import json
import sys
import time

import numpy as np

from palimpsest import history, starts
from palimpsest.build import build
from palimpsest.commands import Blow, Light
from palimpsest.models import zoom
from palimpsest.parts import YEAR

BOXES = {"lakes": (327_000, 507_000), "humber": (480_000, 418_000), "breckland": (582_000, 278_000), "rannoch": (253_270, 749_202)}  # south-west corners of the four 10 km boxes every package shares
HISTORY = "weald-on-wold"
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
    void = bog(w)
    print(starts.keep(w, name), look(w)["ba"], f"m2/ha, {100 * void[w.grid.land].mean():.0f}% of the land marked as bog, {time.time() - t0:.0f} s")


def bog(w) -> np.ndarray:
    """Cells whose middle lies in a square of grown bog, by the joined history today. The boxes grow no peat, so their wood there is void: it stands on the rock's own soil."""
    h = history.History(history.ROOT / history.FOLDER / f"{HISTORY}.npz")
    (x0, _, _, y1), c, g = w.settings["box"], h.head["cell_m"], w.grid
    x, y = x0 + (np.arange(g.nx) + 0.5) * g.cell_m, y1 - (np.arange(g.ny) + 0.5) * g.cell_m
    a, b = h.head["west"] + (x[0] - h.head["west"]) // c * c, h.head["north"] - (h.head["north"] - y[0]) // c * c
    rows, cols = ((b - y) // c).astype(int), ((x - a) // c).astype(int)
    taxa = [k["key"][6:] for k in h.head["layers"] if k["key"].startswith("crown_")]
    box = (int(a), int(b - (rows[-1] + 1) * c), int(a + (cols[-1] + 1) * c), int(b))
    return zoom.void(h, (zoom.crowns(h, 0, box, taxa), taxa))[np.ix_(rows, cols)]


def look(w) -> dict:
    trees = next(p for p in w.parts if p.name == "trees")
    s, land = trees._see(), w.grid.land
    each = s["ba"][land].mean(0)
    return dict(ba=round(float(each.sum()), 3), cover=round(float(s["cover"][land].mean()), 4), stems=round(float(s["stems"][land].mean()), 1), cells=np.round(s["ba"].sum(-1)[land], 3).tolist(), by={t: round(float(v), 3) for t, v in zip(trees.taxa, each, strict=True)})


def burn(w, how, void) -> dict:
    """Light one fire where needles are thickest; the next cell if that one will not carry it."""
    f, c = w.board.now("cover_needle"), w.grid.cell_m
    for k in np.argsort(-np.where(w.grid.land & ~void, f, -1), axis=None)[:50]:
        j, i = divmod(int(k), w.grid.nx)
        if (e := w.light(Light(w.t, ((i + 0.5) * c, (j + 0.5) * c), how)))["ok"]:
            return e["did"]
    return {"ha": 0.0, "why": e["reason"]}


def ordinary(w) -> list[int]:
    """The two recorded years most like the usual one here in summer rain and drying and in the warmth of summer and winter. The wood left alone lives them where
    the others live the event: whatever year chance dealt there might itself be a drought."""
    r = next(p for p in w.parts if p.name == "water").record
    of = lambda v, months: np.asarray(v)[:, 0][:, months].mean(1)  # noqa: E731
    summer, winter = slice(3, 9), [11, 0, 1]
    odd = sum(((v - v.mean()) / v.std()) ** 2 for v in (of(r.pr, summer), of(r.pet, summer), of(r.tas, summer), of(r.tas, winter)))
    years = [int(y) for y in np.asarray(r.years)[np.argsort(odd, kind="stable")] if y not in (*DROUGHT, 1963)]
    return years[:2]


def run(name, years=30, only=""):
    """only: one event run again, the others kept as they lie in the file; for the fire arm, whose years before the fire must come out as the drought arm did."""
    path = history.ROOT / "shocks" / f"{name}.json"
    t0, out, base = time.time(), {}, starts.settings(name) | {"seed": starts.head(name)["seed"], "deer": -1, "disturbance": "fire", "starts": 0.0}
    usual = ordinary(build(base))
    if only:
        out = json.loads(path.read_text())
        out["was"] = {**out.get("was", {}), only: out[only]}
    for event, how in EVENTS.items():
        if only and event != only:
            continue
        lived = how.get("lived", [])
        w = build(base | {"lived": lived + usual[len(lived):]})
        void = bog(w)
        r = {"at": {0: look(w)}, "did": {}, "lived": lived + usual[len(lived):], "bog": np.flatnonzero(void[w.grid.land]).tolist()}
        if "gust" in how:
            r["did"] = w.blow(Blow(0, {"gust": how["gust"]}))["did"]
        for y in range(1, int(years) + 1):
            if "fire" in how and y == len(how["lived"]) + 1:
                r["did"] = burn(w, how["fire"], void)
            w.advance(y * YEAR)
            r["at"][y] = look(w)
            if only and y <= len(how["lived"]) and r["at"][y]["cells"] != out["drought"]["at"][str(y)]["cells"]:
                raise ValueError(f"{name}: year {y}, before the fire, is not what it was; run every event again")
        out[event] = r
        print(f"{name} {event}: {r['did']} {time.time() - t0:.0f} s", flush=True)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out))


def tell(*names):
    runs = [json.loads((history.ROOT / "shocks" / f"{n}.json").read_text()) for n in names]
    n, marked = len(runs[0]["none"]["at"]["0"]["cells"]), runs[0]["none"]["bog"]
    print(f"{len(runs)} starts, {100 * len(marked) / n:.0f}% of the land marked as grown bog, where the wood is void. Basal area against the same start without the event, % of it: mean (lowest to highest)")
    dry = np.setdiff1d(np.arange(n), marked)
    for what, on in (("the whole box", np.arange(n)), *([("off the bog", dry)] if len(marked) and len(dry) else [])):
        print(what)
        table(runs, on)
    fires(runs)
    last = max(runs[0]["none"]["at"], key=int)
    for event in list(EVENTS)[1:]:
        moved = {t: np.mean([r[event]["at"][last]["by"][t] - r["none"]["at"][last]["by"][t] for r in runs]) for t in runs[0]["none"]["at"][last]["by"]}
        print(f"  {event}, year {last}, m2/ha by species, whole box:", ", ".join(f"{t} {v:+.2f}" for t, v in sorted(moved.items(), key=lambda x: -abs(x[1]))[:4]))


def table(runs, on):
    ba = lambda r, event, y: np.array(r[event]["at"][y]["cells"])[on].mean()  # noqa: E731
    print(f"{'':18s}" + "".join(f"{f'year {y}':>22s}" for y in AT))
    for event in EVENTS:
        cells = []
        for y in map(str, AT):
            if y not in runs[0]["none"]["at"]:
                continue
            v = [ba(r, event, y) if event == "none" else 100 * (ba(r, event, y) / ba(r, "none", y) - 1) for r in runs]
            cells.append(f"{np.mean(v):.1f} ({min(v):.1f} to {max(v):.1f})")
        print(f"{event + (', m2/ha' if event == 'none' else ''):18s}" + "".join(f"{c:>22s}" for c in cells))


def fires(runs):
    """What the fire alone did, on the ground it reached."""
    dry, lit = "drought", "drought and fire"
    kept = [y for y in map(str, AT) if y in runs[0]["none"]["at"] and int(y) > len(DROUGHT)]
    lost = []
    for r in runs:
        a, b = ({y: np.array(r[e]["at"][y]["cells"]) for y in kept} for e in (dry, lit))
        burned = b[kept[0]] < 0.99 * a[kept[0]]  # cells are the smallest ground a fire can be told on: the part of one that burned is less
        lost.append([100 * (b[y][burned].sum() / a[y][burned].sum() - 1) if burned.any() else np.nan for y in kept] + [int(burned.sum())])
    print("the fire alone, against the same droughts, on the cells it thinned:", ", ".join(f"year {y} {np.nanmean(v):.1f} ({np.nanmin(v):.1f} to {np.nanmax(v):.1f})" for y, v in zip(kept, np.array(lost).T)), "| cells", [x[-1] for x in lost], "| ha", [r[lit]["did"].get("ha") for r in runs])
    print("Nothing clears ground by chance in these thirty years, in either arm, so the wood left alone goes on filling up.")


if __name__ == "__main__":
    {"grow": grow, "run": run, "tell": tell}[sys.argv[1]](*sys.argv[2:])
