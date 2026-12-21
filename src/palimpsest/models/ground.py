"""Ground for weald: an invented island, and a cut from a wold store. Both are static until someone turns a
climate knob, and publish the fields weald's contract names, for one average year."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import weald.ground.synthetic as syn
from weald.ground.contract import CLASS_FIELDS, DEFAULT_CLASSES, SiteClass
from weald.ground.contract import Grid as WealdGrid
from weald.processes import water

from ..parts import YEAR, Grid, Process

TREE_FIELDS = ("site_fraction", "tas", "pr", "pet", "t_cold", "t_warm", "gdd5", "gdd55", "moisture", "aet_pet_tm",
               "swc_top", "swc_sub", "soil_maturity", *CLASS_FIELDS)
STATIC = ("elevation", "cell_soil_depth")


class GroundPart(Process):
    name = "ground"
    step = exchange = 10 * YEAR
    writes = TREE_FIELDS + STATIC
    visible = ("elevation",)
    classes: tuple[SiteClass, ...]

    def fields(self) -> dict:
        raise NotImplementedError

    def start(self, grid, seed):
        return self.publish()

    def publish(self):
        if self._made != self.values:
            self._made, self._out = dict(self.values), self.fields()
        return self._out

    def turn(self, knob, value):
        self.values[knob] = value

    def state(self):
        return {k: np.float64(v) for k, v in self.values.items()}

    def load(self, state):
        self.values = {k: float(v) for k, v in state.items()}

    def setup(self, values):
        self.values, self._made, self._out = dict(values), None, None


# ---- invented island -------------------------------------------------------------------------------------

EXTENT_M = 7680.0
ONE_CLASS = (SiteClass("land"), SiteClass("water", treeless=True))


def noise(n: int, seed: int) -> np.ndarray:
    """Fractal value noise in 0..1, sampled from one continuous field so every resolution shows the same land."""
    rng = np.random.default_rng(seed)
    x = (np.arange(n) + 0.5) / n
    out, amp, tot = np.zeros((n, n)), 1.0, 0.0
    for o in range(6):
        k = 3 * 2**o
        g = rng.random((k + 1, k + 1))
        i = np.minimum((x * k).astype(int), k - 1)
        f = x * k - i
        f = f * f * (3 - 2 * f)
        a = g[i][:, i] * (1 - f) + g[i][:, i + 1] * f
        b = g[i + 1][:, i] * (1 - f) + g[i + 1][:, i + 1] * f
        out += amp * (a * (1 - f[:, None]) + b * f[:, None])
        tot += amp
        amp *= 0.5
    return out / tot


class Island(GroundPart):
    knobs = (dict(key="t_sea", label="Mean temperature at sea level", min=0, max=16, step=0.5, unit="°C"),
             dict(key="rain", label="Rain at sea level", min=200, max=2500, step=50, unit="mm a year"))

    def __init__(self, n=64, seed=1, t_sea=10.0, rain=800.0, mosaic=True):
        self.setup({"t_sea": float(t_sea), "rain": float(rain)})
        self.mosaic = mosaic
        self.classes = DEFAULT_CLASSES if mosaic else ONE_CLASS
        y, x = (np.mgrid[0:n, 0:n] + 0.5) / n
        h = noise(n, seed) - 0.18 - 0.42 * (np.hypot(x - 0.5, y - 0.5) / 0.5) ** 2.2
        self.land = h > 0
        self.elev = np.where(self.land, 700 * (np.maximum(h, 0) / 0.6) ** 1.4, 0.0)
        self.grid = Grid(n, n, EXTENT_M / n, self.land)

    def fields(self):
        n, elev, land = self.grid.ny, self.elev, self.land
        if self.mosaic:
            wet = np.where(land, np.clip(1 - elev / 25, 0, 1), 0.0) * 0.9
            frac = np.zeros((n, n, 5))
            frac[..., 0] = np.clip(elev / 400 - 0.2, 0, 1) * (1 - wet)
            frac[..., 2], frac[..., 3] = wet * 0.8, wet * 0.2
            frac[..., 1] = 1 - frac[..., [0, 2, 3]].sum(-1)
            frac[~land] = 0
            frac[~land, 4] = 1
        else:
            frac = np.stack([land, ~land], -1).astype(float)
        depth = np.clip(1.2 - elev / 700, 0.2, 1.2)
        g = syn.SyntheticGround(
            WealdGrid(n, n, self.grid.cell_m, land=land), t_mean=self.values["t_sea"] + syn.LAPSE * elev, t_amp=6.0,
            precip=self.values["rain"] * (1 + elev / 1000), soil_depth=depth, site_fraction=frac, elevation=elev,
            classes=self.classes)
        f = g.forcing(range(0, 1))
        return {k: f[k][0] for k in TREE_FIELDS} | {"elevation": elev, "cell_soil_depth": depth}

    def notes(self):
        return [dict(what="Ground", status="invented", text="A made-up island. Its height, soils and wet ground come from random noise."),
                dict(what="Climate", status="invented", text="One made-up year, repeated every year. No drought years and no trend.")]


# ---- wold cut --------------------------------------------------------------------------------------------

STORE = Path("natural").expanduser()
WINDOWS = {  # size -> (store, box)
    10: ("humber", (480000, 418000, 490000, 428000)),
    40: ("humber-1km", (465000, 403000, 505000, 443000)),
}
SOIL_MATURITY = 1000.0


class WoldGround(GroundPart):
    """TEMPORARY, until weald reads wold tiles itself. After wold's tests/test_weald.py. FILLED lists every
    value weald gets that the store does not hold."""

    knobs = (dict(key="warmer", label="Warmer than 1981 to 2010 by", min=-6, max=6, step=0.5, unit="°C"),
             dict(key="wetter", label="Rain, share of 1981 to 2010", min=0.3, max=2, step=0.05, unit="×"))
    FILLED = {
        "t_cold, t_warm, gdd5, gdd55, moisture, aet_pet_tm, swc_top, swc_sub": "worked out from the store's monthly temperature, rain and evaporation with weald's own functions",
        "soil_maturity": f"set to {SOIL_MATURITY:.0f} years everywhere, weald's default for old soil",
        "flood_days, scour": "one value per habitat class, repeated in every cell",
        "year": "the 1981 to 2010 average year, repeated",
        "gaps": "cells with no value, mostly sea, are set to 0",
        "wetness[class]": "in the store but not used: this weald takes one wetness per class",
        "pet": "from the store, but recomputed with weald's Thornthwaite once the temperature knob moves",
    }

    def __init__(self, km=10, root=STORE):
        import wold

        self.setup({"warmer": 0.0, "wetter": 1.0})
        name, box = WINDOWS[km]
        if not (Path(root) / name / "open/manifest.json").exists():
            raise ValueError(f"no wold store at {Path(root) / name}")
        tile = wold.fetch(box, "open", Path(root) / name)
        lat = tile.grid.lattice
        self.manifest = tile.manifest
        self.grid = Grid(*tile.grid.shape, tile.grid.res, tile.fields["land_fraction"] >= 0.5,
                         **{k: lat[k] for k in ("y0", "x0", "NY", "NX")})
        keys = ("name", "wetness", "treeless", "flood_days", "soil_depth", "scour")
        self.classes = tuple(SiteClass(**{k: c[k] for k in keys}) for c in tile.classes)
        self.f = {k: np.where(np.isfinite(v), v, 0.0).astype(float) for k, v in tile.fields.items()}
        self.latitude = tile.grid.latitudes()

    def fields(self):
        f, n = self.f, len(self.classes)
        warmer, wetter = self.values["warmer"], self.values["wetter"]
        tas, pr = f["tas"] + warmer, f["pr"] * wetter
        pet = f["pet"] if warmer == 0 else water.thornthwaite(tas, self.latitude)
        depth = f["soil_depth[class]"]
        d = syn.drivers_from_monthly(tas, pr, pet, water.AWC_PER_M * np.minimum(f["soil_depth"], 1.5))
        top, sub = water.two_layer(pr[..., None, :], pet[..., None, :], depth)
        two = [np.stack([v, v], -2)[..., None, :, :] for v in (pr, pet, tas)]
        out = d | {k: np.broadcast_to([getattr(c, k) for c in self.classes], (*self.grid.shape, n)).astype(float)
                   for k in ("flood_days", "scour")}
        return out | {
            "tas": tas, "pr": pr, "pet": pet, "swc_top": top, "swc_sub": sub,
            "gdd55": (np.maximum(tas - water.TM_DTT, 0.0) * syn.MONTH_DAYS).sum(-1),
            "aet_pet_tm": water.forclim_bucket(*two, water.AWC_PER_M * depth),
            "site_fraction": f["site_fraction[class]"], "soil_depth": depth, "base_status": f["base_status[class]"],
            "soil_maturity": np.full(self.grid.shape, SOIL_MATURITY),
            "elevation": f["elevation"], "cell_soil_depth": f["soil_depth"],
        }

    def _climate_note(self):
        v = self.values
        if v == {"warmer": 0.0, "wetter": 1.0}:
            return dict(what="Climate", status="measured", text="The 1981 to 2010 average year, repeated every year. It is not a past climate.")
        return dict(what="Climate", status="invented", text=f"The 1981 to 2010 average year, changed by hand: {v['warmer']:+g} °C and {v['wetter']:g} times the rain.")

    def notes(self):
        m = self.manifest
        priors = [k for k, v in m["fields"].items() if v.get("confidence") == "prior" and k != "wetness[class]"]
        credit = sorted({s["licence"]["attribution"] for s in m["sources"].values() if s["licence"].get("attribution")})
        return [
            dict(what="Terrain and rivers", status="measured", text=f"wold {m['wold']}, {m['water']} water: today's terrain with canals, drains and reservoirs left out."),
            self._climate_note(),
            dict(what="Soils and habitats", status="prior", text="From rules, not surveys: " + ", ".join(priors) + "."),
            dict(what="Values filled in", status="prior", text="; ".join(f"{k}: {v}" for k, v in self.FILLED.items()) + "."),
            dict(what="Sources", status="measured", text=f"{m['licence']['name']}. " + " · ".join(credit)),
        ]
