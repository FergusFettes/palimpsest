"""What a model must offer to join a world, and the board its fields are pinned to.

Time is a whole number of months since the start. A process covers its steps after they have passed: the
step [s, s + step) runs once the world has reached its end.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MONTH, SEASON, YEAR = 1, 3, 12
Fields = dict[str, np.ndarray]


@dataclass(frozen=True)
class Grid:
    """The one grid every part of a world shares. Row 0 is the north edge. (y0, x0, NY, NX) place it on a
    parent lattice, so random draws keyed by cell do not depend on the box."""

    ny: int
    nx: int
    cell_m: float
    land: np.ndarray
    y0: int = 0
    x0: int = 0
    NY: int | None = None
    NX: int | None = None

    @property
    def shape(self):
        return self.ny, self.nx

    @property
    def cell_ha(self) -> float:
        return self.cell_m**2 / 1e4

    def centres(self):
        """(x, y) of cell centres, metres from the north-west corner."""
        y, x = (np.mgrid[0 : self.ny, 0 : self.nx] + 0.5) * self.cell_m
        return x, y

    def disc(self, place, radius: float) -> np.ndarray:
        """Cells whose centre is within radius of (x, y), and always the cell that holds the point."""
        x, y = self.centres()
        hit = np.hypot(x - place[0], y - place[1]) <= radius
        hit[int(place[1] // self.cell_m), int(place[0] // self.cell_m)] = True
        return hit

    def share(self, place, radius: float) -> np.ndarray:
        """Share of each cell's area inside the circle, so a circle covers the same ground at any cell size."""
        c, (cx, cy) = self.cell_m, place
        x0, y0 = np.arange(self.nx) * c, np.arange(self.ny)[:, None, None] * c
        a = np.clip(cx - radius, x0, x0 + c)
        w = np.clip(cx + radius, x0, x0 + c) - a
        x = a[:, None] + w[:, None] * (np.arange(64) + 0.5) / 64
        half = np.sqrt(np.maximum(radius**2 - (x - cx) ** 2, 0.0))
        tall = np.clip(cy + half, y0, y0 + c) - np.clip(cy - half, y0, y0 + c)
        return np.clip(tall.mean(-1) * w / c**2, 0.0, 1.0)


class Process:
    """Acts everywhere at each of its steps, and meets the other parts only through fields.

    step      months in one of its own steps.
    exchange  months between publications, a multiple of step. It sets how old its fields can be when others
              read them. It does not change what the process itself reads.
    reads     field -> "last" (as it stood when the step began) or "mean" (time-weighted over the step).
    """

    name = "process"
    step = YEAR
    exchange = YEAR
    reads: dict[str, str] = {}
    writes: tuple[str, ...] = ()
    visible: tuple[str, ...] = ()  # written fields an actor may see
    handles: tuple[str, ...] = ()  # command kinds that change this process
    knobs: tuple[dict, ...] = ()  # experimenter settings: key, label, min, max, step, value, unit

    def start(self, grid: Grid, seed: int) -> Fields:
        """Every field in `writes`, as it stands at time 0."""
        raise NotImplementedError

    def begin(self, fields: Fields) -> None:
        """Called once, with the starting fields named in `reads`."""

    def run(self, t0: int, t1: int, fields: Fields) -> None:
        """Cover the whole steps in [t0, t1). `fields` holds for all of them."""

    def publish(self) -> Fields:
        return {}

    def effect(self, kind: str, share: np.ndarray, what: str) -> tuple[float, dict]:
        """Carry out an accepted command on a share (0 to 1) of each cell. Returns how much of it was done (0 to 1,
        which scales the price) and what it did, as plain numbers."""
        raise NotImplementedError

    def turn(self, knob: str, value: float) -> None:
        """An experimenter moved a knob."""
        raise KeyError(knob)

    def state(self) -> Fields:
        return {}

    def load(self, state: Fields) -> None:
        pass

    def notes(self) -> list[dict]:
        """What this part rests on: {what, status: measured | prior | invented, text}."""
        return []


class Board:
    """Published fields with their dates, back to the oldest value a process still has to read."""

    def __init__(self):
        self.past: dict[str, list[tuple[int, np.ndarray]]] = {}

    def post(self, t: int, fields: Fields) -> None:
        for k, v in fields.items():
            v = np.array(v)
            v.flags.writeable = False
            h = self.past.setdefault(k, [])
            if h and h[-1][0] == t:
                h.pop()
            h.append((t, v))

    def now(self, k: str) -> np.ndarray:
        return self.past[k][-1][1]

    def date(self, k: str) -> int:
        return self.past[k][-1][0]

    def _spans(self, k: str, how: str, s: int, e: int) -> list[tuple[int, int]]:
        """[(index into past, months)] a step [s, e) reads."""
        h = self.past[k]
        first = max(i for i, (t, _) in enumerate(h) if t <= s)
        if how == "last":
            return [(first, e - s)]
        idx = [first] + [i for i in range(first + 1, len(h)) if h[i][0] < e]
        t = [s] + [h[i][0] for i in idx[1:]] + [e]
        return [(i, t[j + 1] - t[j]) for j, i in enumerate(idx)]

    def segments(self, reads: dict[str, str], t0: int, t1: int, step: int):
        """Split [t0, t1) into runs of whole steps that read the same values: (start, end, fields)."""
        key, begun = None, t0
        for s in [*range(t0, t1, step), None]:
            new = None if s is None else {k: self._spans(k, how, s, s + step) for k, how in reads.items()}
            if key is not None and new != key:
                end = t1 if s is None else s
                yield begun, end, {k: self._value(k, sp) for k, sp in key.items()}
                begun = s
            key = new

    def _value(self, k, spans):
        h = self.past[k]
        if len(spans) == 1:
            return h[spans[0][0]][1]
        return sum(h[i][1] * float(w) for i, w in spans) / sum(w for _, w in spans)

    def trim(self, needed: dict[str, int]) -> None:
        for k, h in self.past.items():
            t = needed.get(k, h[-1][0])
            keep = max(i for i, (ti, _) in enumerate(h) if ti <= max(t, h[0][0]))
            del h[:keep]
