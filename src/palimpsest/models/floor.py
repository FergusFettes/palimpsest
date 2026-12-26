"""weald's ground plants as the deer's grass and heather, month by month: they grow by light, water and soil, and what is eaten is gone from them.
The trees step without them: they take light from the trees and give nothing back."""

from __future__ import annotations

import jax.numpy as jnp
import numpy as np
from weald.processes import ground_layer
from weald.run import recipe
from weald.run.runner import make

from .trees import REACH, BoardGround

SETTLE = 30  # years the plants have had before the first deer, wights' own
EATEN = ("grass", "wet_grass"), ("dwarf_shrub",)  # what makes up a deer's grass, live and dead, and its heather; bracken is not eaten
WORTH_DEAD, WORTH_HEATHER, WORTH_GRASS = 0.3, 0.45, 0.45  # digestible share where none stands, wights' own


class Floor:
    def __init__(self, grid, classes, fields, seed, wet, bramble=False, stands=1):
        """bramble: it grows among them. It is not eaten and takes no light from young trees; its cover alone is told."""
        self.ground, self.seed = BoardGround(grid, classes, fields, stands), seed
        self.runner = make(recipe.load("forclim-like"), self.ground, seed_rain=0.0, **({"chunk": 1} if self.ground.yearly else {}), dispersal="two_dt", support_m=REACH, disturbance="reset", n_bins=10,
                           bin_move="mean", wet_rule="limits" if wet else "weald", ground_layer="simple", **({"ground_kinds": "ground5"} if bramble else {}), ground_step="months", ground_fields=("live", "growth", "cover"))
        names = list(self.runner.model.gl_names)
        self.grass, self.heather = ([names.index(k) for k in kinds] for kinds in EATEN)
        self.bramble = names.index("bramble") if bramble else None
        self.thorns = None  # the bramble cover of each stand, by month of the year
        self.state = self.runner.init_state(-SETTLE)
        self.lay(fields)

    def settle(self):
        for y in range(-SETTLE, 0):
            for m in range(12):
                self._month(y, m, 1.0)

    def lay(self, fields):
        """The ground and the light of the trees as last told."""
        self.ground.lay(fields)
        self.frac = np.asarray(self.ground.now["site_fraction"], float)
        self.state = self.state | {"frac": jnp.asarray(self.frac), "gl_floor": jnp.asarray(np.asarray(fields["floor_light"], float))}
        self.runner._gm_f = (None,)  # weald keeps a year's fields; these may be new

    def _month(self, y, m, much):
        self.state, table = self.runner.ground_month(self.state, m, y, seed=self.seed, much=much)
        if self.bramble is not None:
            self.thorns = np.zeros((12, *self.frac.shape)) if self.thorns is None else self.thorns
            self.thorns[m] = np.clip(np.asarray(table["cover"], float)[..., self.bramble], 0, 1)
        return table

    def _cells(self, x):
        """kg a ha of cell from kg a ha of each habitat."""
        return (np.asarray(x, float) * self.frac[..., None]).sum(-2)

    def burn(self, burned):
        """Fires over these shares of each habitat take of each plant what weald says they do."""
        share = np.repeat(np.asarray(burned, float), self.ground.stands, 2)
        self.state = ground_layer.burn(self.state, jnp.asarray(share, self.state["gl_live"].dtype), self.runner.model.gl)

    def held(self):
        """Live grass, dead grass and heather, kg a ha of cell."""
        live, dead = self._cells(self.state["gl_live"]), self._cells(self.state["gl_dead"])
        return np.stack([live[..., self.grass].sum(-1), dead[..., self.grass].sum(-1), live[..., self.heather].sum(-1)], -1)

    def put(self, stock):
        """What the deer left of the three is what stands; each kind of grass is left in the share it had."""
        live, dead = self._cells(self.state["gl_live"]), self._cells(self.state["gl_dead"])
        for of, kinds, now in ((live, self.grass, stock[..., 0]), (dead, self.grass, stock[..., 1]), (live, self.heather, stock[..., 2])):
            of[..., kinds] *= (now / np.maximum(of[..., kinds].sum(-1), 1e-30))[..., None]
        self.state = self.runner.set_ground(self.state, live, dead)

    def live(self, month, much):
        """One month from what stands: growth, the share lost and what a mouthful is worth, each by live grass, dead grass and heather.
        much: how good a year it is, for ground whose own years are all alike; where each has its own warmth and water that is told already."""
        much = 1.0 if self.ground.yearly else much
        was = self._cells(self.state["gl_dead"])
        t = self._month(*divmod(month, 12), much)
        grow, gone, rotted = (self._cells(t[k]) for k in ("growth", "to_dead", "decayed"))
        on = self._cells(t["live"]) + gone  # what stood with the month's growth, before the loss
        share = lambda a, b, none: np.where(b > 1e-9, a / np.maximum(b, 1e-30), none)  # noqa: E731
        of = lambda x, kinds: x[..., kinds].sum(-1)  # noqa: E731
        worth = lambda k, w, kinds: of(self._cells(t[k] * w), kinds)  # noqa: E731
        stood, dead = np.asarray(t["live"]) + np.asarray(t["to_dead"]), np.asarray(t["dead"])
        g, h = self.grass, self.heather
        growth = np.stack([of(grow, g), np.zeros(self.frac.shape[:2]), of(grow, h)], -1)
        loss = np.stack([share(of(gone, g), of(on, g), 0.0), share(of(rotted, g), of(was + gone, g), 0.0), share(of(gone, h), of(on, h), 0.0)], -1)
        digest = np.stack([share(worth("digest_live", stood, g), of(on, g), WORTH_GRASS), share(worth("digest_dead", dead, g), of(self._cells(dead), g), WORTH_DEAD),
                           share(worth("digest_live", stood, h), of(on, h), WORTH_HEATHER)], -1)
        return growth, np.minimum(loss, 0.95), np.clip(digest, 0.15, 0.85)

    def keep(self):
        return {k: np.array(v) for k, v in self.state.items() if k.startswith("gl_") and k not in ("gl_floor", "gl_month")}

    def load(self, kept):
        self.state = self.state | {k: jnp.asarray(v) for k, v in kept.items()}
