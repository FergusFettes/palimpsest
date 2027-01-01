"""Ground for weald: an invented island, and a cut from a wold store. Both are static until someone turns a
climate knob, and publish the fields weald's contract names, for one average year."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import weald.ground.synthetic as syn
from weald.ground.contract import CLASS_FIELDS, DEFAULT_CLASSES, SiteClass
from weald.ground.contract import Grid as WealdGrid
from weald.processes import rates, water
from wold.engine import storm
from wold.engine.params import VALUE

from ..parts import YEAR, Grid, Process
from .cuts import HOME, OUT
from .layers import BEDROCK, HABITAT, SUPERFICIAL, classes, layer, shared, slope_deg

TREE_FIELDS = ("site_fraction", "tas", "pr", "pet", "t_cold", "t_warm", "gdd5", "gdd55", "moisture", "aet_pet_tm",
               "swc_top", "swc_sub", "soil_maturity", "rsds", *CLASS_FIELDS)
SUN = 9.84  # MJ a m2 a day, the year's mean on Britain's land: weald's own, for a place whose map holds none
STATIC = ("elevation", "cell_soil_depth")


class GroundPart(Process):
    name = "ground"
    step = exchange = 10 * YEAR
    writes = TREE_FIELDS + STATIC
    visible = ("elevation",)
    classes: tuple[SiteClass, ...]

    def fields(self) -> dict:
        raise NotImplementedError

    def layers(self) -> list:
        """Map layers of the ground as it stands: (what it is, numbers)."""
        raise NotImplementedError

    def steepness(self) -> np.ndarray:
        """Slope of each cell, degrees."""
        raise NotImplementedError

    def within(self, where):
        out = np.ones(self.grid.shape, bool)
        for k, a in (("height", self.publish()["elevation"]), ("slope", self.steepness())):
            if k in where:
                out &= (a >= where[k][0]) & (a <= where[k][1])
        return out

    def scenery(self) -> tuple[dict, list]:
        """What to draw around and over the model's own fields. Pictures only."""
        return {}, []

    def start(self, grid, seed):
        return self.publish()

    def publish(self):
        if self._made != self.values:
            self._made, self._out = dict(self.values), self.fields() | ({"dtr": self.daily_range(), "steep": np.tan(np.radians(self.steepness()))} if "dtr" in self.writes else {}) | (self.exposure() if "dams" in self.writes else {})
        return self._out

    def exposure(self) -> dict:
        """How windy each cell is (DAMS) and the share of its region's timber growth its height and aspect leave, from weald's box runs
        (experiments/lake_district_sun.py, BoxGround), whose slope and zone are for hills in the north; ground without an aspect counts as facing north there too."""
        z, facing = (np.nan_to_num(self.raw_tile.fields[k].astype(float)) for k in ("elevation", "aspect"))
        return {"dams": 16.0 + (z - 400.0) / 100.0, "gyc_share": rates.worrell_share(z, 30.0, facing, 0.0, 16.0)}

    def for_boxes(self):
        """Also publish how exposed each cell is, which weald's preset for boxes asks for."""
        self.writes += ("dams", "gyc_share")
        self._made = None

    def for_fire(self):
        """Also publish what a fire needs: the range between day and night, and how steep the hillsides are, as rise over run."""
        self.writes += ("dtr", "steep")
        self._made = None

    def national(self) -> tuple[np.ndarray, np.ndarray]:
        """x and y of the middle of each cell on the British National Grid, m. The island has none and takes the wind of the Midlands."""
        return np.full(self.grid.shape, 450_000.0), np.full(self.grid.shape, 300_000.0)

    def lift(self) -> np.ndarray:
        """How far each habitat stands into the wind, (ny, nx, habitat). The island counts as flat."""
        return np.zeros((*self.grid.shape, len(self.classes)))

    def daily_range(self) -> np.ndarray:
        """Mean daily high less mean daily low by month, °C."""
        return np.full((*self.grid.shape, 12), 7.0)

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
        f = g.forcing(range(1))
        return {k: f[k][0] for k in TREE_FIELDS if k != "rsds"} | {"rsds": np.full(self.grid.shape, SUN), "elevation": elev, "cell_soil_depth": depth}

    def steepness(self):
        return slope_deg(self.elev, self.grid.cell_m)

    def layers(self):
        f = self.publish() | {"treeless": [c.treeless for c in self.classes]}
        names = [c.name for c in self.classes]
        spare = iter(reversed(HABITAT.values()))
        table = {k: HABITAT.get(k) or next(spare) for k in names}
        return shared(f, self.land, "invented", "invented") + [
            layer("elevation", "Ground", "Height", "m", "invented", "height", self.elev, land=self.land, span=60, text="Height above the sea, from random noise."),
            layer("slope", "Ground", "Slope", "°", "invented", "steep", self.steepness(), land=self.land, span=10, digits=1, text="Steepness between cells."),
            classes("habitat", "Ground", "Habitat", "invented", table, f["site_fraction"].argmax(-1), land=self.land, text="The habitat that covers most of the cell."),
        ]

    def notes(self):
        return [dict(what="Ground", status="invented", text="A made-up island. Its height, soils and wet ground come from random noise."),
                dict(what="Climate", status="invented", text="One made-up year, repeated every year. No drought years and no trend.")]


