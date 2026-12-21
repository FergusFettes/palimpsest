"""Commands from actors, and experiments from whoever runs the world. Two types on purpose: an actor pays
and is bound by the rules, an experimenter is not, and a scientific run refuses the second."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from .parts import YEAR


@dataclass(frozen=True)
class Command:
    """One request, whoever sends it.

    time: month it is meant for. place: (x, y) metres from the north-west corner. size: radius in metres.
    what: the variant, for kinds that need one (which taxon to plant)."""

    actor: str
    time: int
    kind: str
    place: tuple[float, float]
    size: float = 0.0
    what: str = ""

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

    def as_dict(self) -> dict:
        return asdict(self) | {"place": list(self.place)}


@dataclass(frozen=True)
class Experiment:
    """A change no actor could make: a knob of one part, set to a value."""

    time: int
    part: str
    knob: str
    value: float

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Kind:
    """The rule for one kind of command. Costs are in work units; one unit clears a hectare. The numbers are
    invented for play and describe nobody."""

    max_size: float
    min_size: float = 0.0
    per_ha: float = 0.0
    per_km: float = 0.0


RULES = {
    "clear": Kind(min_size=10.0, max_size=2000.0, per_ha=1.0),
    "plant": Kind(min_size=10.0, max_size=2000.0, per_ha=2.0),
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

    def balance(self, t: int) -> float:
        return min(WORK_MAX, self.work + WORK_PER_YEAR * (t - self.paid_to) / YEAR)

    def pay(self, t: int, cost: float) -> None:
        self.work, self.paid_to = self.balance(t) - cost, t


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
    share = grid.share(cmd.place, cmd.size) * grid.land
    ha = float(share.sum()) * grid.cell_ha
    if cmd.kind != "move" and ha <= 0:
        raise Refused("there is no land there")
    km = math.hypot(x - account.place[0], y - account.place[1]) / 1000
    cost = rule.per_ha * ha + rule.per_km * km
    if cost > account.balance(now):
        raise Refused(f"needs {cost:.0f} work and {account.name} has {account.balance(now):.0f}")
    return share, ha, cost
