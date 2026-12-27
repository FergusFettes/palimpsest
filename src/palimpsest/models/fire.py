"""Fire: where one starts, how it spreads from cell to cell, how hard it burns and when it goes out. It knows
what there is to burn only as shares of needle trees, broadleaves and open ground, and leaves the question of which trees
live to the part that owns them.

A fire is an ellipse that grows from a point, stretched by wind and slope. Where fuel and slope change from cell to cell
it reaches each place by the quickest way there, so the order of the cells cannot matter.

  Moisture of fine dead fuel   Canadian FWI system, daily drying (Van Wagner 1987, eqs. 4, 6, 8a, 9), here over a dry spell of steady weather
  Spread under trees           Canadian FBP system (1992; Wotton et al. 2009): C-3 for needles, D-1 for bare broadleaves, 0.2 of it in leaf;
                               eq. 54 for how far down the fuel is dry
  Spread on open ground        heather burns in the Cairngorms: R = -0.147 + 0.0011 h² v (Davies et al. 2006, eq. 1, h in cm)
  Slope, shape, intensity      FBP eqs. 39 to 50, 69, 75 to 83, as mended in Wotton et al. 2009 (eqs. 39a to 41b; errata to 77 and 80)
  Chance to take, duration     SPITFIRE eqs. 7 and 14, and its 50 kW/m limit (Thonicke et al. 2010)
The Canadian equations hold for ground fuel; crowns that burn (FBP eqs. 56 to 58) are left out."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..commands import Refused
from ..parts import YEAR, Process

NEEDLE, BROAD, OPEN = range(3)
C3, D1 = (110.0, 0.0444, 3.0), (30.0, 0.0232, 1.6)
IN_LEAF = range(4, 10)  # May to October
LEAFY = 0.2  # speed in broadleaves in leaf beside bare ones: the report assumes it of the broadleaf part of a mixed wood (FBP eq. 28), for want of any fire measured; here it holds for all broadleaves. 0 is the only published guidance at BUILDUP: none under 70 (Alexander 2010, p. 208: for interim use, one aspen stand, not shown by its tests)
BUILDUP = 30.0  # the Canadian index of how far down the fuel is dry, in every fire alike
DEEP = tuple(math.exp(50 * math.log(q) * (1 / BUILDUP - 1 / usual)) for q, usual in ((0.75, 62.0), (0.90, 32.0)))  # speed at that index beside the usual one: needles, bare broadleaves
MONTH_DAYS = np.array([31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])

# Stand-ins, until wold or weald publishes the thing itself. None was adjusted to fit a fire record.
HEATHER_CM = 30.0  # all ground not under trees counts as heather this tall
CREEP = 0.5  # m/min, the slowest of the fifteen Cairngorm fires
FUEL_KG = np.array([0.6, 0.6, 0.7])  # kg/m² burned: FBP eqs. 11 and 16 at BUILDUP give 0.60 and 0.63; heather from the range of intensity over spread in Davies
WET_AFTER_RAIN = 150.0  # % moisture of fine fuel after a wet day
EXTINCTION = 30.0  # % moisture above which nothing takes
GREEN = 5.5  # open ground in leaf takes fire this many times less often (Nikonovas et al. 2024: "a factor of 5-6")
RAIN_HALF = 4.0  # mm a day at which half of days are wet
YEAR_SPREAD = 0.5  # spread (log) of a month's rain between years, where no recorded rain is given
HOT_SPREAD = 3.0  # °C, spread of a day's maximum about the month's
WIND_MEAN = 4.5  # m/s at 10 m
REGROWTH = 10  # years until burned ground has its fuel back, a tenth a year
PATCH_M = 25.0  # width of the patches that ground which can burn and ground which cannot lie in
REACH = (0.5, 2, 5, 10, 20, 40, 80)  # patches a fire would cross each way if all could burn
THROUGH = np.array([  # its pace where only 0.05, 0.10 ... 1 of the ground can burn, by REACH: tools/joined.py
    1 / np.sqrt(np.arange(1, 21) / 20),  # inside one patch: the area is the same whatever lies around
    (1.37, 1.08, 0.97, 0.93, 0.90, 0.90, 0.90, 0.90, 0.91, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98, 0.99, 0.99, 1.00),
    (0.58, 0.46, 0.42, 0.42, 0.43, 0.46, 0.49, 0.54, 0.59, 0.64, 0.70, 0.75, 0.80, 0.85, 0.89, 0.93, 0.96, 0.98, 0.99, 1.00),
    (0.30, 0.23, 0.22, 0.21, 0.22, 0.24, 0.27, 0.32, 0.37, 0.45, 0.53, 0.62, 0.71, 0.80, 0.87, 0.92, 0.96, 0.98, 0.99, 1.00),
    (0.14, 0.11, 0.11, 0.11, 0.11, 0.12, 0.14, 0.16, 0.19, 0.28, 0.37, 0.51, 0.66, 0.79, 0.89, 0.94, 0.97, 0.99, 1.00, 1.00),
    (0.07, 0.06, 0.05, 0.05, 0.05, 0.05, 0.06, 0.08, 0.10, 0.14, 0.26, 0.44, 0.67, 0.84, 0.91, 0.96, 0.98, 0.99, 1.00, 1.00),
    (0.04, 0.03, 0.03, 0.03, 0.03, 0.03, 0.04, 0.04, 0.05, 0.07, 0.17, 0.45, 0.76, 0.89, 0.95, 0.97, 0.99, 0.99, 1.00, 1.00),
])  # fmt: skip
LEAST_KW = 50.0


@dataclass(frozen=True)
class Weather:
    """The day a fire starts. wind in m/s, `source` the compass bearing it blows from."""

    month: int
    dry_days: int
    t_max: float
    t_dew: float
    wind: float
    source: float

    @property
    def moisture(self) -> float:
        return float(moisture(self.t_max, humidity(self.t_max, self.t_dew), 3.6 * self.wind, self.dry_days))


def humidity(t, dew):
    def e(x):
        return math.exp(17.27 * x / (x + 237.3))

    return 100 * min(1.0, e(dew) / e(t))


def moisture(t, rh, kmh, days):
    """% moisture of fine dead fuel after `days` dry days alike, from WET_AFTER_RAIN."""
    ed = 0.942 * rh**0.679 + 11 * math.exp((rh - 100) / 10) + 0.18 * (21.1 - t) * (1 - math.exp(-0.115 * rh))
    k = 0.424 * (1 - (rh / 100) ** 1.7) + 0.0694 * math.sqrt(kmh) * (1 - (rh / 100) ** 8)
    return ed + (WET_AFTER_RAIN - ed) * 10 ** (-k * 0.581 * math.exp(0.0365 * t) * days)


def takes(m):
    return max(0.0, 1 - m / EXTINCTION)


def minutes(danger):
    """How long a fire burns on average."""
    return 241 / (1 + 240 * math.exp(-11.06 * danger))


def _dry(m):
    return 0.208 * 91.9 * math.exp(-0.1386 * m) * (1 + m**5.31 / 4.93e7)


def _wind(kmh):
    return np.where(kmh < 40, np.exp(0.05039 * np.minimum(kmh, 40)), 12 * (1 - np.exp(-0.0818 * (np.maximum(kmh, 40) - 28))))


def _canadian(isi, fuel):
    a, b, c = fuel
    return a * (1 - np.exp(-b * isi)) ** c


def _heather(kmh):
    return np.maximum(CREEP, -0.147 + 0.0011 * HEATHER_CM**2 * kmh / 3.6)


@dataclass
class Ellipse:
    """A cell's fire after one minute: half length, half width, how far the centre has moved, and the bearing of the head in
    radians from east towards south. `head` is the intensity at the front, kW/m, and `fuel` what burns, kg/m²."""

    a: np.ndarray
    b: np.ndarray
    c: np.ndarray
    way: np.ndarray
    fuel: np.ndarray

    def rate(self, angle):
        """m/min in a direction."""
        u, v = np.cos(angle - self.way), np.sin(angle - self.way)
        a2, b2 = self.a**2, self.b**2
        with np.errstate(divide="ignore", invalid="ignore"):  # ground that carries no fire has no ellipse; whoever asks passes it by
            p, q = u * u / a2 + v * v / b2, u * self.c / a2
            return (q + np.sqrt(np.maximum(q * q + p * (1 - self.c**2 / a2), 0))) / p

    def at(self, i):
        return Ellipse(*(getattr(self, k)[i] for k in ("a", "b", "c", "way", "fuel")))


def ellipses(mix, slope, up, w: Weather, leafy=LEAFY) -> Ellipse:
    """mix: share of each fuel in what can burn, (..., 3). slope as rise over run, up the bearing of uphill in the grid's radians."""
    dry, kmh = _dry(w.moisture), 3.6 * w.wind
    sf = np.where(slope >= 0.7, 10.0, np.exp(3.533 * np.minimum(slope, 0.7) ** 1.2))
    # the wind that would drive a fire on the flat as fast as this slope does in still air. The reports keep one for each fuel; a cell here has one, by share
    same = np.zeros(mix.shape)
    for k, f in ((NEEDLE, C3), (BROAD, D1)):
        isi = np.log(np.maximum(0.01, 1 - (_canadian(dry, f) * sf / f[0]) ** (1 / f[2]))) / -f[1]
        same[..., k] = np.log(np.maximum(isi / dry, 1)) / 0.05039
    same[..., OPEN] = 3.6 * CREEP * (sf - 1) / (0.0011 * HEATHER_CM**2)
    pull = (same * mix).sum(-1)
    to = math.radians(w.source + 180 - 90)  # compass, clockwise from north, to clockwise from east
    x, y = kmh * math.cos(to) + pull * np.cos(up), kmh * math.sin(to) + pull * np.sin(up)
    v = np.hypot(x, y)
    cut = np.array([DEEP[NEEDLE], DEEP[BROAD] * (leafy if w.month in IN_LEAF else 1.0), 1.0])

    def speed(wind_factor, heath):
        isi = dry * wind_factor
        return (np.stack([_canadian(isi, C3), _canadian(isi, D1), heath], -1) * cut * mix).sum(-1)

    head, back = speed(_wind(v), _heather(v)), speed(np.exp(-0.05039 * v), np.full(v.shape, CREEP))
    # by share too. In the open 1.1 times, as the errata have it, where the 1992 report prints 1.1 plus
    lb = (1 - mix[..., OPEN]) * (1 + 8.729 * (1 - np.exp(-0.03 * v)) ** 2.155) + mix[..., OPEN] * np.where(v >= 1, 1.1 * np.maximum(v, 1) ** 0.464, 1.0)
    back = np.minimum(back, head)
    a = (head + back) / 2
    return Ellipse(a, a / np.maximum(lb, 1), (head - back) / 2, np.arctan2(y, x), (FUEL_KG * mix).sum(-1))


