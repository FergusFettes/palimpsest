"""Red deer on the trees' ground: wights' animals, one by one and month by month. The forest shades their food and shelters them;
they do not yet eat the trees, because what wights has them browse is not good enough to drive a wood."""

from __future__ import annotations

import numpy as np

from ..parts import MONTH, YEAR, Process

SEASON = 3  # months between the places shown
LARGEST_CELL, LARGEST_KM2 = 500, 400  # wights' own limit, and what stays quick
PER_KM2 = 40  # the most that can be let go at once
ROUND_M = 3000.0  # how far round water a deer walks sooner than swim, wights' own
WADE = 0.5  # share of a cell under water from which it is water to a deer
KIND = ("hinds", "stags", "calves")


def _pasture():
    from wights.herd import Land
    from wights.reluctance import WATER
    from wights.standin import AIR_SD, GROW, SHELTER, Square, Supply

    class Pasture(Square):
        """wights' stand-in food, laid on our habitats: under crowns its woodland floor; in the open its wet ground as far as roots stand in water,
        its grassland as far as the soil is rich, and its heath for the rest. Air is the place's own, so nothing is taken off for height."""

        def __init__(self, seed, cell_m, share, wet, base, walkable, width):
            self.p, self.seed, self.weather, self.age, self.last = Supply(chill=0.0), seed, None, None, None
            w, b = np.clip(wet, 0, 1), np.clip(base, 0, 1)
            self.open = np.stack([(share * v).sum(-1) for v in ((1 - w) * b, (1 - w) * (1 - b), w)], -1)
            self.land = Land(cell_m, np.zeros(walkable.shape), walkable, wet=width, water=WATER._replace(round_m=ROUND_M))

        def lay(self, crowns, air):
            self.mean_air = air
            c = np.clip(crowns, 0, 1)[..., None]
            self.cover = np.concatenate([self.open * (1 - c), self.open.sum(-1, keepdims=True) * c], -1)
            self.land.shelter = self.cover @ SHELTER
            p, kept = self.p, (self.age, self.last)
            yearly = np.zeros((4, 4))
            yearly[0, 0], yearly[1, [0, 2]], yearly[2, [0, 2]], yearly[3, [0, 3]] = p.grassland, p.heath, p.wet, p.wood
            self.yearly = self.cover @ yearly
            self.wet = self.cover[..., 2] * yearly[2, 0] / np.maximum(self.yearly[..., 0], 1e-9) * p.mire
            self._ungrazed()
            self.age, self.last = kept

        def much(self, y):
            """As wights' under real weather, but warmth is held against this place's own mean year."""
            if self.weather is None:
                return self.year(y)
            grown = lambda air: np.maximum(np.asarray(air)[3:9] - 4, 0).sum()  # noqa: E731
            return grown(self.weather) / max(grown(self.mean_air), 1e-9) * self.year(y, max(self.p.vary_growth**2 - self.p.warmth**2, 0) ** 0.5)

        def _ungrazed(self):
            """As wights', under this place's air."""
            s, age, self.old, self.stood = np.zeros_like(self.yearly), np.zeros(self.land.shape), np.zeros((12, *self.land.shape)), {}
            for t in range(72):
                m = t % 12
                self.old[m], self.stood[m] = age, s.copy()
                g = self.yearly * GROW[m]
                age = self._older(age, s[..., 0] + g[..., 0], g[..., 0], m, self.mean_air[m])
                gone = (s + g) * self._loss(m)
                s = s + g - gone
                s[..., 1] += gone[..., 0]

        def air(self, month):
            if self.weather is not None:
                return self.weather[month % 12]
            return self.mean_air[month % 12] + AIR_SD[month % 12] * np.random.default_rng([self.seed, 3, month]).standard_normal()

    return Pasture


