"""A box of the joined history opened at one date and run to a later one that is also filed: at 250 m, and at the history's own 1 km with the same rules.
Run: uv run python tools/zoom_hold.py [place] [years before 1950] [cell_m] [seed] [square, for the water of small cells worked by the square kilometre]"""

import sys
import time
from pathlib import Path

import numpy as np

from palimpsest.build import build
from palimpsest.history import History
from palimpsest.models import zoom
from palimpsest.parts import YEAR

PLACES = {"chilterns": (480_000, 190_000, 490_000, 200_000), "humber": (480_000, 418_000, 490_000, 428_000)}


def main(place="chilterns", start=100, cell=250, seed=1, water="", **more):
    more |= {"by_square": True} if water == "square" else {}
    t0, box, start, cell, seed, end = time.time(), PLACES[place], int(start), int(cell), int(seed), int(start) - 100
    h = History(Path("runs/histories/weald-on-wold.npz"))
    w = build(dict(world="place", box=list(box), size=cell, precision="float32", seed=seed, deer=-1, opened={"history": "weald-on-wold", "bp": start}) | more)
    trees = {p.name: p for p in w.parts}["trees"]
    taxa, k, ha = trees.taxa, 1000 // cell, 100.0
    want, last = zoom.crowns(h, start, box, taxa), zoom.crowns(h, end, box, taxa)
    ok = ~zoom.void(h, (want, taxa)) & ~zoom.void(h, (last, taxa))
    big = lambda: trees.crown_m2().reshape(10, k, 10, k, -1).sum((1, 3)) / ha  # noqa: E731
    off = 100 * np.abs(want - last)[ok].sum(-1).mean() / last[ok].sum(-1).mean()
    print(f"{place}, {start} to {end} BP, {cell} m{", water by the square" * (water == "square")}, seed {seed}: {ok.sum()} squares; no ground for {100 * trees.opened['lost']:.1f}% of crowns; the filed maps differ by {off:.0f}% by square")
    tell(taxa, "at opening", big()[ok], want[ok])
    for y in (25, 50, 100):
        w.advance(y * YEAR)
        tell(taxa, f"after {y}", big()[ok], last[ok])
    print(f"{time.time() - t0:.0f} s")


def tell(taxa, name, got, filed):
    g, f = got.mean(0), filed.mean(0)
    each = np.abs(got - filed).sum(-1).mean() / filed.sum(-1).mean()
    print(f"  {name:12s} crown {g.sum():5.0f} filed {f.sum():5.0f} m2/ha | mix apart {np.abs(g / g.sum() - f / f.sum()).sum() / 2:.3f} | by square, off {100 * each:.0f}% |",
          " ".join(f"{t} {a:.0f}/{b:.0f}" for t, a, b in zip(taxa, g, f, strict=True) if a > 20 or b > 20), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
