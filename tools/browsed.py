"""Deer and trees both ways on a box of real ground: herds held at 0, 2, 5 and 10 a km2, beside each other from one beginning.

browsed.py grow BOX SEED YEARS [stands=4 crowns=crowded]    a grown start of 5 km at 100 m, BOX-100-sSEED, and -q4-crowded after it
browsed.py run BOX SEED YEARS bare|felled [KEY=VALUE ...]    stands and crowns name the start, herds=0,5,10 the herds; one line of json per herd, added to runs/browsed/NAME.jsonl
browsed.py tell NAME ...               young stems against no deer, by herd, the seeds as pairs"""

import json
import sys
import time

import numpy as np
from shock import BOXES

from palimpsest import history, starts
from palimpsest.build import build
from palimpsest.commands import Paint

HERDS, SIDE, CELL = (0, 2, 5, 10), 5000, 100
STRIP, APART = 200, 1000  # m: strips felled through a grown wood, a fifth of it, with seed trees within 400 m of any
TALL = (0, 1.3, 2, 3, 5, 10, 99)  # m


def place(box):
    x, y = (round(v / CELL) * CELL for v in BOXES[box])
    return dict(world="place", box=[x, y, x + SIDE, y + SIDE], size=CELL, precision="float32")


def part(w, name):
    return next(p for p in w.parts if p.name == name)


def strips(grid):
    return np.broadcast_to((np.arange(grid.nx) * CELL) % APART < STRIP, grid.shape) & grid.land


def fell(w):
    for x in range(0, SIDE, APART):
        w.paint(Paint.from_dict(dict(time=w.t, area=dict(shape="outline", points=[[x, 0], [x + STRIP, 0], [x + STRIP, SIDE], [x, SIDE]]), how=dict(mode="clear"))))


def words(args):
    """KEY=VALUE as settings, and the name of the start they ask for beyond the usual one."""
    more = dict(a.split("=") for a in args)
    more = {k: v if k in ("browsing", "floor", "crowns", "shelter", "herds") else float(v) if "." in v else int(v) for k, v in more.items()}
    wood = {k: more.pop(k) for k in ("stands", "crowns") if k in more}
    return more, wood, (f"-q{wood['stands']}" if "stands" in wood else "") + (f"-{wood['crowns']}" if "crowns" in wood else "")


THORNS = (0.2, 0.6)  # cover of bramble: open under the first, thicket over the second


def thickets(w, land):
    """Over the dry stands of some cells: how bramble covers them, how far a cell's stands of one kind differ in it, and the stems over 2 m of each species a hectare of open, middling and thicket stand."""
    t, d = part(w, "trees"), part(w, "deer")
    h, n, _, _ = t.runner.model._elements(t.trees, t.runner.model.live(t.runner.params))
    dry = np.array([not c.treeless for c in t.classes])
    f = (np.asarray(t.trees["frac"], float) * dry)[land]
    c, tall = np.asarray(d.thorns)[land], (np.asarray(n, float) * (np.asarray(h) >= 2))[land].sum(-1)
    at = np.searchsorted(THORNS, c, side="right")
    kinds = (len(f), len(t.kinds), t.stands)
    a, k = f.reshape(kinds), c.reshape(kinds)
    return dict(cover=round(float((f * c).sum() / f.sum()), 3), apart=round(float((a.sum(-1) * (k.max(-1) - k.min(-1))).sum() / a.sum()), 3),
                share=[round(float(f[at == b].sum() / f.sum()), 4) for b in range(3)],
                over2=[[round(float(v), 2) for v in tall[at == b].sum(0) / max(f[at == b].sum() * w.grid.cell_ha, 1e-9)] for b in range(3)])


def look(w, land):
    """Over some of the cells: stems a hectare by species and height, the seedlings, what was bitten; and the deer of the whole box."""
    t, d = part(w, "trees"), part(w, "deer")
    s, h = (w.board.now(k)[land] for k in ("young_stems", "young_height"))
    band = np.searchsorted(TALL, h, side="right") - 1
    stems = [[round(float((s[:, i] * (band[:, i] == b)).sum() / land.sum()), 3) for b in range(len(TALL) - 1)] for i in range(len(t.taxa))]
    return dict(year=w.t // 12, stems=stems, recruits=[round(float(v), 4) for v in w.board.now("recruits")[land].mean(0)], ba=[round(float(v), 4) for v in t.seen["ba"][land].mean(0)],
                bitten=[round(float(v), 4) for v in d.took["browse_lost"][land].mean(0)], through=[round(float(v), 4) for v in d.took["est_scale"][land].mean(0)],
                deer=d.herd.n, culled=d.culled, offer=round(float(d.offer.sum(-1)[land].mean()), 2), eaten=round(float(d.eaten[land].mean()), 2))


