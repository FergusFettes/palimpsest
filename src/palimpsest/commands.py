"""Commands from actors, and experiments from whoever runs the world. Two types on purpose: an actor pays
and is bound by the rules, an experimenter is not, and a scientific run refuses the second."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from .parts import YEAR, painted


@dataclass(frozen=True)
class Command:
    """One request, whoever sends it.

    time: month it is meant for. place: (x, y) metres from the north-west corner. size: radius in metres.
    what: the variant, for kinds that need one (which taxon to plant). path: a brush stroke of that radius through
    these points, instead of one circle at place."""

    actor: str
    time: int
    kind: str
    place: tuple[float, float]
    size: float = 0.0
    what: str = ""
    path: tuple = ()

    def __post_init__(self):
        for k, t in dict(actor=str, kind=str, what=str).items():
            if not isinstance(getattr(self, k), t):
                raise ValueError(f"{k} must be text")
        if isinstance(self.time, bool) or not isinstance(self.time, int):
            raise ValueError("time must be a whole number of months")
        try:
            x, y = (float(v) for v in self.place)
            object.__setattr__(self, "place", (x, y))
            object.__setattr__(self, "size", float(self.size))
        except TypeError as e:
            raise ValueError("place must be two numbers and size one") from e
        if not all(map(math.isfinite, (*self.place, self.size))):
            raise ValueError("place and size must be finite")
        if not isinstance(self.path, (list, tuple)) or len(self.path) > Paint.MOST_POINTS:
            raise ValueError(f"a stroke has at most {Paint.MOST_POINTS} points")
        object.__setattr__(self, "path", tuple(tuple(_number(v, "a point", -1e7, 1e7) for v in _two(p)) for p in self.path))

    def as_dict(self) -> dict:
        d = asdict(self) | {"place": list(self.place), "path": [list(p) for p in self.path]}
        return d if self.path else {k: v for k, v in d.items() if k != "path"}


@dataclass(frozen=True)
class Experiment:
    """A change no actor could make: a knob of one part, set to a value."""

    time: int
    part: str
    knob: str
    value: float

    def as_dict(self) -> dict:
        return asdict(self)


def _pair(v, what, lo, hi):
    try:
        a, b = (float(x) for x in v)
    except (TypeError, ValueError) as e:
        raise ValueError(f"{what} must be two numbers") from e
    if not lo <= a <= b <= hi:
        raise ValueError(f"{what} must run from low to high, between {lo:g} and {hi:g}")
    return [a, b]


def _number(v, what, lo, hi):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise ValueError(f"{what} must be between {lo:g} and {hi:g}")
    return float(v)


@dataclass(frozen=True)
class Paint:
    """Trees set down or taken away by whoever runs the world, free of cost and of the rules.

    area:  {"shape": "all"} | {"shape": "brush", "points": [[x, y], ...], "radius": m} | {"shape": "outline", "points": [...]}
    where: ground it is kept to: {"height": [m, m], "slope": [deg, deg], "habitats": [names]}, each optional
    how:   {"mode": "replace" | "fill" | "clear", "amount": {"cover": %} | {"stems": per ha},
            "mix": [{"what": species, "share": number, "ages": [years, years]}, ...]}"""

    time: int
    area: dict
    where: dict
    how: dict

    MOST_POINTS = 600

    @classmethod
    def from_dict(cls, q: dict) -> Paint:
        """Checked and in one written form, so what is logged is what was done."""
        area, where, how = (q.get(k) or {} for k in ("area", "where", "how"))
        if not all(isinstance(x, dict) for x in (area, where, how)):
            raise ValueError("area, where and how must be objects")
        shape = area.get("shape")
        if shape not in ("all", "brush", "outline"):
            raise ValueError("area must be all, a brush stroke or an outline")
        a = {"shape": shape}
        if shape != "all":
            pts = area.get("points")
            if not isinstance(pts, list) or not (1 if shape == "brush" else 3) <= len(pts) <= cls.MOST_POINTS:
                raise ValueError(f"a {shape} needs {'1' if shape == 'brush' else '3'} to {cls.MOST_POINTS} points")
            a["points"] = [[_number(v, "a point", -1e7, 1e7) for v in _two(p)] for p in pts]
            if shape == "brush":
                a["radius"] = _number(area.get("radius"), "the brush radius", 10, 20_000)
        w = {}
        if where.get("height") is not None:
            w["height"] = _pair(where["height"], "height", -500, 5000)
        if where.get("slope") is not None:
            w["slope"] = _pair(where["slope"], "slope", 0, 90)
        if where.get("habitats") is not None:
            if not isinstance(where["habitats"], list) or not where["habitats"] or not all(isinstance(x, str) for x in where["habitats"]):
                raise ValueError("choose at least one habitat")
            w["habitats"] = sorted(set(where["habitats"]))
        mode = how.get("mode", "replace")
        if mode not in ("replace", "fill", "clear"):
            raise ValueError("mode must be replace, fill or clear")
        h = {"mode": mode}
        if mode != "clear":
            amount = how.get("amount")
            if not isinstance(amount, dict) or len(amount) != 1 or next(iter(amount)) not in ("cover", "stems"):
                raise ValueError("amount must be a cover in % or a number of stems per hectare")
            k, v = next(iter(amount.items()))
            h["amount"] = {k: _number(v, k, 1, 100 if k == "cover" else 20_000)}
            mix = how.get("mix")
            if not isinstance(mix, list) or not 1 <= len(mix) <= 20 or not all(isinstance(m, dict) and isinstance(m.get("what"), str) for m in mix):
                raise ValueError("a mix needs 1 to 20 species")
            h["mix"] = [{"what": m["what"], "share": _number(m.get("share"), "a share", 0, 1e6), "ages": _pair(m.get("ages"), "ages", 0, 1000)} for m in mix]
            if not sum(m["share"] for m in h["mix"]) > 0:
                raise ValueError("the shares of a mix cannot all be 0")
        return cls(int(q["time"]), a, w, h)

    def as_dict(self) -> dict:
        return asdict(self)


EDGES = ("north", "east", "south", "west")


@dataclass(frozen=True)
class Drift:
    """What seed blows in from outside the map, from now on. Set by whoever runs the world, like paint.

    how: {"edges": [], "amount": {"seeds": per m² a year}, "mix": {species: share}} for the same seed everywhere, or
         {"edges": [names], "amount": {"cover": %}, "mix": {...}} for a wood of that crown cover beyond those edges.
         "around": True takes the seed of the history's cells around an opened box, and none of the rest counts.
         "native": "today" lets in only the species native to each place today; "" lets in all"""

    time: int
    how: dict

    @classmethod
    def from_dict(cls, q: dict) -> Drift:
        how = q.get("how")
        if not isinstance(how, dict) or set(how) - {"native", "around"} != {"edges", "amount", "mix"} or not all(isinstance(how[k], t) for k, t in (("edges", list), ("amount", dict), ("mix", dict))):
            raise ValueError("seed from outside needs edges, amount and mix")
        if how.get("native", "") not in ("", "today"):
            raise ValueError("native must be 'today' or empty")
        if not all(e in EDGES for e in how["edges"]):
            raise ValueError(f"an edge is one of {', '.join(EDGES)}")
        k, most = ("cover", 100) if how["edges"] else ("seeds", 1000)
        if set(how["amount"]) != {k}:
            raise ValueError(f"the amount must be given as {k}")
        mix = {str(t): _number(v, "a share", 0, 1e6) for t, v in how["mix"].items()}
        if len(mix) > 100 or not sum(mix.values()) > 0:
            raise ValueError("the shares of a mix cannot all be 0")
        return cls(int(q["time"]), ({"around": True} if how.get("around") is True else {}) | {"native": how.get("native", ""), "edges": [e for e in EDGES if e in how["edges"]], "amount": {k: _number(how["amount"][k], k, 0, most)}, "mix": mix})

    def as_dict(self) -> dict:
        return asdict(self)


def _two(p):
    if not isinstance(p, (list, tuple)) or len(p) != 2:
        raise ValueError("a point is two numbers")
    return p


@dataclass(frozen=True)
class Kind:
    """The rule for one kind of command. Costs are in work units; one unit clears a hectare. The numbers are
    invented for play and describe nobody."""

    max_size: float
    min_size: float = 0.0
    per_ha: float = 0.0
    per_km: float = 0.0


RULES = {
    "clear": Kind(min_size=10.0, max_size=10_000.0, per_ha=1.0),
    "plant": Kind(min_size=10.0, max_size=10_000.0, per_ha=2.0),
    "move": Kind(max_size=0.0, per_km=1.0),
}
WORK_START, WORK_PER_YEAR, WORK_MAX = 1000.0, 100.0, 2000.0


@dataclass
class Account:
    """What the world keeps about an actor."""

    name: str
    place: tuple[float, float]
    work: float = WORK_START
    paid_to: int = 0
    policy: str | None = None
    settings: dict | None = None
    sight: float | None = None  # metres; None: the whole map
    free: bool = False  # its work has no limit and is not counted down

    def balance(self, t: int) -> float:
        return min(WORK_MAX, self.work + WORK_PER_YEAR * (t - self.paid_to) / YEAR)

    def pay(self, t: int, cost: float) -> None:
        if self.free:
            return
        self.work, self.paid_to = self.balance(t) - cost, t


@dataclass(frozen=True)
class Light:
    """An experimenter starts a fire at a place, in weather they choose. Not a command: nobody in the world did it."""

    time: int
    place: tuple[float, float]
    how: dict  # month 1 to 12, dry_days, wind (m/s), source (compass bearing it blows from), hours

    LIMITS = {"month": (1, 12), "dry_days": (0, 60), "wind": (0, 25), "source": (0, 360), "hours": (0.1, 12)}

    @classmethod
    def from_dict(cls, d: dict) -> Light:
        how = d.get("how")
        if not isinstance(how, dict) or set(how) != set(cls.LIMITS):
            raise ValueError(f"a fire needs {', '.join(cls.LIMITS)}")
        how = {k: _number(how[k], k, *cls.LIMITS[k]) for k in cls.LIMITS}
        return cls(int(d["time"]), tuple(_number(v, "a place", -1e7, 1e7) for v in _two(d["place"])), how | {k: int(how[k]) for k in ("month", "dry_days")})

    def as_dict(self) -> dict:
        return {"time": self.time, "place": list(self.place), "how": self.how}


@dataclass(frozen=True)
class Blow:
    """An experimenter sends one storm over the whole map. Not a command: nobody in the world did it."""

    time: int
    how: dict  # gust: m/s, 3 seconds, 10 m over open ground, the same everywhere

    @classmethod
    def from_dict(cls, d: dict) -> Blow:
        how = d.get("how")
        if not isinstance(how, dict) or set(how) != {"gust"}:
            raise ValueError("a storm needs a gust")
        return cls(int(d["time"]), {"gust": _number(how["gust"], "gust", 0, 80)})

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Fence:
    """A deer fence put up round an area, or taken down inside it, by whoever runs the world. Not a command: it is free."""

    time: int
    area: dict  # as in Paint
    up: bool

    @classmethod
    def from_dict(cls, d: dict) -> Fence:
        return cls(int(d["time"]), Paint.from_dict({"time": d["time"], "area": d.get("area"), "how": {"mode": "clear"}}).area, bool(d["up"]))

    def as_dict(self) -> dict:
        return asdict(self)


class Refused(Exception):
    pass


def judge(cmd: Command, account: Account | None, grid, now: int, handled: set[str]):
    """(share of each cell, hectares, cost) of a legal command, or Refused. The same for every sender. Says nothing about what the
    sender can see."""
    rule = RULES.get(cmd.kind)
    if account is None:
        raise Refused(f"no actor called {cmd.actor!r} in this world")
    if rule is None or (cmd.kind != "move" and cmd.kind not in handled):
        raise Refused(f"nothing in this world can carry out {cmd.kind!r}")
    if cmd.time < now:
        raise Refused("that month has passed")
    x, y = cmd.place
    if not (0 <= x < grid.nx * grid.cell_m and 0 <= y < grid.ny * grid.cell_m):
        raise Refused("that place is off the map")
    if not rule.min_size <= cmd.size <= rule.max_size:
        raise Refused(f"size must be between {rule.min_size:g} and {rule.max_size:g} m")
    if cmd.kind == "move" and not grid.disc(cmd.place, 0.0)[grid.land].any():
        raise Refused("there is no land there")
    share = painted(grid, {"shape": "brush", "points": cmd.path, "radius": cmd.size}) if cmd.path else grid.share(cmd.place, cmd.size)
    share = share * grid.land
    ha = float(share.sum()) * grid.cell_ha
    if cmd.kind != "move" and ha <= 0:
        raise Refused("there is no land there")
    km = math.hypot(x - account.place[0], y - account.place[1]) / 1000
    cost = rule.per_ha * ha + rule.per_km * km
    if not account.free and cost > account.balance(now):
        raise Refused(f"needs {cost:.0f} work and {account.name} has {account.balance(now):.0f}")
    return share, ha, cost
