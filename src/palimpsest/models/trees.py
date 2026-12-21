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

    def __init__(self, classes, model="light", exchange_years=5, seed_rain=0.02):
        self.exchange = exchange_years * YEAR
        self.classes, self.cfg, self.seed_rain = classes, MODELS[model], seed_rain
        self.filming, self._film = False, []

    def start(self, grid, seed):
        self.grid, self.seed = grid, seed
        return {k: np.zeros(grid.shape) for k in self.writes}

    def begin(self, fields):
        self.ground = BoardGround(self.grid, self.classes, fields)
        # One year per call: weald gives the same bits for any chunk, and one length compiles once.
        self.runner = make(recipe.load("forclim-like"), self.ground, chunk=1, observe="stand", seed_rain=self.seed_rain,
                           dispersal="two_dt", support_m=max(300.0, 1.5 * self.grid.cell_m), **self.cfg)
        self.taxa = list(self.runner.lib.names)
        self.trees = self.runner.init_state(0)
        self.acts = 0
        # stems since year 0, by taxon: standing = recruited + planted - died - felled
        self.ledger = {k: np.zeros(len(self.taxa)) for k in ("recruited", "died", "planted", "felled")}
        self._look = jax.jit(self._observe)
        self.seen = self._reduce(*self._look(self.trees))

    def run(self, t0, t1, fields):
        self.ground.now = fields
        for y in range(t0 // YEAR, t1 // YEAR):
            self.trees, raw, area = self.runner.run(range(y, y + 1), seed=self.seed, state=self.trees)
            for k, col in (("recruited", "recruits"), ("died", "deaths")):
                self.ledger[k] += raw[0][..., I[col]].sum((0, 1, 2))
            if self.filming or (y + 1) * YEAR == t1:
                self.seen = self._reduce(raw[0], area[0])
            if self.filming:
                self._film.append(((y + 1) * YEAR, self.pixels()))

    def _observe(self, state):
        m = self.runner.model
        area = state["frac"] * m.cell_area
        none = jnp.zeros((*area.shape, m.T))
        return m.observe(state, self.runner.params, none, none, area)

    def _reduce(self, raw, area):
        raw = np.asarray(raw)
        cell = np.maximum(np.asarray(area).sum(-1), 1e-9)
        x = raw.sum(2)
        return dict(ba=x[..., I["ba"]] / cell[..., None] * 1e4, cover=np.minimum(1, x[..., I["ca"]].sum(-1) / cell),
                    height=raw[..., I["hmax"]].max((2, 3)), stems=x[..., I["stems"]].sum(-1) / cell * 1e4)

    def publish(self):
        s = self.seen
        return {"cover": s["cover"], "height": s["height"], "stems": s["stems"], "basal_area": s["ba"].sum(-1)}

    # ---- commands: TEMPORARY, these write weald's state arrays until it has calls for both --------------

    def effect(self, kind, share, what):
        if kind == "plant" and what not in self.taxa:
            raise Refused(f"cannot plant {what!r}; choose from {', '.join(self.taxa)}")
        share = share[..., None, None, None]
        n = np.array(self.trees["n"])
        if kind == "clear":
            # Felling part of a cell thins its stands: weald has no place inside a cell to put a gap.
            u = np.random.default_rng([self.seed, 104729, self.acts]).random(n.shape)
            felled = np.minimum(np.floor(n * share + u), n)
            basal = self.seen["ba"].sum() * self.grid.cell_ha
            slow = np.where(share >= 1, 0.0, np.asarray(self.trees["slow"]))
            self.trees = self.trees | {"n": jnp.asarray(n - felled), "slow": jnp.asarray(slow)}
            self.ledger["felled"] += felled.sum((0, 1, 2, 4))
        else:
            area = np.asarray(self.trees["frac"] * self.runner.model.cell_area * (1 - self.runner.model.treeless))
            new = np.floor(area / 1e4 * PLANTED_PER_HA * share[..., 0, 0])
            n[..., self.taxa.index(what), 0] += new
            self.trees = self.trees | {"n": jnp.asarray(n)}
            self.ledger["planted"][self.taxa.index(what)] += new.sum()
        self.acts += 1
        self.seen = self._reduce(*self._look(self.trees))
        if kind == "plant":
            return {"stems planted": int(new.sum())}
        return {"stems felled": int(felled.sum()), "basal area felled, m²": round(float(basal - self.seen["ba"].sum() * self.grid.cell_ha), 1)}

    def state(self):
        return ({k: np.asarray(v) for k, v in self.trees.items()} | {f"ledger/{k}": v for k, v in self.ledger.items()}
                | {"acts": np.int64(self.acts)})

    def load(self, state):
        self.acts = int(state["acts"])
        self.ledger = {k: np.array(state[f"ledger/{k}"]) for k in self.ledger}
        self.trees = {k: jnp.asarray(v) for k, v in state.items() if k != "acts" and not k.startswith("ledger/")}
        self.seen = self._reduce(*self._look(self.trees))

    def notes(self):
        return [dict(what="Trees", status="prior", text=f"weald, {self.cfg['n_bins']} height classes. Seed of every species falls everywhere at {self.seed_rain:g} per m² a year, which is assumed."),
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
