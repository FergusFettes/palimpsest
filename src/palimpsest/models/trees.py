"""weald as a Process. The only module that knows trees."""

from __future__ import annotations

import jax
import jax.numpy as jnp
import numpy as np
from weald.core.model import RAW
from weald.ground.contract import Grid as WealdGrid
from weald.run import recipe
from weald.run.runner import make

from ..commands import Refused
from ..parts import YEAR, Process
from .ground import TREE_FIELDS

COLOURS = {"birch": "#d8d08a", "pine": "#2f6f62", "hazel": "#c98f4e", "oak": "#8a6a2f", "elm": "#7fa650", "alder": "#5b7fa6",
           "lime": "#8fce5a", "ash": "#b9c7a0", "beech": "#c65b3f", "yew": "#234a3a", "willow": "#79b8b0", "holly": "#1f8a4c",
           "juniper": "#6d6aa8", "aspen": "#efc04a", "rowan": "#e0785a"}
SPARE = ["#b48ead", "#a3be8c", "#d08770", "#88c0d0", "#ebcb8b"]
MODELS = {"light": dict(n_bins=20), "full": dict(n_bins=40)}
PLANTED_PER_HA = 2500.0
I = {k: i for i, k in enumerate(RAW)}


class BoardGround:
    """weald's Ground, fed from the board. The fields hold for every year asked for."""

    def __init__(self, grid, classes, fields):
        self.grid = WealdGrid(grid.ny, grid.nx, grid.cell_m, land=grid.land, y0=grid.y0, x0=grid.x0, NY=grid.NY, NX=grid.NX)
        self.classes, self.now = classes, fields

    def static(self):
        return {}

    def forcing(self, years):
        return {k: np.broadcast_to(v, (len(years), *v.shape)) for k, v in self.now.items()}

    def accept(self, year, fields):
        pass


