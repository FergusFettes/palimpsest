"""Rannoch's runs with every tree by itself (weald's individuals, as in the Arran runs) in place of ten size classes: each kind of ground of a hectare is one patch of 900 m2 that speaks for all of it.
A run starts from the very trees the size classes start from, whole trees by chance. futures.py run ... with SINGLE=1."""

import jax
import jax.numpy as jnp
import numpy as np

from palimpsest import build as builder
from palimpsest.models import trees as rules
from weald.processes.registry import get

PATCH, SLOTS = 900.0, 1536  # weald's own bench (stands_cell.py, 8f73784)
HEIGHTS = np.array([1.35, 1.6, 2.0, 2.5, 3.2, 4.0, 6.0, 10.0, 18.0])  # m, between the ten sizes the others are told of


class Singles(rules.Trees):
    full = None  # share of the wooded patches with no place left, by year

    def begin(self, fields):
        kept = self.cfg
        self.cfg = {k: v for k, v in kept.items() if k not in ("n_bins", "bin_move")} | dict(representation="individuals", patch_m2=PATCH, slots=SLOTS, vigour_sd=0.1)
        super().begin(fields)
        self.cfg = kept | {"slots": SLOTS}
        self.full, self._places = [], jax.jit(lambda s: (((s["n"] > 0).all(-1) & (s["frac"] > 0)).sum(), (s["n"] > 0).any(-1).sum()))

    def take(self, other):
        """Set down the size classes' trees one by one."""
        old = {k: np.asarray(v, float) for k, v in other.trees.items() if k in ("n", "h", "d")}
        self.trees, self.acts = self.runner.init_state(0), 0
        speaks = np.maximum(np.asarray(self.runner.model.speaks(self.trees["frac"]), float), 1e-9)
        rng, put = np.random.default_rng([20261226, self.seed]), np.zeros(len(self.taxa))
        for t in np.flatnonzero(old["n"].any((0, 1, 2, 4))):
            for k in np.flatnonzero(old["n"][:, :, :, t].any((0, 1, 2))):
                n = old["n"][:, :, :, t, k]
                h, d = ((old[q][:, :, :, t, k] * n).sum() / n.sum() for q in ("h", "d"))
                stems = np.floor(n / speaks + rng.random(n.shape))
                self.trees, moved = self.runner.plant(self.trees, self.taxa[t], stems, float(h), dbh=float(d), seed=int(rng.integers(2**31)))
                put[t] += float((np.asarray(moved, float).sum(-1) * speaks).sum())
        self.ledger = {k: np.zeros(len(self.taxa)) for k in self.ledger} | {"planted": put}
        self.seen = self._see()

    def run(self, t0, t1, fields):
        super().run(t0, t1, fields)
        full, held = self._places(self.trees)
        self.full.append(float(full) / max(float(held), 1.0))

    def _observe(self, state):
        m = self.runner.model
        area = m.stand_area(state["frac"])
        none = jnp.zeros((*area.shape, m.T))
        return m.observe(state, self.runner.params, none, {"deaths": none}, area, speak=m.speaks(state["frac"]))

    def _stand(self, trees, params):
        m = self.runner.model
        h, n, pe, _ = m._elements(trees, m.live(params))
        d = rules.rates.stem_dbh(h, pe)
        light = get("light", "layered_beer_lambert").fn(m._tau(trees, h, n, pe, m.stand_area(trees["frac"])))[1] if self.lit else ()
        ny, nx, C, S = h.shape
        T, K = m.T, len(HEIGHTS) + 1
        size = jnp.searchsorted(jnp.asarray(HEIGHTS, h.dtype), h, side="right")
        at = ((jnp.arange(ny * nx)[:, None] * T + trees["tx"].reshape(ny * nx, C * S)) * K + size.reshape(ny * nx, C * S)).ravel()
        n = (n * m.speaks(trees["frac"])[..., None]).ravel()
        add = lambda v: jax.ops.segment_sum(v, at, num_segments=ny * nx * T * K).reshape(ny, nx, T, K)  # noqa: E731
        stems = add(n)
        mean = lambda v: add(n * jnp.broadcast_to(v, h.shape).ravel()) / jnp.maximum(stems, 1e-9)  # noqa: E731
        return mean(h), stems, mean(d), light

    def _young(self, h, n, d):
        none = np.zeros((*self.grid.shape, len(self.taxa)))
        h, n, d = (np.asarray(v, float) for v in (h, n, d))
        return dict(zip(rules.YOUNG, (n / self.grid.cell_ha, d, h, none if self.recruits is None else self.recruits), strict=True))


def world(make):
    """The same world, its trees one by one."""
    was = builder.Trees
    builder.Trees = Singles
    try:
        return make()
    finally:
        builder.Trees = was
