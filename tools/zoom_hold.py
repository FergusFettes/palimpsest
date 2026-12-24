"""A box of the joined history opened at one date and run to a later one that is also filed: at 250 m, and at the history's own 1 km with the same rules.
Run: uv run python tools/zoom_hold.py [place] [years before 1950] [cell_m] [seed] [then|today]"""

import sys
import time
from pathlib import Path

import numpy as np

from palimpsest.build import build
from palimpsest.history import History
from palimpsest.models import zoom
from palimpsest.parts import YEAR

PLACES = {"chilterns": (480_000, 190_000, 490_000, 200_000), "humber": (480_000, 418_000, 490_000, 428_000)}


def main(place="chilterns", start=100, cell=250, seed=1, weather="then", settle=zoom.SETTLE):
    t0, box, start, cell, seed, end = time.time(), PLACES[place], int(start), int(cell), int(seed), int(start) - 100
    h = History(Path("runs/histories/weald-on-wold.npz"))
    w = build(dict(world="place", box=list(box), size=cell, precision="float32", weather="average", seed=seed, deer=-1, past=start - 50 if weather == "then" else None))
    trees = {p.name: p for p in w.parts}["trees"]
    taxa, k, ha = trees.taxa, 1000 // cell, 100.0
    area = np.asarray(trees.trees["frac"], float) * cell**2 * np.array([not c.treeless for c in trees.classes])
    v = trees.vigour()
    want, last = zoom.crowns(h, start, box, taxa), zoom.crowns(h, end, box, taxa)
    ok = np.all([m[..., taxa.index("alder")] < 0.9 * np.maximum(m.sum(-1), 1) for m in (want, last)], 0)  # not the squares of grown bog, whose trees are void
    crown, lost = zoom.share_out(want * ha, area, np.where(v >= 0.1, v, 0))
    trees.open(crown, zoom.INTERVAL)
    lib = trees.runner.lib.arrays(("disp_m", "seed_m2"))
    trees.arriving = trees.ground.seed_in = zoom.seed_around(h, start, box, taxa, w.grid.shape, cell, lib["disp_m"], lib["seed_m2"])
    big = lambda: trees.crown_m2().reshape(10, k, 10, k, -1).sum((1, 3)) / ha  # noqa: E731
    w.advance(settle * YEAR)
    for _ in range(3):  # whole stems and a limit on each step leave a little over
        trees.scale(zoom.back_to(want * ha, trees.crown_m2()))
    off = 100 * np.abs(want - last)[ok].sum(-1).mean() / last[ok].sum(-1).mean()
    print(f"{place}, {start} to {end} BP, {cell} m, seed {seed}, weather of {weather}: {ok.sum()} squares; no ground for {100 * lost[ok].sum() / (want[ok].sum() * ha):.1f}% of crowns; the filed maps differ by {off:.0f}% by square")
    tell(taxa, "at opening", big()[ok], want[ok])
    for y in (25, 50, 100):
        w.advance((settle + y) * YEAR)
        tell(taxa, f"after {y}", big()[ok], last[ok])
    print(f"{time.time() - t0:.0f} s")


def tell(taxa, name, got, filed):
    g, f = got.mean(0), filed.mean(0)
    each = np.abs(got - filed).sum(-1).mean() / filed.sum(-1).mean()
    print(f"  {name:12s} crown {g.sum():5.0f} filed {f.sum():5.0f} m2/ha | mix apart {np.abs(g / g.sum() - f / f.sum()).sum() / 2:.3f} | by square, off {100 * each:.0f}% |",
          " ".join(f"{t} {a:.0f}/{b:.0f}" for t, a, b in zip(taxa, g, f, strict=True) if a > 20 or b > 20), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
