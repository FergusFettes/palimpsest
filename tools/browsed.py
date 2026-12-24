"""Deer and trees both ways on a box of real ground: herds held at 0, 2, 5 and 10 a km2, beside each other from one beginning.

browsed.py grow BOX SEED YEARS         a grown start of 5 km at 100 m, BOX-100-sSEED
browsed.py run BOX SEED YEARS bare|felled [KEY=VALUE ...]    one line of json per herd, added to runs/browsed/NAME.jsonl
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
        t0, w = time.time(), build(place(box) | dict(seed=seed, deer=-1))
        w.advance(12 * years)
        print(starts.keep(w, f"{box}-{CELL}-s{seed}"), f"{part(w, 'trees').seen['ba'][w.grid.land].sum(-1).mean():.1f} m2/ha, {time.time() - t0:.0f} s", flush=True)
    elif what == "run":
        box, seed, years, begin = args[0], int(args[1]), int(args[2]), args[3]
        more = {k: v if k == "browsing" else float(v) if "." in v else int(v) for k, v in (a.split("=") for a in args[4:])}
        name = "-".join([box, begin, f"s{seed}", *(f"{k}{v}" for k, v in more.items())]).replace("_", "").replace(".", "")
        base = (starts.settings(f"{box}-{CELL}-s{seed}") if begin == "felled" else place(box)) | dict(seed=seed)
        out = history.ROOT / "browsed"
        out.mkdir(exist_ok=True)
        with open(out / f"{name}.jsonl", "a") as f:
            for held in HERDS:
                t0 = time.time()
                km2 = SIDE**2 / 1e6
                w = build(base | dict(browsing="scottish", held=held, deer=round(1.3 * held * km2)) | more)
                if begin == "felled":
                    fell(w)
                cut = strips(w.grid)
                rows, there = [], {"all": w.grid.land} if begin == "bare" else {"felled": cut, "standing": w.grid.land & ~cut}
                for y in sorted({1, 2, *range(5, years + 1, 5)}):
                    w.advance(12 * y)
                    rows.append({k: look(w, v) for k, v in there.items()})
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
