"""weald's preset for box runs (weald.run.boxes) as the viewer's trees: each tree by itself, on a patch that speaks for its kind of ground in its cell.
What grows and dies is asked for by the preset's name; no setting of it is repeated here."""

from __future__ import annotations

import jax
import jax.numpy as jnp
import numpy as np
from weald.processes import rates
from weald.run.boxes import REP, boxes

from .trees import SIZES, Trees

ENDS = {"young_end": "middle", "seedling_end": "hill", "bog": "thin"}  # the preset has no default: weald's own main case for young trees, and the two its box runs of today's map name (weald experiments/sun_boxes.py)
FROM_OUTSIDE = 0.05  # of the seed a ripe wood of each kind drops, everywhere: weald's box runs (experiments/lake_district_sun.py, EXT_SEED_SHARE)
MOST_CELLS = 2500  # some 800 MB of trees; ours
EXPOSED = ("dams", "gyc_share")


def preset(pet_form="runs"):
    """weald's settings for a box, and its one-line name with the hash."""
    return boxes(**ENDS, drought_slopes=pet_form, seed_rain=0.0, observe="stand", fit_slots=True)


def exposed(height, facing) -> dict:
    """How windy each cell is (DAMS) and the share of its region's timber growth its height (m) and aspect (degrees) leave, as weald's box runs work them out
    (experiments/lake_district_sun.py, BoxGround). Slope and zone are for hills in the north; ground without an aspect counts as facing north, there too."""
    return {"dams": 16.0 + (height - 400.0) / 100.0, "gyc_share": rates.worrell_share(height, 30.0, facing, 0.0, 16.0)}


class Singles(Trees):
    paints = False  # a painted forest is set down by size class, which these trees have not
    full = 0  # years in which some stand had no place left for a tree

    def __init__(self, *a, pet_form="runs", **k):
        super().__init__(*a, disturbance="storm", pet_form=pet_form, **k)
        self.cfg, self.preset = preset(pet_form)
        self.cfg |= {"representation": REP}
        self.wind = {}
        self.reads = self.reads | dict.fromkeys(EXPOSED, "last")

    def begin(self, fields):
        super().begin(fields)
        self.preset_line = self.runner.settings

    def _usual(self):
        """Young trees come by the seed that lands, so the usual trickle would keep the ground bare for centuries: what weald's box runs send in."""
        crop = FROM_OUTSIDE * np.asarray(rates.counted_crop(self.taxa, self.runner.lib.arrays(("seed_m2",))["seed_m2"]), float)
        return super()._usual() | {"amount": {"seeds": round(float(crop.sum()), 6)}, "mix": {t: float(v) for t, v in zip(self.taxa, crop, strict=True)}}

    def run(self, t0, t1, fields):
        super().run(t0, t1, fields)
        self.full += self.runner.slot_cap_hit

    # ---- a patch's trees, and those of the ground it speaks for ----

    def _speaks(self):
        return np.asarray(self.runner.model.speaks(np.asarray(self.trees["frac"], float)), float)[..., None]

    def _all(self, stems):
        return np.asarray(stems, float) * self._speaks()

    def _patch(self, stems, draw):
        on = np.maximum(self._speaks()[..., 0], 1e-9)
        return np.floor(stems / on + np.random.default_rng([20270101, int(draw)]).random(stems.shape))  # whole trees, right on average

    def _observe(self, state):
        m = self.runner.model
        area = m.stand_area(state["frac"])
        none = jnp.zeros((*area.shape, m.T))
        return m.observe(state, m.live(self.runner.params), none, {"deaths": none}, area, speak=m.speaks(state["frac"]))

    def _has(self, t):
        return bool(((np.asarray(self.trees["n"]) > 0) & (np.asarray(self.trees["tx"]) == t)).any())

    def _trunks(self, at):
        m = self.runner.model
        with jax.enable_x64(self.precision == "float64"):
            h, n, p, _ = m._elements(self.trees, m.live(self.runner.params))
            d = np.asarray(rates.stem_dbh(h, p), float)
        cells = lambda a: np.asarray(a).reshape(self.grid.land.size, -1)[at]  # noqa: E731
        n, d, tx = cells(self._all(n)), cells(d), cells(self.trees["tx"])
        out = np.zeros((len(SIZES), len(self.taxa)))
        np.add.at(out, (np.maximum(np.searchsorted(SIZES, d, side="right") - 1, 0).ravel(), tx.ravel()), n.ravel())
        return out

    def detail(self):
        d = super().detail()
        return d | {"stats": d["stats"] + ([f"{self.full} years with a full stand"] if self.full else [])}

    def state(self):
        return super().state() | ({"storm/full": np.int64(self.full)} if self.full else {})

    def load(self, state):
        super().load(state)
        self.full = int(state.get("storm/full", 0))

    def _kept(self):
        m = self.runner.model
        young = ", ".join(f"{t} {v:.2g}" for t, v in zip(self.taxa, np.asarray(m._young_m2, float), strict=True))
        return (f"{self.preset}. Building: a picture, not a proof. Every tree by itself, on {m.cfg.patch_m2:g} m² that stand for all the ground of one kind in a cell, with room for {m.cfg.slots} trees. "
                f"Young trees of 1.3 m a year for each m² of ripe crown, in the open: {young}. Unless you change it, {100 * FROM_OUTSIDE:g}% of a ripe wood's seed comes in everywhere, as in weald's own box runs. ")

    def notes(self):
        return [*super().notes(), dict(what="weald's settings", status="prior", text=self.preset_line)]