# ---- wold cut --------------------------------------------------------------------------------------------

STORE = Path(os.environ.get("PALIMPSEST_STORE") or OUT / "gb-68f4a91/natural").expanduser()  # the national 1 km store of this machine; where there is none, `store` gets the published one
FINE = OUT / "fine"
_getting = threading.Lock()


def store() -> Path:
    """The national 1 km store: this machine's own, or wold's published one, fetched once into the cache."""
    if (STORE / "open/manifest.json").exists():
        return STORE
    if os.environ.get("PALIMPSEST_STORE"):
        raise FileNotFoundError(f"PALIMPSEST_STORE is {STORE}, which holds no wold store")
    with _getting:
        return _published()


def _published(home=HOME) -> Path:
    """wold's national store as published on Hugging Face, every file held to the checksum its release gives. No network is asked once it is here."""
    import requests
    from wold import hub

    given = os.environ.get("WOLD_DATA")
    if given and (Path(given).expanduser() / "release.json").is_file():
        return Path(hub.data().store)
    out = home / "store" / f"{(given or hub.REPO).replace('/', '-')}-{hub.VERSION}"
    if (out / "open/manifest.json").exists():
        return out
    try:
        d = hub.data()
        inside = d.store.removeprefix(f"{d.root}/") + "/"
        files = [f for f in d.about["files"] if f["path"].startswith(inside)]
        print(f"palimpsest: fetching wold's map of Britain, {sum(f['bytes'] for f in files) / 1e6:.0f} MB, this once; it is kept in {out}", file=sys.stderr, flush=True)
        part = out.with_name(f".part-{uuid.uuid4().hex[:8]}")

        def get(f):
            r = requests.get(f"{d.root}/{f['path']}", timeout=60)
            r.raise_for_status()
            if hashlib.sha256(r.content).hexdigest() != f["sha256"]:
                raise ValueError(f"{f['path']} does not match its release's checksum")
            p = part / f["path"].removeprefix(inside)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(r.content)

        try:
            with ThreadPoolExecutor(8) as ex:
                list(ex.map(get, files))
            part.rename(out)
        finally:
            shutil.rmtree(part, ignore_errors=True)
    except (requests.RequestException, ValueError) as e:
        raise FileNotFoundError(f"no map of Britain on this machine, and wold's published one could not be fetched: {e}") from e
    return out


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


def overview(root=None) -> tuple[dict, list]:
    """Britain at 1 km, for choosing a place: height in m above -100, and land that is not water."""
    import wold

    root = root or store()
    m = json.loads((Path(root) / "open/manifest.json").read_text())
    f = wold.fetch(m["bounds"], "open", root, groups=("static",)).fields
    z = np.nan_to_num(f["elevation"])
    return dict(ny=z.shape[0], nx=z.shape[1], x0=m["bounds"][0], y1=m["bounds"][3]), [
        np.round(z + 100).clip(0, 65535).astype("<u2"),
        np.round(255 * np.nan_to_num(f["land_fraction"]) * (1 - np.nan_to_num(f["open_water_fraction"]))).astype("u1")]


