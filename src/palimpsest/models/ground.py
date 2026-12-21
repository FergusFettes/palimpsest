"""Ground for weald: an invented island, and a cut from a wold store. Both are static until someone turns a
climate knob, and publish the fields weald's contract names, for one average year."""

from __future__ import annotations

import hashlib
import json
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
FINE = Path("fine").expanduser()
FINE_BOXES = {"humber_fine": ("humber", (480000, 418000, 490000, 428000)),
              "lakes_fine": ("lake_district", (327000, 507000, 337000, 517000))}
LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"


def corner(ref: str) -> tuple[int, int]:
    """South-west corner of an OS grid square such as SE82, in metres east and north."""
    r = ref.replace(" ", "").upper()
    if len(r) != 4 or not all(c in LETTERS for c in r[:2]) or not (r[2:].isascii() and r[2:].isdigit()):
        raise ValueError(f"{ref!r} is not a 10 km grid square; write it like SE82")
    i, j = (LETTERS.index(c) for c in r[:2])
    e, n = (i - 2) % 5 * 5 + j % 5, 19 - i // 5 * 5 - j // 5
    return e * 100_000 + int(r[2]) * 10_000, n * 100_000 + int(r[3]) * 10_000


def overview(root=STORE) -> np.ndarray:
    """Share of land in each 10 km square of the store, north first."""
    import wold

    m = json.loads((Path(root) / "open/manifest.json").read_text())
    land = np.nan_to_num(wold.fetch(m["bounds"], "open", root, groups=("static",)).fields["land_fraction"])
    ny, nx = land.shape[0] // 10, land.shape[1] // 10
    return land.reshape(ny, 10, nx, 10).mean((1, 3))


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
        "sea": "cells with no value are set to 0",
        "base_status[class]": "0.5, neutral, where the geology map has a gap",
        "wetness[class]": "in the store but not used: this weald takes one wetness per class",
        "pet": "from the store, but recomputed with weald's Thornthwaite once the temperature knob moves",
    }

    @classmethod
    def square(cls, ref="SE82", km=10, root=STORE):
        x, y = corner(ref)
        return cls(root, (x, y, x + km * 1000, y + km * 1000), f"{km} km from {ref}")

    @classmethod
    def fine(cls, world, cell_m, root=FINE):
        name, box = FINE_BOXES[world]
        return cls(Path(root) / f"{name}-{cell_m}m", box, f"{name} at {cell_m} m")

    def __init__(self, root, box, name):
        import wold

        self.setup({"warmer": 0.0, "wetter": 1.0})
        manifest = Path(root) / "open/manifest.json"
        if not manifest.exists():
            raise ValueError(f"no wold store at {root}")
        self.store = hashlib.sha256(manifest.read_bytes()).hexdigest()
        x0, y0, x1, y1 = json.loads(manifest.read_text())["bounds"]
        if box[0] < x0 or box[1] < y0 or box[2] > x1 or box[3] > y1:
            raise ValueError(f"{name} reaches past the edge of the map")
        tile = wold.fetch(box, "open", root)
        if not (tile.fields["land_fraction"] >= 0.5).any():
            raise ValueError(f"{name} is all sea")
        lat = tile.grid.lattice
        self.manifest = tile.manifest
        self.grid = Grid(*tile.grid.shape, tile.grid.res, tile.fields["land_fraction"] >= 0.5,
                         **{k: lat[k] for k in ("y0", "x0", "NY", "NX")})
        keys = ("name", "wetness", "treeless", "flood_days", "soil_depth", "scour")
        self.classes = tuple(SiteClass(**{k: c[k] for k in keys}) for c in tile.classes)
        used = ("elevation", "soil_depth", "tas", "pr", "pet", "site_fraction[class]", "soil_depth[class]", "base_status[class]")
        self.f, self.gaps = {}, {}
        for k in used:
            v = tile.fields[k].astype(float)
            lost = ~np.isfinite(v)
            on_land = int((lost.any(-1) if lost.ndim == 3 else lost)[self.grid.land].sum())
            if on_land and k != "base_status[class]":
                raise ValueError(f"{name}: {k} is missing in {on_land} land cells")
            if on_land:
                self.gaps[k] = on_land
            self.f[k] = np.where(lost, 0.5 if k == "base_status[class]" else 0.0, v)
        self.unmapped = int((~np.isfinite(tile.fields["base_status"]))[self.grid.land].sum())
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
        fine = " It has no detail below 1 km, so neighbouring cells differ less than they should." if self.grid.cell_m < 1000 else ""
        if v == {"warmer": 0.0, "wetter": 1.0}:
            return dict(what="Climate", status="measured", text="The 1981 to 2010 average year, repeated every year. It is not a past climate." + fine)
        return dict(what="Climate", status="invented", text=f"The 1981 to 2010 average year, changed by hand: {v['warmer']:+g} °C and {v['wetter']:g} times the rain." + fine)

    def _gap_note(self):
        if not self.unmapped and not self.gaps:
            return ""
        n = self.gaps.get("base_status[class]", 0)
        return f" On this map {self.unmapped:,} of {self.grid.land.sum():,} land cells have no geology, and base_status[class] was missing and filled in {n:,}."

    def notes(self):
        m = self.manifest
        priors = [k for k, v in m["fields"].items() if v.get("confidence") == "prior" and k != "wetness[class]"]
        credit = sorted({s["licence"]["attribution"] for s in m["sources"].values() if s["licence"].get("attribution")})
        return [
            dict(what="Terrain and rivers", status="measured", text=f"wold {m['wold']}, {m['water']} water: today's terrain with canals, drains and reservoirs left out."),
            self._climate_note(),
            dict(what="Soils and habitats", status="prior", text="From rules, not surveys: " + ", ".join(priors) + "."),
            dict(what="Values filled in", status="prior", text="; ".join(f"{k}: {v}" for k, v in self.FILLED.items()) + "." + self._gap_note()),
            dict(what="Sources", status="measured", text=f"{m['licence']['name']}. " + " · ".join(credit)),
        ]