class Deer(Process):
    name = "deer"
    step, exchange = MONTH, YEAR
    reads = {"cover": "last", "tas": "last"}

    def __init__(self, share, wet, base, treeless, recorded=False):
        """recorded: some part publishes each year's own warmth as `year_tas`. Without it wights deals the warmth of each month."""
        if recorded:
            self.reads = self.reads | {"year_tas": "last"}
        self.share, self.wet, self.base = share[..., ~treeless], wet[~treeless], base[..., ~treeless]
        self.water = share[..., treeless].sum(-1)
        self.filming, self._film = False, []
        self.births = self.deaths = 0  # since the last film
        self.years, self._year = {}, [0, 0, None]  # by year, for the page: how many, born, died, and the mean fat of the leanest month

    @staticmethod
    def fits(cell_m: float, km2: float) -> bool:
        return cell_m <= LARGEST_CELL and km2 <= LARGEST_KM2

    def start(self, grid, seed):
        self.grid, self.seed = grid, seed
        return {}

    def begin(self, fields):
        from scipy import ndimage
        from wights import Herd

        g = self.grid
        lake = g.land & (self.water >= WADE)
        sea = ~g.land
        width = np.where(lake | sea, np.maximum(2 * ndimage.distance_transform_edt(lake | sea) - 1, 1) * g.cell_m, 0.0)
        self.most = int(min(10_000, PER_KM2 * (g.land & ~lake).sum() * g.cell_ha / 100))
        self.knobs = (dict(key="release", label="Release deer", min=0, max=self.most, step=10, unit="deer"), dict(key="take", label="Take deer away", min=0, max=1, step=0.05, unit="of them"))
        self.values = {"release": 0, "take": 0}
        self.food = _pasture()(self.seed, g.cell_m, self.share, self.wet, self.base, g.land & ~lake, width)
        self._seen(fields)
        self.herd = Herd(self.food.land, self.food.standing(0), self.seed)

    def _seen(self, fields):
        over = lambda k: np.asarray(fields[k])[self.grid.land].mean(0).astype(float)  # noqa: E731
        crowns, air = np.array(fields["cover"], float), over("tas")
        self.food.weather = over("year_tas") if "year_tas" in fields else None
        if not hasattr(self, "crowns") or not (np.array_equal(crowns, self.crowns) and np.array_equal(air, self.air)):
            self.crowns, self.air = crowns, air
            self.food.lay(crowns, air)

    def run(self, t0, t1, fields):
        self._seen(fields)
        h = self.herd
        for t in range(t0, t1):
            if not h.n:
                h.month = t + 1
                self._tell(t)
                continue
            m = h.step(self.food.food(h.month, h.standing))
            self.births += m.births
            self.deaths += len(m.deaths)
            self._year[0] += m.births
            self._year[1] += len(m.deaths)
            if h.n:
                fat = 100 * float(h.fat_share.mean())
                self._year[2] = fat if self._year[2] is None else min(fat, self._year[2])
            self._tell(t)
            if self.filming and (t + 1) % SEASON == 0:
                self._film.append((t + 1, self.places()))

    def _tell(self, t):
        """Close the books of a year with its last month."""
        if self.filming and (t + 1) % 12 == 0:
            born, died, fat = self._year
            self.years[t // 12] = {"deer": self.herd.n, "born": born, "died": died} | ({} if fat is None else {"fat": fat})
            self._year = [0, 0, None]

    def turn(self, knob, value):
        h = self.herd
        if knob == "release":
            from wights.start import founders

            if not h.n:
                h.put_stock(self.food.standing(h.month))
                self.food.age = self.food.last = None
            founders(h, min(int(value), max(self.most - h.n, 0)), seed=self.seed + h.next_id)
        elif knob == "take":
            h.reorder(np.flatnonzero(np.random.default_rng([self.seed, 7, h.month, h.n]).random(h.n) >= value))
        else:
            raise KeyError(knob)

    # ---- what the page draws

    def kinds(self):
        """0 hind, 1 stag, 2 calf of either sex."""
        return np.where(self.herd.years < 1, 2, self.herd.a["sex"])

    def places(self) -> np.ndarray:
        """(3, n) of u2: the animal's number times four and its kind, low half then high half, and its cell."""
        a = self.herd.a
        who = a["ident"] * 4 + self.kinds()
        return np.stack([who & 0xFFFF, who >> 16 & 0xFFFF, a["cell"]]).astype("<u2")

    def film(self) -> list:
        out, self._film = self._film, []
        return out

    def counts(self) -> dict:
        k = np.bincount(self.kinds().astype(int), minlength=3)
        out = {"all": self.herd.n, "most": self.most, "births": self.births, "deaths": self.deaths} | {n: int(v) for n, v in zip(KIND, k, strict=True)}
        self.births = self.deaths = 0
        return out

    # ---- keeping

    def state(self):
        f = self.food
        grew, month, air = f.last or (np.zeros(self.grid.shape), -1, 0.0)
        herd = self.herd.state()
        if not herd["owed"].any():  # as wights loads a herd saved without it, so older saves still match
            del herd["owed"]
        return ({f"herd/{k}": np.array(v) for k, v in herd.items()} | {"crowns": self.crowns, "air": self.air}
                | ({} if f.age is None else {"age": f.age, "grew": grew, "last": np.array([month, air])}))

    def load(self, state):
        f = self.food
        self.crowns, self.air = np.array(state["crowns"]), np.array(state["air"])
        f.lay(self.crowns, self.air)
        self.herd.load({k[5:]: v for k, v in state.items() if k.startswith("herd/")})
        f.age, f.last = None, None
        if "age" in state:
            f.age = np.array(state["age"])
            if state["last"][0] >= 0:
                f.last = (np.array(state["grew"]), int(state["last"][0]), float(state["last"][1]))

    def notes(self):
        return [dict(what="Red deer", status="prior", text="wights' deer: each with its own sex, age, weight, fat and calf. Their food is a stand-in, not measured here: grass, heath and wet ground by our soils, less under crowns. "
                     "They do not eat the trees, are not hunted and cannot leave. How many the land carries is not pinned down: the same rules end between 1 and over 100 a km², and herds swing about twice as far as Rum's did. They can lose nine in ten in one year with nothing unusual in the weather, which no real herd is known to do: do not trust the number in any one year. "
                     f"Lakes and sea put them off as fjords did collared Norwegian deer; a river narrower than about half a cell ({self.grid.cell_m / 2:g} m) does not.")]
