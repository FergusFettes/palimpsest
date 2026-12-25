"""Does a bitten wood get away when the deer go? 256 stands of 30 m of mixed wood, grown 300 years unbitten, a quarter then cleared; 40 years under herds by plan.
The trees and the yearly passing of offer and bite are our worlds' own (Trees, Deer._greet and _part); only the herd is a number, eating by wights' rule for held herds.
let_go.py SEED [YEARS]    a line of json for each herd and year. HERD=10 (deer a km2) RULE=low|middle|high GRASS=0.3 (open grass round about; the rule knows nothing under 0.2)
The herds' rule was fitted on herds that stood at 1 to 10 deer a km2; a run above 10 is past it and its first line says so."""

import json
import os
import sys

import numpy as np
from weald.ground.synthetic import DEFAULT_CLASSES, SyntheticGround
from wights import browse
from wights.standin import Supply

from palimpsest.models.deer import Deer
from palimpsest.models.ground import TREE_FIELDS
from palimpsest.models.trees import YOUNG, Trees
from palimpsest.parts import YEAR, Grid

SIDE, GROWN, MANY, FITTED = 16, 300, float(os.environ.get("HERD", 10)), 10  # FITTED: the most deer a km2 wights' held rule was fitted on
RULE, GRASS = os.environ.get("RULE", "middle"), float(os.environ.get("GRASS", 0.3))
WOOD = Supply().wood[0]  # kg of grass a ha a year under trees, wights' stand-in
HERDS = {"none": lambda y: 0, "steady": lambda y: MANY, "let go": lambda y: MANY if y < 20 else 0,
         "crash": lambda y: MANY * min(1, 0.2 * 1.2 ** (y % 10)) if y >= 10 else MANY, "crash's mean": lambda y: MANY * (1 if y < 10 else np.mean([min(1, 0.2 * 1.2**k) for k in range(10)]))}


class Herd(Deer):
    def __init__(self, eats):
        self.browsing, self.eats, self.exchange = "scottish", eats, 1
        self.food, self.crowns, self.air = self, None, 0  # stands in for its own pasture: `_greet` lays the offer on it

    def lay(self, crowns, air):
        pass


def main(seed, years=40):
    grid = Grid(SIDE, SIDE, 30.0, np.ones((SIDE, SIDE), bool))
    g = SyntheticGround.sites([{}] * SIDE, patches=SIDE)
    ground = {k: v[0] for k, v in g.forcing(range(0, 1)).items() if k in TREE_FIELDS}
    old = Trees(DEFAULT_CLASSES, browsed=True)
    held = {k: v for k, v in Herd(old.species()).start(grid, seed).items()}
    old.start(grid, seed)
    old.begin(ground | held)
    old.run(0, GROWN * YEAR, ground | held)
    cut = np.random.default_rng([seed, 1]).permutation(SIDE**2).reshape(SIDE, SIDE) < SIDE**2 // 4
    own = getattr(old.runner.model.cfg, "browse", "this weald has none")
    print(json.dumps(dict(seed=seed, deer_km2=MANY, browsing=RULE, grass_round=GRASS, wood_grass=WOOD, rule="past its fit, which stops at 10 deer a km2" if MANY > FITTED else "within its fit, 1 to 10 deer a km2", species=old.taxa, weald_own_browsing=own, ba=round(float(old.seen["ba"].sum(-1).mean()), 1))), flush=True)
    for name, herd in HERDS.items():
        t, d = Trees(DEFAULT_CLASSES, browsed=True), Herd(old.taxa)
        told = d.start(grid, seed)
        t.start(grid, seed)
        t.begin(ground | told)
        t.take(old)
        t.recruits = old.recruits
        t.effect("clear", cut.astype(float), {})
        seen = t.publish()
        for y in range(years):
            d.crowns = seen["cover"]
            d._greet({k: seen[k] for k in YOUNG})
            offer = d.offer.sum(-1)
            d.eaten = np.asarray(browse.taken(np.full(grid.shape, float(herd(y))), offer, d.crowns, WOOD, GRASS, GRASS, browse.HELD[RULE]))
            seedlings = browse.SEEDLING_YEARS * d.came / np.maximum(d.let, 1e-12)
            when = (GROWN + y) * YEAR
            t.run(when, when + YEAR, ground | told)
            d._part(0)  # told at the year's end, so the trees feel it the next year, as in our worlds
            back = (d.took["browse_lost"] * d.offer).sum(-1)
            told = d.publish()
            seen = t.publish()
            s, h = seen["young_stems"], seen["young_height"]
            low, up = (s * (h <= 2)).sum(-1), (s * ((h > 2) & (h <= 8))).sum(-1)
            mean = lambda v, w: round(float(v[w].mean()), 2)  # noqa: E731
            print(json.dumps(dict(seed=seed, herd=name, year=y + 1, deer=round(float(herd(y)), 1), offer=mean(offer, ...), offer_cut=mean(offer, cut), eaten=mean(d.eaten, ...), split_off=round(float(np.abs(back - d.eaten).max()), 6),
                                  over=round(float((d.eaten - offer).max()), 6), seedlings=mean(seedlings.sum(-1), cut), recruits=mean(seen["recruits"].sum(-1), cut), low_cut=mean(low.sum(-1), cut), up_cut=mean(up.sum(-1), cut),
                                  low_old=mean(low.sum(-1), ~cut), up_old=mean(up.sum(-1), ~cut), up_by=dict(zip(t.taxa, np.round(up[cut].mean(0), 1).tolist())), ba_cut=mean(seen["basal_area"], cut))), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]), *(int(a) for a in sys.argv[2:]))