def main(what, *args):
    if what == "grow":
        box, seed, years = args[0], int(args[1]), int(args[2])
        _, wood, after = words(args[3:])
        t0, w = time.time(), build(place(box) | dict(seed=seed, deer=-1) | wood)
        w.advance(12 * years)
        print(starts.keep(w, f"{box}-{CELL}-s{seed}{after}"), f"{part(w, 'trees').seen['ba'][w.grid.land].sum(-1).mean():.1f} m2/ha, {time.time() - t0:.0f} s", flush=True)
    elif what == "run":
        box, seed, years, begin = args[0], int(args[1]), int(args[2]), args[3]
        more, wood, after = words(args[4:])
        herds = [int(h) for h in more.pop("herds", ",".join(map(str, HERDS))).split(",")]
        name = "-".join([box, begin, f"s{seed}{after}", *(f"{k}{v}" for k, v in more.items())]).replace("_", "").replace(".", "")
        base = (starts.settings(f"{box}-{CELL}-s{seed}{after}") if begin == "felled" else place(box) | wood) | dict(seed=seed)
        out = history.ROOT / "browsed"
        out.mkdir(exist_ok=True)
        with open(out / f"{name}.jsonl", "a") as f:
            for held in herds:
                t0 = time.time()
                km2 = SIDE**2 / 1e6
                w = build(base | dict(browsing="scottish", held=held, deer=round(1.3 * held * km2)) | more)
                if begin == "felled":
                    fell(w)
                cut = strips(w.grid)
                rows, there = [], {"all": w.grid.land} if begin == "bare" else {"felled": cut, "standing": w.grid.land & ~cut}
                for y in sorted({1, 2, *range(5, years + 1, 5)}):
                    w.advance(12 * y)
                    rows.append({k: look(w, v) | (thickets(w, v) if part(w, "deer").thorns is not None else {}) for k, v in there.items()})
                f.write(json.dumps(dict(name=name, box=box, begin=begin, seed=seed, held=held, more=more, taxa=part(w, "trees").taxa, rows=rows, versions=w.settings["versions"])) + "\n")
                f.flush()
                for k, last in rows[-1].items():
                    print(f"{name} held {held} {k}: over 2 m {sum(sum(s[2:]) for s in last['stems']):.0f}/ha, 1.3 to 3 m {sum(sum(s[1:3]) for s in last['stems']):.0f}, basal area {sum(last['ba']):.1f}, deer {last['deer']}, offer {last['offer']}, eaten {last['eaten']} kg/ha, {time.time() - t0:.0f} s", flush=True)
    else:
        runs = {}
        for n in args:
            for r in map(json.loads, open(history.ROOT / "browsed" / f"{n}.jsonl")):
                runs[r["held"], r["seed"]] = r
        seeds, taxa = sorted({s for _, s in runs}), next(iter(runs.values()))["taxa"]
        for k, row in enumerate(runs[0, seeds[0]]["rows"]):
            for ground, here in row.items():
                if here["year"] < 10:
                    continue
                print(f"year {here['year']}, {ground}")
                at = lambda h, s, b: np.array(runs[h, s]["rows"][k][ground]["stems"])[:, b].sum(1)  # noqa: B023, E731
                for what, b in (("1.3 to 3 m", slice(1, 3)), ("over 2 m", slice(2, None))):
                    none = np.mean([at(0, s, b) for s in seeds], 0)
                    rows = [("all", slice(None)), *((taxa[i], slice(i, i + 1)) for i in np.argsort(-none)[:7] if none[i] > 0.02 * none.sum())]
                    for name, i in rows:
                        share = {h: [at(h, s, b)[i].sum() / max(at(0, s, b)[i].sum(), 1e-9) for s in seeds] for h in HERDS[1:]}
                        print(f"  {what:10s} {name:8s} no deer {none[i].sum():7.1f}/ha" + "".join(f" | {h}: " + " ".join(f"{v:.2f}" for v in x) for h, x in share.items()))


if __name__ == "__main__":
    main(*sys.argv[1:])