class Trees(Process):
    name = "trees"
    step = YEAR
    reads = dict.fromkeys(TREE_FIELDS, "last")
    writes = ("cover", "height", "stems", "basal_area")
    visible = ("cover", "height")
    handles = ("clear", "plant")

    def __init__(self, classes, model="light", exchange_years=5, precision="float64", seed_rain=0.02):
        self.exchange = exchange_years * YEAR
        self.precision = precision
        self.classes, self.cfg, self.seed_rain = classes, MODELS[model], seed_rain
        self.filming, self._film = False, []

    def start(self, grid, seed):
        self.grid, self.seed = grid, seed
        return {k: np.zeros(grid.shape) for k in self.writes}

    def begin(self, fields):
        self.ground = BoardGround(self.grid, self.classes, fields)
        self.runner = make(recipe.load("forclim-like"), self.ground, dtype=self.precision, observe="stand", seed_rain=self.seed_rain,
                           dispersal="two_dt", support_m=max(300.0, 1.5 * self.grid.cell_m), **self.cfg)
        self.taxa = list(self.runner.lib.names)
        self.trees = self.runner.init_state(0)
        self.acts = 0
        # stems since year 0, by taxon: standing = recruited + planted - died - felled
        self.ledger = {k: np.zeros(len(self.taxa)) for k in ("recruited", "died", "planted", "felled")}
        self._look = jax.jit(self._observe)
        self.seen = self._see()

    def run(self, t0, t1, fields):
        self.ground.now = fields
        y, end, block = t0 // YEAR, t1 // YEAR, self.exchange // YEAR
        while y < end:
            # Whole exchanges in one call, single years around a command: two lengths to compile, the same bits.
            n = block if end - y >= block else 1
            self.runner.chunk = n
            self.trees, raw, area = self.runner.run(range(y, y + n), seed=self.seed, state=self.trees)
            for k, col in (("recruited", "recruits"), ("died", "deaths")):
                self.ledger[k] += raw[..., I[col]].sum((0, 1, 2, 3), dtype=float)
            for i in range(n):
                if self.filming or y + i + 1 == end:
                    self.seen = self._reduce(raw[i], area[i])
                if self.filming:
                    self._film.append(((y + i + 1) * YEAR, self.pixels()))
            y += n

    def _observe(self, state):
        m = self.runner.model
        area = state["frac"] * m.cell_area
        none = jnp.zeros((*area.shape, m.T))
        return m.observe(state, self.runner.params, none, none, area)

    def _see(self):
        """The trees as they stand, from the state alone, so a loaded world answers a command as the first one did."""
        with jax.enable_x64(self.precision == "float64"):
            return self._reduce(*self._look(self.trees))

    def _reduce(self, raw, area):
        raw = np.asarray(raw, float)
        cell = np.maximum(np.asarray(area, float).sum(-1), 1e-9)
        x = raw.sum(2)
        return dict(ba=x[..., I["ba"]] / cell[..., None] * 1e4, cover=np.minimum(1, x[..., I["ca"]].sum(-1) / cell),
                    height=raw[..., I["hmax"]].max((2, 3)), stems=x[..., I["stems"]].sum(-1) / cell * 1e4)

    def publish(self):
        s = self.seen
        return {"cover": s["cover"], "height": s["height"], "stems": s["stems"], "basal_area": s["ba"].sum(-1)}

    # ---- commands ------------------------------------------------------------------------------------

    def effect(self, kind, share, what):
        basal = self._see()["ba"].sum()
        # weald keys an edit's draws by seed and year; a seed per edit keeps two in one year independent
        draw = np.random.SeedSequence([self.seed, self.acts]).generate_state(1)[0]  # uint32: an int may not fit in 32-bit mode
        if kind == "clear":
            # Felling part of a cell thins its stands: weald has no place inside a cell to put a gap.
            self.trees, moved = self.runner.clear(self.trees, share, seed=draw, year=0)
            book, done = "felled", 1.0
        elif what in self.taxa:
            stand_ha = np.asarray(self.trees["frac"]) * self.grid.cell_ha
            asked = PLANTED_PER_HA * stand_ha * share[..., None]
            self.trees, moved = self.runner.plant(self.trees, what, asked)
            book, done = "planted", float(moved.sum() / max(asked.sum(), 1e-9))
        else:
            raise Refused(f"cannot plant {what!r}; choose from {', '.join(self.taxa)}")
        self.acts += 1
        self.ledger[book] += moved.sum((0, 1, 2), dtype=float)
        self.seen = self._see()
        did = {f"stems {book}": int(moved.sum(dtype=float))}
        if kind == "clear":
            did["m² of basal area felled"] = round(float(basal - self.seen["ba"].sum()) * self.grid.cell_ha, 1)
        return done, did

    def state(self):
        return ({k: np.asarray(v) for k, v in self.trees.items()} | {f"ledger/{k}": v for k, v in self.ledger.items()}
                | {"acts": np.int64(self.acts)})

    def load(self, state):
        self.acts = int(state["acts"])
        self.ledger = {k: np.array(state[f"ledger/{k}"]) for k in self.ledger}
        self.trees = {k: jnp.asarray(v) for k, v in state.items() if k != "acts" and not k.startswith("ledger/")}
        self.seen = self._see()

    def notes(self):
        return [dict(what="Trees", status="prior", text=f"weald, {self.cfg['n_bins']} height classes. Seed of every species falls everywhere at {self.seed_rain:g} per m² a year, which is assumed."
                     + (" Run in 32-bit numbers, for viewing only." if self.precision == "float32" else "")),
                dict(what="Work costs", status="invented", text="Game rules. They describe nobody.")]

    # ---- pictures ------------------------------------------------------------------------------------

    def look(self) -> dict:
        """What the page needs to draw `pixels` and `detail`, in its own terms."""
        spare = iter(SPARE * 4)
        cols = [COLOURS.get(t) or next(spare) for t in self.taxa]
        ramp = ["#4a3e30", "#748042", "#589652", "#bed678"]
        return {
            "layers": [
                dict(key="taxon", label="Species", type="class", labels=self.taxa, colours=cols, weight="cover"),
                dict(key="height", label="Height", type="ramp", max=40, unit="m", per=0.2, colours=ramp),
                dict(key="cover", label="Cover", type="ramp", max=100, unit="%", per=100 / 255, colours=ramp),
            ],
            "detail": dict(label="Basal area", unit="m²/ha", labels=self.taxa, colours=cols, per=0.5),
            "choices": {"plant": self.taxa},
        }

    def pixels(self) -> dict:
        s, land = self.seen, self.grid.land
        lead = np.where((s["ba"].sum(-1) > 0.5) & land, s["ba"].argmax(-1), 255)
        return dict(taxon=lead.astype("u1"), height=np.clip(np.round(s["height"] * 5), 0, 255).astype("u1"),
                    cover=np.round(255 * s["cover"]).astype("u1"))

    def film(self) -> list:
        out, self._film = self._film, []
        return out

    def detail(self) -> dict:
        ba, land = self.seen["ba"], self.grid.land
        tot = ba.sum(-1)
        return dict(total=np.clip(np.round(tot * 2), 0, 255).astype("u1"),
                    share=np.round(255 * ba / np.maximum(tot, 1e-9)[..., None]).astype("u1"),
                    mean=[round(float(v), 3) for v in ba[land].mean(0)],
                    stats=[f"{self.seen['stems'][land].mean():.0f} trees/ha", f"{100 * self.seen['cover'][land].mean():.0f}% cover"])
