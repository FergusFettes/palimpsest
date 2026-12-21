"""Actors choose. Each gets a view and returns commands. A player is an actor with no policy: its commands
come from outside. What an actor can see is decided here and nowhere else."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .commands import RULES, Command
from .parts import SEASON, Fields, Grid


@dataclass(frozen=True)
class View:
    """Everything an actor knows. Unseen cells are NaN in every field."""

    time: int
    name: str
    place: tuple[float, float]
    work: float
    grid: Grid  # its land mask is True only on land in sight
    seen: np.ndarray
    fields: Fields
    dates: dict[str, int]  # month each field was published


def view(world, account, seen: np.ndarray) -> View:
    fields, dates = {}, {}
    for p in world.parts:
        for k in p.visible:
            v = np.array(world.board.now(k), float)
            v[~seen] = np.nan
            fields[k], dates[k] = v, world.board.date(k)
    g = world.grid
    grid = Grid(g.ny, g.nx, g.cell_m, g.land & seen, g.y0, g.x0, g.NY, g.NX)
    return View(world.t, account.name, account.place, account.balance(world.t), grid, seen, fields, dates)


def whole_map(world, account) -> View:
    return view(world, account, np.ones(world.grid.shape, bool))


def within(radius: float):
    def see(world, account) -> View:
        return view(world, account, world.grid.disc(account.place, radius))

    return see


def view_of(world, account) -> View:
    see = whole_map if account.sight is None else within(account.sight)
    return see(world, account)


class Clearer:
    """A fixture that shows the interface works. It fells the nearest closed canopy it can see, goes there,
    and otherwise walks on. It models nobody."""

    every = SEASON

    def __init__(self, radius: float = 150.0, closed: float = 0.5):
        self.radius, self.closed = radius, closed

    def act(self, v: View) -> list[Command]:
        x, y = v.grid.centres()
        d = np.hypot(x - v.place[0], y - v.place[1])

        def to(score):
            i = np.unravel_index(np.argmin(score), score.shape)
            return float(x[i]), float(y[i])

        wood = v.grid.land & (np.nan_to_num(v.fields["cover"]) > self.closed)
        if wood.any():
            at = to(np.where(wood, d, np.inf))
            cost = (v.grid.disc(at, self.radius) & v.grid.land).sum() * v.grid.cell_ha * RULES["clear"].per_ha
            if cost + np.hypot(at[0] - v.place[0], at[1] - v.place[1]) / 1000 > v.work:
                return []
            return [Command(v.name, v.time, "clear", at, self.radius), Command(v.name, v.time, "move", at)]
        # nothing to fell: walk to the edge of sight, turning a quarter each year
        turn = 2 * np.pi * (v.time // 12 % 4) / 4 + 0.7
        ahead = (x - v.place[0]) * np.cos(turn) + (y - v.place[1]) * np.sin(turn)
        if not v.grid.land.any():
            return []
        return [Command(v.name, v.time, "move", to(np.where(v.grid.land, -ahead, np.inf)))]


POLICIES = {"clearer": Clearer}
