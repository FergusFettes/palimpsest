"""The year's weather, and wold's water engine under it. The only module that runs the engine.

Each year is set out before anything lives it: its own warmth, rain and evaporation, and what they leave in the ground once the
crowns standing at its start have caught and drunk their share. Trees, fire and deer all read the same year."""

from __future__ import annotations

import inspect
import math
from collections import deque

import numpy as np
from weald.ground.synthetic import MONTH_DAYS
from weald.processes import water as rules

from ..parts import YEAR, Process
from .cuts import HOME, RAW
from .ground import store
from .scenery import LINES, checked

ROOTED_M = 1.5  # wold's: ground without a water table counts as twice this deep
DRY_M = 10.0  # stands for no water within reach of roots
STREAMS = ("limited", "river")  # lend at most what they carry that month to the land they reach, or without limit to all of it
MEMORY = 10  # years over which `usual` forgets
WEATHER = ("recorded", "average")
MOST_STEPS, MOST_LEVELS = 20, 30  # steps a month and years of mean depth that may be asked for
LATE = 30  # years at the end of the record that stand for those after it, in a world with dates


def nearest(box) -> tuple[float, float, float]:
    """Longitude and latitude of the kept weather record nearest the middle of a box, and how far off it is, km. Nothing is downloaded."""
    from pyproj import Transformer

    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    lon, lat = Transformer.from_crs(27700, 4326, always_xy=True).transform(x, y)
    far = lambda a, b: 111.2 * math.hypot(b - lat, (a - lon) * math.cos(math.radians(lat)))  # noqa: E731
    kept = [tuple(float(v) for v in p.stem.split("_"))[::-1] for p in (RAW[0] / "terraclimate").glob("*_*.csv")]
    if not kept:
        raise ValueError("there is no weather record on this disk, so years cannot differ; choose the average weather")
    a, b = min(kept, key=lambda p: far(*p))
    return a, b, far(a, b)


AIR = ("tas", "pr", "pet")


def wolds() -> dict:
    """How wold itself runs the water under trees: steps a month, and the years whose mean depth to water they meet. Read from wold, so that ours cannot fall behind."""
    from wold.exchange import LEVEL_YEARS, MapGround

    return {"water_steps": inspect.signature(MapGround).parameters["water_steps"].default, "level_years": LEVEL_YEARS}


