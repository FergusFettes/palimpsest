"""Fires of many years on real ground under a cover held fixed, against Britain's records. Run: uv run python tools/fire_record.py

Written before the first run, with every constant in models/fire.py already set. None may be changed to suit what comes out.

                                     expected here                         England, 2009-10 to 2020-21 (Forestry Commission 2023)
  Open upland, fires under 1 ha      60 to 90 %                            91.8 % of upland wildfires
  Open upland, fires of 50 ha up     under 2 %                             about 2 %
  Open upland, mean fire             1 to 5 ha                             8 ha (20,000 ha in 2,494 fires)
  Months                             April burns most, more than July;      April 32 %, July 22 %, June 13 %; October to
                                     November to January under 5 %         January under 1 %
  Worst year over median year        over 5 *                               about 5.7 (25,748 ha, 2,240 to 6,152 usual)
  Broadleaf against open             under a tenth of the area a km²       900 ha of broadleaf, 28,900 of heath and bog
  Pine against broadleaf             more                                  2,400 ha of conifer, 900 of broadleaf
  Dry Humber against wet Lakes       more than twice the area a km²        no figure used

* Not comparable after all: the record is a whole country's, and most years one 10 km square has next to no fire.

Kept aside, unopened until this has run: the Scottish fire service's wildfire records (Scottish Government). Expected of it: the size
shares above hold there too, and spring burns more than summer.

What it showed, opened after the figures above were committed. Fires over 0.1 ha by season, model on wet Lakes ground against Scotland
2009-2020: the season is too flat. Nothing was changed.

                 March to May         June to August       November to February
  Open           52 % (record 86 %)   24 % (record 10 %)   18 % (record 4 %)      record: shrubland
  Pine           34 % (record 64 %)   51 % (record 28 %)    5 % (record 2 %)      record: conifers
  Broadleaf      37 % (record 69 %)   46 % (record 31 %)    8 % (record 0 %)      record: broadleaves
It gives no sizes in hectares above 0.1 ha, so the size shares stay untested."""

import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from palimpsest import World
from palimpsest.build import build
from palimpsest.models.fire import Fire
from palimpsest.parts import YEAR, Process

COVERS = {"open": (0.0, 0.0), "pine": (0.9, 0.0), "broadleaf": (0.0, 0.9)}
STARTS, YEARS, SEEDS = 100.0, 200, range(5, 13)


class Still(Process):
    """The ground, and a wood that never changes."""

    name, step, exchange = "still", 1000 * YEAR, 1000 * YEAR
    writes = tuple(Fire.reads)

    def __init__(self, fields):
        self.fields = fields

    def start(self, grid, seed):
        return self.fields

    publish = lambda self: self.fields  # noqa: E731


class Logged(Fire):
    def run(self, t0, t1, fields):
        super().run(t0, t1, fields)
        self.all = [*getattr(self, "all", []), *(f | {"year": t0 // YEAR} for f in self.last)]


def one(job):
    place, cover = job
    w = build(dict(world=place, size=250, disturbance="fire"))
    n, b = COVERS[cover]
    f = {k: np.array(w.board.now(k)) for k in Fire.reads} | {"cover_needle": np.full(w.grid.shape, n), "cover_broad": np.full(w.grid.shape, b)}
    out, book = [], 0
    for s in SEEDS:
        x = World(w.grid, [Still(f), fire := Logged(w.parts[0].classes, STARTS)], seed=s)
        x.advance(YEARS * YEAR)
        out += [q | {"year": q["year"] + YEARS * (s - SEEDS[0])} for q in fire.all]
        book = book + fire.book
    return place, cover, out, book, w.grid.land.sum() * w.grid.cell_ha


def main():
    jobs = [(p, c) for p in ("lakes_fine", "humber_fine") for c in COVERS]
    with ProcessPoolExecutor(3) as pool:
        for place, cover, fires, book, land in pool.map(one, jobs):
            ha, month, year = (np.array([f[k] for f in fires]) for k in ("ha", "month", "year"))
            months = np.bincount(month, ha, 13)[1:] / max(ha.sum(), 1e-9)
            n = YEARS * len(SEEDS)
            each = 100 * np.bincount(year // YEARS, ha, len(SEEDS)) / land / YEARS  # by seed, for the spread
            print(f"{place:12s}{cover:10s} took {100 * book[1] / book[0]:4.1f}% of starts | mean {ha.mean():5.2f} ha, median {np.median(ha):5.2f}, largest {ha.max():6.0f} | under 1 ha {100 * (ha < 1).mean():3.0f}%, "
                  f"1 to 49 {100 * ((ha >= 1) & (ha < 50)).mean():3.0f}%, 50 up {100 * (ha >= 50).mean():4.1f}% | burned a year {100 * ha.sum() / land / n:.3f}%, by seed {each.min():.3f} to {each.max():.3f}")
            print(" " * 22, "area by month %:", *(f"{100 * m:.0f}" for m in months))
            big = np.bincount(month[ha > 0.1], minlength=13)[1:]
            print(" " * 22, "fires over 0.1 ha by month %:", *(f"{100 * m / max(big.sum(), 1):.0f}" for m in big), f"| of those, over 1 ha {100 * (ha > 1).sum() / max(big.sum(), 1):.0f}%")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
