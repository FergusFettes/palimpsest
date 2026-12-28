"""Compare stand reconstructions under paired future draws on one unchanged island."""

import numpy as np

from palimpsest.build import VERSIONS, build
from palimpsest.compare import measure
from palimpsest.models.trees import I
from palimpsest.models.zoom import INTERVAL
from palimpsest.parts import YEAR

WORLD = dict(world="island", size=32, model="light", disturbance="none", deer=-1,
             scientific=True, precision="float64", exchange_years=1)
LIFTS = {"intact": None, "short": 10, "long": INTERVAL}
GROW_YEARS = 20


def island(seed):
    world = build(WORLD | {"seed": seed})
    return world, next(part for part in world.parts if part.name == "trees")


def grow(seed):
    world, trees = island(seed)
    area = np.asarray(trees.trees["frac"]) * world.grid.cell_m**2 * [not c.treeless for c in trees.classes]
    vigour = trees.vigour()
    crowns = np.zeros_like(vigour)
    for species in ("birch", "oak"):
        i = trees.taxa.index(species)
        crowns[..., i] = 0.2 * area * (vigour[..., i] >= 0.1)
    trees.open(crowns, 60)
    world.show(trees)
    world.advance(GROW_YEARS * YEAR)
    return trees


def branch(original, seed, future, lift, remove_birch, years):
    world, trees = island(seed)
    # Keep even the habitat allocation. Only the sizes inside each stand are unknown.
    crowns = original._raw_now()[..., I["ca"]]
    if lift == "intact":
        trees.take(original)
    else:
        trees.open(crowns, LIFTS[lift])
    target = crowns.sum(axis=2)
    if remove_birch:
        keep = np.ones_like(target)
        keep[..., trees.taxa.index("birch")] = 0
        trees.scale(keep)
        target *= keep
    world.show(trees)
    if target.sum() <= 0:
        raise ValueError("empty reference forest")
    mismatch = float(np.abs(trees.crown_m2() - target).sum() / target.sum())
    # The island and the rounding of stems stay fixed across future draws.
    trees.seed = future
    observations = []
    for year in years:
        if year:
            world.advance(year * YEAR)
        values = measure(world)
        observations.append(dict(year=year, cover_pct=values["cover"], basal_m2_ha=values["basal"], stems_ha=values["stems"]))
    return dict(island=seed, future=future, lift=lift, remove_birch=remove_birch,
                opening_relative_error=mismatch, observations=observations)


def run(seeds=(1, 2, 3), futures=(101, 102), years=(0, 1, 10)):
    rows = []
    for seed in seeds:
        original = grow(seed)
        for remove in (False, True):
            for lift in LIFTS:
                for future in futures:
                    rows.append(branch(original, seed, future, lift, remove, years))
    return dict(status="building", versions=VERSIONS, world=WORLD, grow_years=GROW_YEARS, intervals=LIFTS, rows=rows)
