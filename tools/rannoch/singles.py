"""Rannoch's runs with every tree by itself (weald's individuals, as in the Arran runs) in place of ten size classes: each kind of ground of a hectare is one patch of 900 m2 that speaks for all of it.
A run starts from the very trees the size classes start from, whole trees by chance. futures.py run ... with SINGLE=1."""

import jax
import jax.numpy as jnp
import numpy as np

from palimpsest.models import trees as rules
from weald.processes.registry import get

PATCH, SLOTS = 900.0, 1536  # weald's own bench (stands_cell.py, 8f73784)
EACH = {"patch_m2": PATCH, "slots": SLOTS, "vigour_sd": 0.1}
HEIGHTS = np.array([1.35, 1.6, 2.0, 2.5, 3.2, 4.0, 6.0, 10.0, 18.0])  # m, between the ten sizes the others are told of


CAUSES = ("felled", "age", "slow", "cold", "flood", "drought", "browsed", "reset")


class Singles(rules.Trees):
    """The trees are kept packed, a row to each stand that has ground, and are spread over cells and kinds of ground only where others are told."""

    full = None  # share of the stands with trees that have no place left, by year

    def begin(self, fields):
        kept = self.cfg
        self.cfg = {k: v for k, v in kept.items() if k not in ("n_bins", "bin_move")} | EACH | {"representation": "individuals"}
        make = rules.make

        def packed(*a, **k):
            self._pack(make(*a, **k))
            return self._runner

        rules.make = packed
        try:
            super().begin(fields)
        finally:
            rules.make = make
        self.cfg = kept | {"slots": SLOTS}
        self.full, self._places = [], jax.jit(lambda n: ((n > 0).all(-1).sum(), (n > 0).any(-1).sum()))

    def _pack(self, r):
        """weald's runner, stepping packed trees and handing them back packed."""
        self._runner, m = r, r.model
        own = lambda: jax.enable_x64(self.precision == "float64")  # noqa: E731
        with own():
            one = m.init_state((1,), jnp.ones((1, m.C)))

        def nothing(year0=0):
            f = r.forcing(range(year0, year0 + 1))
            frac = np.asarray(f["site_fraction"][0])
            self.stands_at = lay = r._layout(frac, f)
            rows = len(np.asarray(lay.idx))
            soil = np.broadcast_to(np.asarray(f["soil_maturity"][0])[..., None], frac.shape)
            with own():
                zero = {k: jnp.zeros((rows, 1, *v.shape[2:]), v.dtype) for k, v in one.items() if k not in ("frac", "soil")}
                return zero | {k: lay.gather(jnp.asarray(v, one[k].dtype)) for k, v in (("frac", frac), ("soil", soil))}

        step = jax.jit(r._scan_compact_impl)

        def run(years, seed=0, state=None):
            raws = []
            for y in years:
                f, before = r.forcing(range(y, y + 1)), state
                if not np.array_equal(np.asarray(f["site_fraction"][0]), self._frac):
                    raise SystemExit("packed trees do not move with their ground")
                with own():
                    state, (raw, area) = step(state, r._compact_forcing(f, self.stands_at), jnp.arange(y, y + 1), r.params, jnp.uint32(int(seed) % 2**32), self.stands_at)
                    self.first, lost = self._tally(before, state, raw[0], self.first)
                self.lost += np.asarray(lost, float)
                r.ground.accept(y, r.export(raw[-1], area[-1]))
                raws.append((np.asarray(raw[0]), np.asarray(area[0])))
            return state, np.stack([a for a, _ in raws]), np.stack([b for _, b in raws])

        self._tally = jax.jit(self._gone)
        self._frac = np.asarray(r.forcing(range(0, 1))["site_fraction"][0])
        r.init_state, r.run = nothing, run

    def take(self, other):
        """Set down the size classes' trees one by one."""
        old = {k: np.asarray(v, float) for k, v in other.trees.items() if k in ("n", "h", "d")}
        new, self.acts, m, at = self.runner.init_state(0), 0, self.runner.model, np.asarray(self.stands_at.idx)
        speaks = np.asarray(m.speaks(new["frac"]), float)[:, 0]
        rng, put = np.random.default_rng([20261226, self.seed]), np.zeros(len(self.taxa))
        own = {k: np.array(new[k])[:, 0] for k in ("n", "h", "tx", "d0", "vig")}
        free = np.zeros(len(at), int)
        rows = {k: v.reshape(-1, *v.shape[3:])[at] for k, v in old.items()}  # stand, tree, size
        for t, k in zip(*np.nonzero(rows["n"].any(0)), strict=True):
            n = rows["n"][:, t, k]
            h, d = ((rows[q][:, t, k] * n).sum() / n.sum() for q in ("h", "d"))
            stems = np.floor(n / speaks + rng.random(n.shape)).astype(int)
            who = np.repeat(np.arange(len(at)), stems)
            slot = free[who] + np.arange(len(who)) - np.repeat(np.cumsum(stems) - stems, stems)
            if slot.size and slot.max() >= SLOTS:
                raise SystemExit("more trees to set down than places")
            own["n"][who, slot], own["h"][who, slot], own["tx"][who, slot] = 1, h, t
            own["d0"][who, slot] = d - float(rules.rates.dbh(jnp.asarray(h), m.params0["h_max"][t]))
            own["vig"][who, slot] = rng.standard_normal(len(who))
            free += stems
            put[t] += (stems * speaks).sum()
        self.trees = new | {k: jnp.asarray(v[:, None], new[k].dtype) for k, v in own.items()}
        self.ledger = {k: np.zeros(len(self.taxa)) for k in self.ledger} | {"planted": put}
        self.first, self.lost = self.trees["n"] > 0, np.zeros((*self.grid.shape, 2, len(CAUSES)))
        self.seen = self._see()

    def run(self, t0, t1, fields):
        super().run(t0, t1, fields)
        full, held = self._places(self.trees["n"])
        self.full.append(float(full) / max(float(held), 1.0))

    def _trunks(self, state):
        """m2 of trunk by place in a stand."""
        m = self.runner.model
        h, n, pe, _ = m._elements(state, m.live(self.runner.params))
        return jnp.pi * (rules.rates.stem_dbh(h, pe) / 200) ** 2 * n * m.speaks(state["frac"])[..., None]

    def _by_cell(self, v):
        """Rows of stands to m2 a hectare of cell."""
        ny, nx = self.grid.shape
        return jax.ops.segment_sum(v, jnp.asarray(self.stands_at.cell), num_segments=ny * nx).reshape(ny, nx, *v.shape[1:]) / self.grid.cell_ha

    def _gone(self, before, after, raw, first):
        """Trunk lost in a year by cause, (rows, columns, first trees or later ones, cause). weald counts causes by stems of a kind in a stand, so a kind's lost trunk is shared as its lost stems are."""
        rows, T = len(before["n"]), self.runner.model.T
        left = (before["n"] > 0) & ((after["n"] <= 0) | (after["tx"] != before["tx"]) | (after["h"] < before["h"]))  # a sapling in a dead sapling's place goes unseen
        ba = jnp.where(left, self._trunks(before), 0.0)[:, 0]
        at = jnp.arange(rows)[:, None] * T + before["tx"][:, 0]
        by = lambda v: jax.ops.segment_sum(v.ravel(), at.ravel(), num_segments=rows * T).reshape(rows, T)  # noqa: E731
        why = raw.reshape(-1, *raw.shape[-2:])[self.stands_at.idx][..., jnp.array([rules.RAW.index(c) for c in CAUSES])]
        why = why / jnp.maximum(why.sum(-1, keepdims=True), 1e-9)
        of = lambda who: self._by_cell(jnp.einsum("st,stc->sc", by(jnp.where(who[:, 0], ba, 0.0)), why))  # noqa: E731
        return first & ~left, jnp.stack([of(first), of(~first)], -2)

    def trunks(self):
        """m2 of trunk a hectare of cell: by tree, and of the first trees alone."""
        v, m = self._trunks(self.trees)[:, 0], self.runner.model
        rows = len(v)
        at = (jnp.arange(rows)[:, None] * m.T + self.trees["tx"][:, 0]).ravel()
        by = jax.ops.segment_sum(v.ravel(), at, num_segments=rows * m.T).reshape(rows, m.T)
        return np.asarray(self._by_cell(by)), np.asarray(self._by_cell(jnp.where(self.first[:, 0], v, 0.0).sum(-1)))

    def seedlings_ha(self):
        """weald's own seedlings a hectare of cell, by tree and height class."""
        sdl = self.trees["sdl"] * self.runner.model.speaks(self.trees["frac"])[..., None, None]
        return np.asarray(self.stands_at(sdl), float).sum(2) / self.grid.cell_ha

    def _observe(self, state):
        m = self.runner.model
        area = m.stand_area(state["frac"])
        none = jnp.zeros((*area.shape, m.T))
        return m.observe(state, m.live(self.runner.params), none, {"deaths": none}, area, dense=self.stands_at, speak=m.speaks(state["frac"]))

    def _stand(self, trees, params):
        m, lay, (ny, nx) = self.runner.model, self.stands_at, self.grid.shape
        h, n, pe, _ = m._elements(trees, m.live(params))
        d = rules.rates.stem_dbh(h, pe)
        light = get("light", "layered_beer_lambert").fn(m._tau(trees, h, n, pe, m.stand_area(trees["frac"])))[1] if self.lit else ()
        T, K = m.T, len(HEIGHTS) + 1
        size = jnp.searchsorted(jnp.asarray(HEIGHTS, h.dtype), h, side="right")
        at = ((jnp.asarray(lay.cell)[:, None, None] * T + trees["tx"]) * K + size).ravel()
        n = (n * m.speaks(trees["frac"])[..., None]).ravel()
        add = lambda v: jax.ops.segment_sum(v, at, num_segments=ny * nx * T * K).reshape(ny, nx, T, K)  # noqa: E731
        stems = add(n)
        mean = lambda v: add(n * jnp.broadcast_to(v, h.shape).ravel()) / jnp.maximum(stems, 1e-9)  # noqa: E731
        return mean(h), stems, mean(d), 1 - lay(1 - light) if self.lit else ()

    def _young(self, h, n, d):
        none = np.zeros((*self.grid.shape, len(self.taxa)))
        h, n, d = (np.asarray(v, float) for v in (h, n, d))
        return dict(zip(rules.YOUNG, (n / self.grid.cell_ha, d, h, none if self.recruits is None else self.recruits), strict=True))


def world(make):
    """The same world, its trees one by one."""
    was = rules.Trees
    rules.Trees = Singles
    try:
        return make()
    finally:
        rules.Trees = was