SUB = 8
RING = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]  # the eight cells around one, in order
BETWEEN = np.linspace(0, 1, 9)  # places tried on the line between two of them


def _from(a, dx, dy, fill):
    """What `a` holds in the cell (dx, dy) away from each cell."""
    ny, nx = a.shape
    out = np.full_like(a, fill)
    out[max(-dy, 0) : ny - max(dy, 0), max(-dx, 0) : nx - max(dx, 0)] = a[max(dy, 0) : ny - max(-dy, 0), max(dx, 0) : nx - max(-dx, 0)]
    return out


def through(burnable, reach):
    """Pace of a fire through ground of which this share can burn; `reach` in patches."""
    last = THROUGH.shape[1] - 1
    p = np.clip(np.asarray(burnable) * (last + 1) - 1, 0, last)
    r = np.interp(np.log(np.maximum(reach, REACH[0])), np.log(REACH), np.arange(len(REACH)))
    i, k = np.minimum(p.astype(int), last - 1), np.minimum(r.astype(int), len(REACH) - 2)
    p, r = p - i, r - k
    return (1 - r) * ((1 - p) * THROUGH[k, i] + p * THROUGH[k, i + 1]) + r * ((1 - p) * THROUGH[k + 1, i] + p * THROUGH[k + 1, i + 1])