def land_in(box, root=None) -> bool:
    import wold

    root = root or store()
    x0, y0, x1, y1 = json.loads((Path(root) / "open/manifest.json").read_text())["bounds"]
    b = [max(x0, box[0] // 1000 * 1000), max(y0, box[1] // 1000 * 1000), min(x1, -(-box[2] // 1000) * 1000), min(y1, -(-box[3] // 1000) * 1000)]
    return b[0] < b[2] and b[1] < b[3] and bool((wold.fetch(b, "open", root, groups=("static",)).fields["land_fraction"] > 0.05).any())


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

    bp = None  # the date its weather is of, if not today

    @classmethod
    def square(cls, ref="SE82", km=10, root=None):
        x, y = corner(ref)
        return cls(root or store(), (x, y, x + km * 1000, y + km * 1000), f"{km} km from {ref}")

    @classmethod
    def fine(cls, world, cell_m, root=FINE):
        name, box = FINE_BOXES[world]
        return cls(Path(root) / f"{name}-{cell_m}m", box, f"{name} at {cell_m} m")

    def __init__(self, root, box, name, bog=""):
        """bog: which of wold's two bounds of bog lies on it, "dry" or "wet", or nothing: then no ground is bog."""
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
        self.classes, self.bog = tuple(SiteClass(**{k: c[k] for k in keys}) for c in tile.classes), None
        if bog:
            from .bog import Bog

            self.bog = Bog(bog, box, self.grid.shape)
            self.bog.ground(tile.fields, [c.name for c in self.classes])
            self.classes += (SiteClass("bog", wetness=1.0, flood_days=0.0, scour=0.0),)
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
        self.root, self.box, self.raw_tile = Path(root), box, tile

    def go_back(self, bp: int):
        """The average weather of a date, years before 1950, by wold's history.climate. Ground, rivers and coast stay today's."""
        from .past import air

        self.bp = bp
        for k, v in air(self.root, self.box, bp).items():
            self.f[k] = np.where(np.isfinite(v), v, 0.0).astype(float)
        self._made = None

    def flood(self, wet: bool):
        """Days a year the floodplain is under water: wold's middle of English gauges, or the 10 it assumed before 23 December 2026. A store
        cut before then holds the 10 in its manifest."""
        from wold.habitat import GAUGED_FLOOD_DAYS

        self.classes = tuple(replace(c, flood_days=GAUGED_FLOOD_DAYS if wet else 10.0) if c.name == "floodplain" else c for c in self.classes)

    def gust_years(self, gusts):
        """Once in how many years a year's strongest gust (m/s) passes each of these on low open ground at the middle of the map:
        wold's Gumbel curve, backwards. Fitted to a few decades of wind, so past some 1,000 years it is a guess."""
        x, y = (self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2
        over = (np.asarray(gusts, float) / storm.fifty_year_gust(x, y, 0.0) - 1) / VALUE["gust_spread"] - np.log(-np.log(1 - 1 / 50))
        return -1 / np.expm1(-np.exp(-over))

    def national(self):
        c, (ny, nx) = self.grid.cell_m, self.grid.shape
        return tuple(np.broadcast_to(v, (ny, nx)) for v in (self.box[0] + (np.arange(nx) + 0.5) * c, self.box[3] - (np.arange(ny)[:, None] + 0.5) * c))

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
            "soil_maturity": np.full(self.grid.shape, SOIL_MATURITY), "rsds": self.sun(),
            "elevation": f["elevation"], "cell_soil_depth": f["soil_depth"],
        }

    def sun(self):
        """The year's mean sunshine on a level surface, MJ a m2 a day, today's at every date."""
        got = self.raw_tile.fields.get("rsds")
        if got is None:
            return np.full(self.grid.shape, SUN)
        return np.nan_to_num((got.astype(float) * syn.MONTH_DAYS).sum(-1) / np.sum(syn.MONTH_DAYS), nan=SUN)

    def steepness(self):
        return np.nan_to_num(self.raw_tile.fields["slope"])

    def lift(self):
        if "hill_lift[class]" not in self.raw_tile.fields:
            raise ValueError("this ground was cut before wold knew hill winds, so storms cannot run on it")
        return np.nan_to_num(self.raw_tile.fields["hill_lift[class]"].astype(float))

    def daily_range(self):
        return np.nan_to_num(self.raw_tile.fields["dtr"].astype(float), nan=7.0)

    def layers(self):
        t, m, land, v = self.raw_tile.fields, self.manifest, self.grid.land, self.values
        touched = v != {"warmer": 0.0, "wetter": 1.0}
        f = self.publish() | {"treeless": [c.treeless for c in self.classes]}
        coarse = " Climate has no detail below 1 km." if self.grid.cell_m < 1000 else ""
        out = shared(f, land, "invented" if touched else "measured" if self.bp is None else "modelled", "assumed")
        dry = np.array([not c.treeless for c in self.classes])
        w = t["site_fraction[class]"] * dry
        tot = w.sum(-1)
        wet = np.where(tot > 0.02, np.nansum(t["wetness[class]"] * w, -1) / np.maximum(tot, 1e-9), np.nan)
        from wold import habitat

        out += [
            layer("dtr", "Climate", "Day to night range", "°C", "measured", "heat", t["dtr"], agg="mean", span=3, digits=1, text="Mean daily high less mean daily low. The climate controls do not change it."),
            layer("rsds", "Climate", "Sunshine", "MJ/m² a day", "measured", "sun", t["rsds"], agg="mean", span=3, digits=1, text="Sun reaching level ground. The climate controls do not change it."),
            layer("water", "Water", "Lakes and rivers", "%", "measured", "wet", 100 * t["open_water_fraction"], land=land, span=20, text="Share of the cell under mapped inland water, without what people dug."),
            layer("runoff", "Water", "Runoff", "mm a year", "invented" if touched else "derived", "wet", habitat.runoff(f["pr"], f["pet"]), land=land, span=150,
                  text="Rain that is not evaporated and leaves by rivers, by wold's yearly rule (Turc 1954, Pike 1964)."),
            layer("wetness", "Water", "Wet ground", "%", "assumed", "wet", 100 * wet, land=land, span=30,
                  text="Share of the soil that is saturated. Where it is wetter comes from the terrain; how wet is assumed. The trees use one value per habitat instead."),
            layer("elevation", "Ground", "Height", "m", "measured", "height", t["elevation"], land=land, span=60, text="Mean height above the sea."),
            layer("slope", "Ground", "Slope", "°", "derived", "steep", t["slope"], land=land, span=10, digits=1, text="Mean slope of the 50 m terrain inside the cell."),
            classes("habitat", "Ground", "Habitat", "assumed", {c.name: HABITAT.get(c.name, "#999999") for c in self.classes}, np.nan_to_num(t["site_fraction[class]"]).argmax(-1), land=land,
                    text="The habitat that covers most of the cell. wold's rules, from height above the nearest stream."),
            classes("bedrock", "Ground", "Bedrock", "measured", {k: BEDROCK.get(k, "#999999") for k in m["fields"]["bedrock_class"]["enum"]}, t["bedrock_class"], land=land,
                    text="Most common rock in the cell, from the 1:625,000 geology map."),
            classes("superficial", "Ground", "Loose cover", "measured", {k: SUPERFICIAL.get(k, "#999999") for k in m["fields"]["superficial_class"]["enum"]}, t["superficial_class"], land=land,
                    text="What lies on the rock: till, peat, river mud. From the 1:625,000 geology map."),
            layer("base", "Ground", "Lime in soil", "0 to 1", "assumed", "lime", t["base_status"], land=land, span=0.3, digits=2,
                  text="0 is acid, 1 is chalky. A lookup from rock and cover. Hatched where there is no geology; the trees get 0.5 there."),
        ]
        for a, _ in out:
            if a["group"] == "Climate":
                a["text"] += coarse
            if touched and a["status"] == "invented":
                a["text"] += " Changed by the climate controls."
        return out

    def scenery(self):
        from . import scenery

        ctx, arrays = scenery.around(self.box, store())
        t = self.raw_tile.fields
        water = t["site_fraction[class]"][..., [c.treeless for c in self.classes]].sum(-1)
        return dict(around=ctx, rivers=scenery.rivers(ctx["box"]), names=scenery.names(ctx["box"]), origin=[self.box[0], self.box[3]]), [
            np.round(255 * np.nan_to_num(water)).astype("u1"), *arrays]

    def _climate_note(self):
        v = self.values
        fine = " It has no detail below 1 km, so neighbouring cells differ less than they should." if self.grid.cell_m < 1000 else ""
        if self.bp is not None:
            by_hand = "" if v == {"warmer": 0.0, "wetter": 1.0} else f" Changed by hand: {v['warmer']:+g} °C and {v['wetter']:g} times the rain."
            return dict(what="Climate", status="modelled", text=f"The average year of {self.bp:,} years before 1950: wold's averages moved by a climate model's changes (Beyer and others 2020, CC BY 4.0), "
                        "every year alike. Ground, rivers and coast are today's." + by_hand + fine)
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
            dict(what="Terrain and rivers", status="measured", text=f"wold {m['wold']}, {m['water']} water: today's terrain with canals, drains and reservoirs left out."
                 + (" Cut for this box from 50 m terrain. Rivers are followed 20 km outside it, so one that rises further away comes out too small." if "os_terrain50" in m["fields"]["elevation"]["sources"] and self.grid.cell_m < 1000 else "")),
            self._climate_note(),
            dict(what="Water for trees", status="prior", text="With weald's older bucket: rain and what the soil holds, only. Rivers and groundwater do not reach roots, so banks, floodplains and fens are as dry as the land around them, and alder often fails where it really grows."),
            *([dict(what="Bog", status="prior", text=f"By the hectare, and it does not change: {self.bog.label}." if self.bog.which == "mapped" else f"The {self.bog.which} one of two bounds, by the hectare, and it does not change: {self.bog.label}. Look at both.")] if self.bog else []),
            dict(what="Soils and habitats", status="prior", text="From rules, not surveys: " + ", ".join(priors) + "."),
            dict(what="Values filled in", status="prior", text="; ".join(f"{k}: {v}" for k, v in self.FILLED.items()) + "." + self._gap_note()),
            dict(what="Sources", status="measured", text=f"{m['licence']['name']}. " + " · ".join(credit)),
        ]
