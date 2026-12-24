"""Deer and trees both ways on a box of real ground: herds held at 0, 2, 5 and 10 a km2, beside each other from one beginning.

browsed.py grow BOX SEED YEARS         a grown start of 5 km at 100 m, BOX-100-sSEED
browsed.py run BOX SEED YEARS bare|grown [KEY=VALUE ...]    one line of json per herd, added to runs/browsed/NAME.jsonl
browsed.py tell NAME ...               young stems against no deer, by herd, the seeds as pairs"""

import json
import sys
import time

import numpy as np
from shock import BOXES

from palimpsest import history, starts
from palimpsest.build import build

HERDS, SIDE, CELL = (0, 2, 5, 10), 5000, 100
TALL = (0, 1.3, 2, 3, 5, 10, 99)  # m


def place(box):
    x, y = (round(v / CELL) * CELL for v in BOXES[box])
    return dict(world="place", box=[x, y, x + SIDE, y + SIDE], size=CELL, precision="float32")


def part(w, name):
    return next(p for p in w.parts if p.name == name)


def look(w):
    """Stems a hectare by species and height, leaning on the land; the seedlings; the deer."""
    land, t, d = w.grid.land, part(w, "trees"), part(w, "deer")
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
        base = (starts.settings(f"{box}-{CELL}-s{seed}") if begin == "grown" else place(box)) | dict(seed=seed)
        out = history.ROOT / "browsed"
        out.mkdir(exist_ok=True)
        with open(out / f"{name}.jsonl", "a") as f:
            for held in HERDS:
                t0 = time.time()
                km2 = SIDE**2 / 1e6
                w = build(base | dict(browsing="scottish", held=held, deer=round(1.3 * held * km2)) | more)
                rows = []
                for y in sorted({1, 2, *range(5, years + 1, 5)}):
                    w.advance(12 * y)
                    rows.append(look(w))
                f.write(json.dumps(dict(name=name, box=box, begin=begin, seed=seed, held=held, more=more, taxa=part(w, "trees").taxa, rows=rows, versions=w.settings["versions"])) + "\n")
                f.flush()
                last = rows[-1]
                print(f"{name} held {held}: over 2 m {sum(sum(s[2:]) for s in last['stems']):.0f}/ha, deer {last['deer']}, offer {last['offer']}, eaten {last['eaten']} kg/ha, {time.time() - t0:.0f} s", flush=True)
    else:
        runs = {}
        for n in args:
            for r in map(json.loads, open(history.ROOT / "browsed" / f"{n}.jsonl")):
                runs[r["held"], r["seed"]] = r
        seeds, taxa = sorted({s for _, s in runs}), next(iter(runs.values()))["taxa"]
        for k, row in enumerate(runs[0, seeds[0]]["rows"]):
            print(f"year {row['year']}")
            at = lambda h, s: np.array(runs[h, s]["rows"][k]["stems"])  # noqa: E731, B023
            bare = np.mean([at(0, s) for s in seeds], 0)
            for i in np.argsort(-bare[:, 1:].sum(1))[:7]:
                line = f"  {taxa[i]:8s} no deer: 1.3-3 m {bare[i, 1:3].sum():7.1f}/ha, over 2 m {bare[i, 2:].sum():7.1f}"
                for h in HERDS[1:]:
                    share = [at(h, s)[i, 2:].sum() / max(at(0, s)[i, 2:].sum(), 1e-9) for s in seeds]
                    line += f" | {h}: " + " ".join(f"{v:.2f}" for v in share)
                print(line)


if __name__ == "__main__":
    main(*sys.argv[1:])