def spread(shape: Ellipse, burnable, cell: float, start, length: float):
    """(share of each cell's burnable ground reached, intensity in kW/m) of a fire from `start` (x, y in metres) that burns for
    `length` minutes. A cell passes fire on as patchy ground would, and not at all below LEAST_KW."""
    share, power = np.zeros(burnable.shape), np.zeros(burnable.shape)
    head = 300 * shape.fuel * (shape.a + shape.c)
    live = (burnable > 0) & (head >= LEAST_KW)
    paces = np.where(live, through(burnable, np.sqrt(shape.a * shape.b) * length / PATCH_M), 0.0)
    j0, i0 = int(start[1] // cell), int(start[0] // cell)
    if not live[j0, i0]:
        return share, power
    own, pace = shape.at((j0, i0)), paces[j0, i0]
    if 2 * own.a * pace * length < cell:  # it stays about where it started
        share[j0, i0] = min(1.0, math.pi * own.a * own.b * (pace * length) ** 2 / cell**2)
        power[j0, i0] = 300 * own.fuel * own.a  # between the front's mean and its head, since one strength stands for all it burned
        return share, power
    far = int(np.ceil((shape.a + shape.c)[live].max() * length / cell)) + 2
    box = slice(max(0, j0 - far), j0 + far + 1), slice(max(0, i0 - far), i0 + far + 1)
    got, came = _front(shape.at(box), np.minimum(paces, 1)[box], cell, (start[0] - box[1].start * cell, start[1] - box[0].start * cell), length)
    share[box] = got
    power[box] = np.where(got > 0, 300 * shape.fuel[box] * shape.at(box).rate(came), 0.0)
    return share, power


def _front(shape, pace, cell, start, length):
    """Arrival time from the least of: a straight run from the start, and a run from any point on the ring of cells around, whose
    times lie between those of its corners. Both are taken over all cells at once and repeated until nothing changes."""
    ny, nx = pace.shape
    y, x = (np.mgrid[0:ny, 0:nx] + 0.5) * cell
    gap, came = np.hypot(x - start[0], y - start[1]), np.arctan2(y - start[1], x - start[0])
    time = np.zeros((ny, nx))
    n, was = 2 * max(ny, nx), None
    for k in range(n):
        f = (k + 0.5) / n
        at = ((start[1] + f * (y - start[1])) // cell).astype(int), ((start[0] + f * (x - start[0])) // cell).astype(int)
        time += gap / n / np.maximum(shape.at(at).rate(came) * pace[at], 1e-12)
        if was:  # nor slip through a corner
            shut = (at[0] != was[0]) & (at[1] != was[1]) & (pace[at[0], was[1]] <= 0) & (pace[was[0], at[1]] <= 0)
            time[shut] = np.inf
        was = at
    time = np.where((pace > 0) & (time < 1e6), time, np.inf)
    ways = []
    for (ax, ay), (bx, by) in zip(RING, RING[1:] + RING[:1], strict=True):
        for f in BETWEEN[:-1]:
            dx, dy = ax + f * (bx - ax), ay + f * (by - ay)
            angle = math.atan2(-dy, -dx)
            run = np.where(pace > 0, cell * math.hypot(dx, dy) / np.maximum(shape.rate(angle) * pace, 1e-12), np.inf)
            if f == 0 and ax and ay:  # a corner is no way through between two cells that both hold fire back
                run = np.where((_from(pace, ax, 0, 0.0) > 0) | (_from(pace, 0, ay, 0.0) > 0), run, np.inf)
            ways.append(((ax, ay), (bx, by), f, angle, run))
    while True:
        was = time
        ring = {d: _from(was, *d, np.inf) for d in RING}
        for a, b, f, angle, run in ways:
            t = run + (ring[a] if f == 0 else (1 - f) * ring[a] + f * ring[b])
            better = t < time - 1e-9
            time, came = np.where(better, t, time), np.where(better, angle, came)
        if time is was or np.array_equal(was, time):
            break
    # inside the cells
    o = (np.arange(SUB) + 0.5) / SUB * cell
    px, py = np.arange(nx)[:, None] * cell + o, np.arange(ny)[:, None] * cell + o
    px, py = px.ravel()[None], py.ravel()[:, None]

    def grow(a):
        return a.repeat(SUB, 0).repeat(SUB, 1)

    fine = Ellipse(*(grow(getattr(shape, k)) for k in ("a", "b", "c", "way", "fuel")))
    quick, big = grow(pace), np.full((ny * SUB, nx * SUB), np.inf)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            t = _from(time, dx, dy, np.inf)
            if dx and dy:
                t = np.where((_from(pace, dx, 0, 0.0) > 0) | (_from(pace, 0, dy, 0.0) > 0), t, np.inf)
            t = grow(t)
            ux, uy = px - (np.floor(px / cell) + 0.5 + dx) * cell, py - (np.floor(py / cell) + 0.5 + dy) * cell
            go = np.isfinite(t) & (quick > 0)
            r = np.where(go, fine.rate(np.arctan2(uy, ux)) * quick, 1.0)
            big = np.where(go, np.minimum(big, np.where(go, t, 0) + np.hypot(ux, uy) / r), big)
    u, v = px / cell - 0.5, py / cell - 0.5
    i, j = np.clip(np.floor(u).astype(int), 0, nx - 2), np.clip(np.floor(v).astype(int), 0, ny - 2)
    u, v = u - i, v - j
    ok = np.isfinite(time)
    whole = ok[j, i] & ok[j, i + 1] & ok[j + 1, i] & ok[j + 1, i + 1]
    # what is smooth between cells is not the time but its ratio to that of a fire on ground like the start's all the way
    own, first = shape.at((int(start[1] // cell), int(start[0] // cell))), pace[int(start[1] // cell), int(start[0] // cell)]

    def even(ux, uy):
        return np.maximum(np.hypot(ux, uy), 1e-6) / (own.rate(np.arctan2(uy, ux)) * first)

    z = np.where(ok, time, 0) / even(x - start[0], y - start[1])
    mid = (z[j, i] * (1 - u) + z[j, i + 1] * u) * (1 - v) + (z[j + 1, i] * (1 - u) + z[j + 1, i + 1] * u) * v
    mid = mid * even(px - start[0], py - start[1])
    big = np.where(whole & (u >= 0) & (v >= 0) & (u <= 1) & (v <= 1), np.minimum(big, mid), big)
    ux, uy = px - start[0], py - start[1]
    here = (np.floor(px / cell) == start[0] // cell) & (np.floor(py / cell) == start[1] // cell)
    d = np.hypot(ux, uy)
    big = np.where(here, d / (fine.rate(np.arctan2(uy, ux)) * np.maximum(quick, 1e-12)), big)
    return (big <= length).reshape(ny, SUB, nx, SUB).mean((1, 3)), came


class Fire(Process):
    """Publishes one event a stand a year: `burned`, the share of each habitat in each cell that burned, and
    `fire_intensity`, how hard, in kW/m."""

    name = "fire"
    step = exchange = YEAR
    reads = {k: "last" for k in ("elevation", "steep", "tas", "pr", "dtr", "site_fraction", "cover_needle", "cover_broad")}
    writes = ("burned", "fire_intensity")
    events = writes
    visible = ()
    knobs = (dict(key="starts", label="Fires started, by people or lightning", min=0, max=100, step=0.5, unit="per 100 km² a year"),)

    def __init__(self, classes, starts=1.0, yearly=False, recorded=False, leafy=LEAFY):
        """leafy: speed in broadleaves in leaf beside bare ones; 0, they carry none. yearly: some part publishes each year's own weather and water. recorded: its rain already differs between years, so none is dealt here."""
        self.classes, self.year, self.spread = classes, "year_" if yearly else "", 0.0 if recorded else YEAR_SPREAD
        if yearly:
            self.reads = self.reads | dict.fromkeys(("year_tas", "year_pr", "year_wetness"), "last")
        self.values, self.leafy = {"starts": float(starts)}, leafy
        self.treeless = np.array([c.treeless for c in classes])
        self.wet = np.array([1.0 if c.treeless else c.wetness for c in classes])  # share of each habitat too wet to burn
        self.filming, self._film = False, []

    def start(self, grid, seed):
        self.grid, self.seed = grid, seed
        # shares of each habitat that burned 0, 1 ... 9 years ago; the rest has all its fuel. Kept apart, since a second fire finds each at its own age
        self.young = np.zeros((*grid.shape, len(self.classes), REGROWTH), "f4")
        self.ever, self.years = np.zeros((2, *grid.shape, len(self.classes)))  # share burned since this world began, and its years since, summed over that share
        self.lit = 0
        self.book = np.zeros(4)  # started, took, hectares, lit by hand
        self.last = []
        self._clear()
        return self.publish()

    def _clear(self):
        self.burned, self.power, self.shown = np.zeros(self.ever.shape), np.zeros(self.grid.shape), np.zeros(self.ever.shape)

    def begin(self, fields):
        self.see(fields)

    def see(self, fields):
        self.fields = fields
        if self.year:
            self.wet = np.where(self.treeless, 1.0, np.clip(fields["year_wetness"], 0, 1))

    # ---- the ground under a fire -------------------------------------------------------------------

    def _slope(self, f):
        """How steep, and which way is up. The steepness is that of the hillsides inside a cell, so a fire does not slow as cells grow; the way
        up is that between cells. All of a cell's slopes are taken to face that way, which is the most they can do."""
        z = np.nan_to_num(np.asarray(f["elevation"], float))
        dy, dx = np.gradient(z, self.grid.cell_m)
        return np.nan_to_num(np.asarray(f["steep"], float)), np.arctan2(dy, dx)

    def _fuel(self):
        """Share of its fuel that each habitat holds."""
        return 1 - self.young @ (1 - np.arange(REGROWTH) / REGROWTH)

    def _older(self):
        """Every burned part a year older."""
        self.young[..., 1:] = self.young[..., :-1].copy()
        self.young[..., 0] = 0
        self.years = self.years + self.ever

    def _burnable(self, frac):
        """Share of each habitat that would carry a fire: dry enough, and with its fuel grown back."""
        return (1 - self.wet) * self._fuel() * (frac > 0) * self.grid.land[..., None]

    def _share(self, f, cell):
        """Chance that a start in this cell falls on ground that can burn."""
        frac = np.asarray(f["site_fraction"])
        return float((self._burnable(frac)[cell] * frac[cell]).sum())

    def _mix(self, f):
        """What burns, by kind."""
        n, b = np.clip(f["cover_needle"], 0, 1), np.clip(f["cover_broad"], 0, 1)
        n, b = n / np.maximum(n + b, 1), b / np.maximum(n + b, 1)
        return np.stack([n, b, 1 - n - b], -1)

    def burn(self, f, w: Weather, place, length):
        """One fire. Returns the hectares burned."""
        frac = np.asarray(f["site_fraction"])
        each = self._burnable(frac)
        share, power = spread(ellipses(self._mix(f), *self._ground, w, self.leafy), (each * frac).sum(-1), self.grid.cell_m, place, length)
        new = share[..., None] * each
        ha = float((new * frac).sum() * self.grid.cell_ha)
        if ha > 0:
            self.power = np.where(share > 0, np.maximum(self.power, power), self.power)
            self.burned = 1 - (1 - self.burned) * (1 - new)
            # what the fire did not reach keeps its fuel; ground too wet to burn holds none for the next one
            part = np.where(new > 0, share[..., None], 0.0)
            self.young *= (1 - part)[..., None]
            self.young[..., 0] += part
            self.ever, self.years = 1 - (1 - self.ever) * (1 - part), self.years * (1 - part)
        return ha

    # ---- a year ------------------------------------------------------------------------------------

    def run(self, t0, t1, fields):
        self.see(fields)
        self._ground = self._slope(fields)
        for y in range(t0 // YEAR, t1 // YEAR):
            self._clear()
            self._older()
            self.last = []
            rng = np.random.default_rng([self.seed, 0xF14E, y])
            wetter = np.exp(rng.normal(0, self.spread, 12) - self.spread**2 / 2)
            land = np.argwhere(self.grid.land)
            n = rng.poisson(self.values["starts"] * len(land) * self.grid.cell_ha / 1e4)
            days = np.sort(rng.random(n))
            for u in days:
                month = int(np.searchsorted(np.cumsum(MONTH_DAYS) / MONTH_DAYS.sum(), u, side="right"))
                j, i = land[rng.integers(len(land))]
                w = self.draw(rng, fields, month, wetter[month], (j, i))
                spot, a, b = (rng.random(2) + (i, j)) * self.grid.cell_m, rng.random(), rng.exponential()
                self.book[0] += 1
                chance = takes(w.moisture)
                if month in IN_LEAF:
                    chance *= 1 - self._mix(fields)[j, i, OPEN] * (1 - 1 / GREEN)
                if a >= chance * self._share(fields, (j, i)):
                    continue
                ha = self.burn(fields, w, spot, b * minutes(takes(w.moisture)))
                if ha > 0:
                    self.book[1:3] += 1, ha
                    self.last.append(dict(month=month + 1, ha=ha, place=[float(v) for v in spot]))
            if self.filming:
                self._film.append(((y + 1) * YEAR, self.pixels()))

    def draw(self, rng, f, month, wetter, cell) -> Weather:
        """The day someone drops a match."""
        t, day = float(f[self.year + "tas"][cell][month]), float(f["dtr"][cell][month])
        rain = float(f[self.year + "pr"][cell][month]) * wetter / MONTH_DAYS[month]
        dry = int(rng.geometric(rain / (rain + RAIN_HALF) if rain > 0 else 1e-3)) - 1
        return Weather(month, min(dry, 60), t + day / 2 + rng.normal(0, HOT_SPREAD), t - day / 2, WIND_MEAN * math.sqrt(-4 / math.pi * math.log(1 - rng.random())), 360 * rng.random())

    # ---- lit by hand -------------------------------------------------------------------------------

    lights = True

    def light(self, place, how) -> tuple[dict, dict]:
        """Start one here and now, in weather that is given. Returns the event and what it did, as plain numbers."""
        f, c = self.fields, self.grid.cell_m
        j, i = int(place[1] // c), int(place[0] // c)
        self._ground = self._slope(f)
        m = how["month"] - 1
        t, day = float(f["tas"][j, i][m]), float(f["dtr"][j, i][m])
        w = Weather(m, how["dry_days"], t + day / 2, t - day / 2, how["wind"], how["source"])
        if not takes(w.moisture):
            raise Refused(f"it is too wet to burn: fine fuel holds {w.moisture:.0f}% water, and nothing takes above {EXTINCTION:.0f}%")
        kept = self.burned, self.power, self.shown
        self._clear()
        ha = self.burn(f, w, place, 60 * how["hours"])
        event = {"burned": self.burned, "fire_intensity": self.power}
        # the year's own event may not have reached the trees yet, and this one does so at once: they stay apart
        self.burned, self.power, self.shown = kept[0], kept[1], np.maximum(kept[2], self.burned)
        if not ha:
            raise Refused("nothing there would carry a fire: it is water, wet ground, burned lately, or broadleaves in leaf")
        self.lit += 1
        self.book[3] += 1
        return event, {"ha": round(ha, 1), "kW/m at most": round(float(event["fire_intensity"].max())), "fuel moisture %": round(w.moisture)}

    # ---- keeping -----------------------------------------------------------------------------------

    def publish(self):
        return {"burned": self.burned, "fire_intensity": self.power}

    def turn(self, knob, value):
        self.values[knob] = value

    def state(self):
        return {"young": self.young, "ever": self.ever, "years": self.years, "burned": self.burned, "power": self.power, "shown": self.shown, "book": self.book, "lit": np.int64(self.lit), "starts": np.float64(self.values["starts"])}

    def load(self, s):
        self.burned, self.power, self.shown, self.book = (np.array(s[k]) for k in ("burned", "power", "shown", "book"))
        if "age" in s:  # saved when a habitat had one age: its fuel is what that age gave it
            age = np.array(s["age"])
            at = np.where(age < REGROWTH, age, 0)
            self.young = (np.maximum(0, 1 - np.abs(at[..., None] - np.arange(REGROWTH))) * (age < REGROWTH)[..., None]).astype("f4")
            self.ever, self.years = np.isfinite(age).astype(float), np.where(np.isfinite(age), age, 0.0)
        else:
            self.young, self.ever, self.years = (np.array(s[k]) for k in ("young", "ever", "years"))
        self.lit, self.values = int(s["lit"]), {"starts": float(s["starts"])}

    def notes(self):
        return [dict(what="Fire", status="prior", text=f"{self.values['starts']:g} fires started per 100 km² a year, which is assumed; most fail to take. Spread follows Canadian equations under trees and Cairngorm heather burns in the open. "
                     "All open ground counts as heather. " + (f"In leaf, broadleaves carry it at {self.leafy:g} of the speed of bare ones, which is assumed. " if self.leafy else "Broadleaves in leaf carry none, which is assumed. ") + ("Warmth, rain and wet ground are those of the year the trees live. " if self.year else "") + "Wind, the days between rains and fuel are stand-ins. A fire burns for hours, never days. Peat and soil do not burn. weald decides which trees die.")]

    # ---- pictures ----------------------------------------------------------------------------------

    def look(self) -> list:
        """What the page needs to draw `pixels`."""
        return [dict(key="burned", group="Fire", label="Burned this year", type="ramp", ramp="burn", status="modelled", unit="%", per=100 / 255, max=100, text="Share of the ground burned in the year shown. Most years nothing burns."),
                dict(key="since", group="Fire", label="Years since fire", type="ramp", ramp="after", status="modelled", unit="years", per=1, max=100, none=255, text="Average over the cell, with ground that never burned since this world began, or not for 100 years, counted as 100. Hatched: too wet to burn.")]

    def pixels(self) -> dict:
        frac = np.asarray(self.fields["site_fraction"])
        dry = np.maximum(frac * (1 - self.wet), 0)
        tot = np.maximum(dry.sum(-1), 1e-9)
        age = 100 * (1 - self.ever) + np.minimum(self.years, 100 * self.ever)
        return dict(burned=np.ceil(255 * np.clip((np.maximum(self.burned, self.shown) * frac).sum(-1), 0, 1)).astype("u1"),
                    since=np.where(tot > 1e-6, np.minimum(254, (age * dry).sum(-1) / tot), 255).round().astype("u1"))

    def film(self) -> dict:
        out, self._film = dict(self._film), []
        return out
