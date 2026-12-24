"""A box of the joined history opened at one date and run to a later one that is also filed: at 250 m, and at the history's own 1 km with the same rules.
Run: uv run python tools/zoom_hold.py [cell_m] [seed] [years it first grows by itself]"""

import sys
import time
from pathlib import Path

import numpy as np

from palimpsest.build import build
from palimpsest.history import History
from palimpsest.models import zoom
from palimpsest.parts import YEAR

BOX, FROM, TO = (480_000, 190_000, 490_000, 200_000), 100, 0


def main(cell=250, seed=1, settle=150):
    t0 = time.time()
    h = History(Path("runs/histories/weald-on-wold.npz"))
    w = build(dict(world="place", box=list(BOX), size=cell, precision="float32", weather="average", seed=seed, deer=-1))
    trees = {p.name: p for p in w.parts}["trees"]
    taxa, k, ha = trees.taxa, 1000 // cell, 100.0
    area = np.asarray(trees.trees["frac"], float) * cell**2 * np.array([not c.treeless for c in trees.classes])
    v = trees.vigour()
    want = zoom.crowns(h, FROM, BOX, taxa)
    crown, lost = zoom.share_out(want * ha, area, np.where(v >= 0.1, v, 0))
    trees.open(crown, zoom.INTERVAL)
    lib = trees.runner.lib.arrays(("disp_m", "seed_m2"))
    trees.arriving = trees.ground.seed_in = zoom.seed_around(h, FROM, BOX, taxa, w.grid.shape, cell, lib["disp_m"], lib["seed_m2"])
    big = lambda: trees.crown_m2().reshape(10, k, 10, k, -1).sum((1, 3)) / ha  # noqa: E731
    if settle:
        w.advance(settle * YEAR)
        for _ in range(3):  # whole stems and a limit on each step leave a little over
            have = big()
            times = np.where(have > 0, np.clip(want / np.maximum(have, 1e-9), 0, 8), 0)
            trees.scale(times.repeat(k, 0).repeat(k, 1)[:, :, None])
    first = big()
    was, now = want, zoom.crowns(h, TO, BOX, taxa)
    print(f"the filed maps of {FROM} and {TO} BP themselves: by square, off {100 * np.abs(was - now).sum(-1).mean() / now.sum(-1).mean():.0f}%")
    dense = crown.sum(-1)[area > 0] / area[area > 0]
    print(f"{cell} m, seed {seed}: no ground for {100 * lost.sum() / (want.sum() * ha):.1f}% of crowns; most crown on one habitat {dense.max():.1f} times its ground, {100 * (dense > 1.5).mean():.0f}% over 1.5 | {time.time() - t0:.0f} s")
    tell(taxa, "at opening", first, want)
    for y in (25, 50, 100):
        w.advance((settle + y) * YEAR)
        tell(taxa, f"after {y}", big(), zoom.crowns(h, TO, BOX, taxa))
    print(f"{time.time() - t0:.0f} s")


def tell(taxa, name, got, filed):
    g, f = got.mean((0, 1)), filed.mean((0, 1))
    each = np.abs(got - filed).sum(-1).mean() / filed.sum(-1).mean()
    print(f"  {name:12s} crown {g.sum():5.0f} filed {f.sum():5.0f} m2/ha | mix apart {np.abs(g / g.sum() - f / f.sum()).sum() / 2:.3f} | by square, off {100 * each:.0f}% |",
          " ".join(f"{t} {a:.0f}/{b:.0f}" for t, a, b in zip(taxa, g, f, strict=True) if a > 20 or b > 20), flush=True)


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