class Water(Process):
    """Publishes the year to come: `year_tas`, `year_pr` and `year_pet` by the month, and in weald's own terms `year_aet_pet_tm` (thirst met by
    habitat, 0 to 1), `year_moisture` (the same over the cell), `year_wetness` (growing months with roots in water, 0 to 1), `year_gdd55` and
    `year_water_depth` (m, by the month). `usual_...` is a mean of these over about the last ten years, and nothing but zeros before the first."""

    name = "water"
    step = exchange = YEAR
    leads = True
    reads = dict.fromkeys((*AIR, "crown_cover"), "last")

    def __init__(self, root, box, land, share, classes, seed: int, weather: str = "recorded", streams: str = "", wet: bool = True, rain: str = "haduk", begins: int = 0, lived=(), water_steps: int = 0, level_years: int = 0, by_square: bool = False, bog=None):
        """streams: one of STREAMS, or "" for the first if wold's river lines are on this disk and the second if not.
        wet: wold's rules of 23 December 2026: grass between crowns, floodplain soil that holds its water, fens, and a floor at sea level. Not wet: as before.
        rain: how it differs between years. haduk: the Met Office's 5 km grid at the middle of the box. terraclimate: the record that gives warmth and evaporation, whose rain swings too little.
        begins: the date of year 0, or 0 for a world without dates. A dated year has its own recorded weather where there is any.
        lived: recorded years this world lives first, in this order, before years are dealt.
        water_steps: of the engine a month; level_years: the trees meet the mean depth to water of this many years. 0 for wold's own; both were 1 here until 24 December 2026.
        by_square: cells under 1 km are worked together by the square kilometre, so that ground water passes between them, and laid back on the cells (wold.engine.squares).
        bog: the ground's own (bog.Bog), whose water is that of open bog."""
        from wold.engine import DRY_GROUND, Engine, Record
        from wold.engine.site import read_cells
        from wold.engine.stream import limits
        from wold.sources import MissingRaw, Raw
        from wold.sources.records import haduk_rain, terraclimate

        if weather not in WEATHER:
            raise ValueError(f"weather must be one of {', '.join(WEATHER)}")
        if streams not in ("", *STREAMS):
            raise ValueError(f"streams must be one of {', '.join(STREAMS)}")
        self.land = land & (share[..., [not c.treeless for c in classes]].sum(-1) > 0)  # a cell that is all lake has no soil to follow
        self.seed, self.weather, self.wet, self.begins = seed, weather, wet, begins
        self.shape = (*land.shape, len(classes))
        places, _ = read_cells(root, box, *np.nonzero(self.land))
        if [*places.habitats, *(["bog"] if bog else [])] != [c.name for c in classes]:
            raise ValueError("wold's engine and the ground name their habitats differently")
        self.bog, self.area, self.squares = bog, bog.area(places.area, self.land) if bog else places.area, None
        self.ground = self.area > 0
        res, at = (box[2] - box[0]) / land.shape[1], np.nonzero(self.land)
        where = (box, res, *at)
        if by_square and res < 1000:
            from wold.engine.squares import squares

            self.squares = squares(places, share[at][:, [not c.treeless for c in classes]].sum(-1), box, res, *at)
            places, where = self.squares.places, (self.squares.bounds, 1000, self.squares.rows, self.squares.columns)
        self.rain, self.record, self.off_km, self.picks, self.stream, raw = rain, None, 0.0, {}, None, Raw(list(RAW), download=False)
        if weather == "recorded" or streams != "river":
            try:
                lon, lat, self.off_km = nearest(box)
                series = terraclimate(raw, lon, lat)
            except (ValueError, MissingRaw):
                if weather == "recorded" or streams:
                    raise
                streams = "river"  # the average year needs no record but to limit what streams lend
        if weather == "recorded" or streams != "river":
            if rain == "haduk":
                series |= {"pr": haduk_rain(raw, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, int(series["years"][0]), int(series["years"][-1]))["pr"]}
            record = Record.of([series])
            self.record = record if weather == "recorded" else None
        if streams != "river":
            try:
                self.stream = limits(places, *where, record, checked(LINES), store(), raw, cache=HOME / "streams")
                places.near = self.stream.near
            except (FileNotFoundError, MissingRaw):
                if streams:
                    raise
        self.lived = list(lived)
        if self.lived and (lost := set(self.lived) - set(self.record.years.tolist() if self.record else [])):
            raise ValueError(f"no weather is recorded for {', '.join(map(str, sorted(lost)))}")
        self.streams = "limited" if self.stream else "river"
        own = wolds()
        self.water_steps, self.level_years = water_steps or own["water_steps"], level_years or own["level_years"]
        self.levels = deque(maxlen=self.level_years)  # depth to water of the last years, newest last
        steps = {"steps": {"simple": self.water_steps, "detailed": self.water_steps}, "level": "start" if self.water_steps == 1 else "mean"}
        self.engine = Engine(places, ["simple"], [self.streams], ["on" if wet else "bare"], **steps, **({} if wet else DRY_GROUND))
        self.felt = {}  # by the year's number, what its weather was like on the whole map, for the page; nothing reads it back
        self.usual = None  # index, wetness and depth to water, a mean that forgets
        self.writes = (*(f"year_{k}" for k in (*AIR, "gdd55", *self.given(self._none()))), *(f"usual_{k}" for k in self.given(self._none())))
        self.filming, self._film = False, []

    def _none(self):
        return {"index": np.zeros(self.shape), "wetness": np.zeros(self.shape)} | ({"depth": np.zeros((*self.shape, 12))} if self.wet else {})

    def start(self, grid, seed):
        self.cell_m = grid.cell_m
        air = np.zeros((*self.shape[:2], 12))
        self.now = dict.fromkeys(AIR, air) | {"gdd55": np.zeros(self.shape[:2])} | self.given(self._none())
        return self.publish()

    def run(self, t0, t1, fields):
        self.accept(fields["crown_cover"])
        for y in range(t0 // YEAR, t1 // YEAR):
            self.now = self.year(y, fields)
            if self.filming:
                self._film.append(((y + 1) * YEAR, self.pixels()))

    def publish(self):
        return {f"year_{k}": v for k, v in self.now.items()} | {f"usual_{k}": v for k, v in self.given(self.usual or self._none()).items()}

    def _pick(self, y: int) -> int:
        from wold.engine import draw

        years, late = self.record.years, 0
        if y < len(self.lived):
            return int(np.flatnonzero(years == self.lived[y])[0])
        if self.begins:
            if len(k := np.flatnonzero(years == self.begins + y)):
                return int(k[0])
            late = max(0, len(years) - LATE) if self.begins + y > years[-1] else 0
        n = len(years) - late  # dealt among these alone, so each comes as often as the next
        if y >= len(self.picks.get(n, ())):
            self.picks[n] = draw(self.seed, n, max(2 * y, 1000))
        return late + int(self.picks[n][y])

    def climate(self, y: int, mean: dict) -> dict:
        """Year y's months, (ny, nx, 12) each, from the average year's."""
        if self.record is None:
            return {k: mean[k] for k in ("tas", "pr", "pet")}
        k, r = self._pick(y), self.record
        return {"tas": mean["tas"] + r.tas[k, 0], "pr": mean["pr"] * r.pr[k, 0], "pet": mean["pet"] * r.pet[k, 0]}

    def _map(self, v, fill):
        out = np.full(self.shape, float(fill))
        out[self.land] = np.where(self.ground, v[0], fill)
        return out

    def year(self, y: int, mean: dict) -> dict:
        c = self.climate(y, mean)
        months = {k: (self.squares.climate(v[self.land]) if self.squares else v[self.land])[None] for k, v in c.items()}
        if self.stream:
            months["flow"] = self.stream.flow[self._pick(y) if self.record else -1][self.stream.index][None]
        out = self.engine.year(months)
        if self.squares:
            out = {k: self.squares.lay(out[k]) for k in ("index", "wetness", *(["water_depth"] if self.wet else []))}
        if self.bog:
            out = self.bog.year(out, {k: v[self.land] for k, v in c.items()})
        new = {k: self._map(out[k], f) for k, f in (("index", 1.0), ("wetness", 0.0))}
        if self.wet:
            new["depth"] = np.full((*self.shape, 12), DRY_M)
            new["depth"][self.land] = self._depth(out["water_depth"][0])
        fades = lambda k: MEMORY if k != "depth" or self.level_years == 1 else 1  # the depth is a mean of years as it comes  # noqa: E731
        self.usual = new if self.usual is None else {k: v + (new[k] - v) / fades(k) for k, v in self.usual.items()}
        self._feel(y, c, new["index"])
        return c | {"gdd55": (np.maximum(c["tas"] - rules.TM_DTT, 0.0) * MONTH_DAYS).sum(-1)} | self.given(new)

    def _depth(self, depth):
        """What the trees are told of the depth to water: the mean of the last years, as wold tells it."""
        if self.level_years == 1:
            return np.where(self.ground[..., None], np.minimum(np.nan_to_num(depth, nan=DRY_M), DRY_M), DRY_M)
        self.levels.append(np.where(np.isnan(depth), 2 * ROOTED_M, depth).astype("f4"))
        return np.where(self.ground[..., None], np.minimum(np.mean(self.levels, 0, dtype=float), DRY_M), DRY_M)

    def _feel(self, y: int, c: dict, index):
        part = np.zeros(self.shape)
        part[self.land] = self.area
        summer = lambda v: v[self.land][:, 5:8]  # noqa: E731
        self.felt[y] = {"warm": c["tas"][self.land].mean(), "summer": summer(c["tas"]).mean(), "winter": c["tas"][self.land][:, [0, 1, 11]].mean(),
                        "rain": summer(c["pr"]).sum(1).mean(), "drink": 100 * (index * part).sum() / part.sum()}
        self.felt = {k: v for k, v in self.felt.items() if k > y - 20}

    def given(self, now: dict) -> dict:
        """The index and wetness as weald's fields."""
        part = np.zeros(self.shape)
        part[self.land] = self.area
        return {"aet_pet_tm": now["index"], "wetness": now["wetness"], "moisture": (now["index"] * part).sum(-1)} | ({"water_depth": now["depth"]} if self.wet else {})

    def accept(self, cover):
        cover = np.asarray(cover, float)[self.land][None]
        self.engine.accept(self.squares.cover(cover) if self.squares else cover[..., :-1] if self.bog else cover)

    def state(self) -> dict:
        e = self.engine
        return {k: np.array(v) for k, v in e.state.items()} | {"seen": np.array(e.seen), "books": np.array(e.books)} | {f"usual/{k}": v for k, v in (self.usual or {}).items()} | ({"levels": np.array(self.levels)} if self.levels else {}) | (self.bog.state() if self.bog else {})

    def load(self, state: dict):
        e = self.engine
        e.state = {k: np.ascontiguousarray(state[k]).copy() for k in e.state}
        e.seen, e.books = np.array(state["seen"]), np.array(state["books"])
        self.usual = {k: np.array(state[f"usual/{k}"]) for k in self._none()} if "usual/index" in state else None
        self.levels = deque(state.get("levels", ()), maxlen=self.level_years)
        if self.bog:
            self.bog.load(state)

    def maps(self) -> dict:
        """Cell means over the last years, 0 to 1: thirst met, and growing months with roots in water. None before the first year."""
        if self.usual is None:
            return {}
        a = np.zeros(self.shape)
        a[self.land] = self.area
        return {k: np.where(self.land, (v * a).sum(-1) / np.maximum(a.sum(-1), 1e-9), 0.0) for k, v in self.usual.items() if k != "depth"}

    def look(self) -> list:
        return [dict(key="thirst", group="Water", label="Thirst met", type="ramp", ramp="wet", status="modelled", unit="%", per=100 / 255, max=100, text="Water the trees' ground gave over what they wanted, over about the last ten years, by wold's engine."),
                dict(key="soaked", group="Water", label="Roots in water", type="ramp", ramp="wet", status="modelled", unit="%", per=100 / 255, max=100, text="Share of the root zone under water in the growing months, over about the last ten years, by wold's engine. How wet low ground should be is not settled.")]

    def pixels(self) -> dict:
        m = self.maps()
        return {k: np.round(255 * m[v]).astype("u1") if m else np.zeros(self.shape[:2], "u1") for k, v in (("thirst", "index"), ("soaked", "wetness"))}

    def film(self) -> dict:
        out, self._film = dict(self._film), []
        return out

    def notes(self) -> list:
        return [dict(what="Weather and water", status="modelled", text="wold's engine, year by year: soil, snow and a water table in every habitat, and the trees' own shade and thirst. "
                    + ("Streams lend what they carry that month, to the ground they reach; what one square kilometre takes is not missed by the next. " if self.stream else "Streams lend water without limit, so dry years beside them are too mild. ")
                    + ((f"Each year from {self.record.years[0]} to {self.record.years[-1]} has its own weather; later ones are dealt from the last {LATE} of them, which is assumed: no change of climate to come. Weather is told as" if self.begins else f"Years are dealt from {self.record.years[0]} to {self.record.years[-1]}, as")
                       + f" departures recorded {self.off_km:.0f} km from here" + (", the rain by the Met Office's 5 km grid." if self.rain == "haduk" else ".") if self.record else "Every year is the average year.") + " Trees, fire and deer all live the same year."
                     + (" Cells this small pass each other no water under ground, so valley floors are too dry: at 100 m by 0.34 m on the Humber and 0.12 in Breckland, on wold's own trial; at 250 m it is not measured." if self.cell_m < 1000 and not self.squares else " Its water is worked by the square kilometre and laid on the cells by kind of ground, so a hollow is no wetter than the rest of its kind there. In the Lakes at 100 m that leaves 35 % of the valley floor wet where wold's 1 km ground has 43." if self.squares else ""))]
