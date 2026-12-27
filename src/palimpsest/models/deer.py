"""Red deer on the trees' ground: wights' animals, one by one and month by month. The forest shades their food and shelters them;
asked to browse, they eat the young trees too, by wights' docs/loop.md."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from ..parts import MONTH, YEAR, Process

SEASON = 3  # months between the places shown
LARGEST_CELL, LARGEST_KM2 = 500, 400  # wights' own limit, and what stays quick
PER_KM2 = 40  # the most that can be let go at once
ROUND_M = 3000.0  # how far round water a deer walks sooner than swim, wights' own
WADE = 0.5  # share of a cell under water from which it is water to a deer
KIND = ("hinds", "stags", "calves")
CHOICES = ("scottish", "hainich")  # what deer pick among trees: two studies that disagree
BODIES = {"default": dict(newborn=0.004, frail=0.0015), "working": dict(breed=1.0, build=0.08, womb_size=0.75)}  # wights' own as it stood when runs were first saved, and the one it asks to be counted by: at their limit one crashes in 7 years of 100, the other in 4
MEMORY = 200e6  # bytes of past months kept for telling why a deer went where it did
OCTOBER = 9  # after it a held herd is brought down to its number
BROWSE = 3  # the food that is young trees
WOLVES = ("few", "middle", "many", "hunger")  # wights' ends: the ways of wolves that take fewest deer, those between, and those that take most
ISLAND = 0.1  # least share of the map's edge that is land before the land is taken to go on beyond it; ours
HUNGER = {"half": 1e-6, "ground": 120.0, "eats": 4.5}  # wolves that kill till they are fed however few deer there are: 3.3 kg a day, and a quarter of each deer lost to ravens and foxes (wights 161: 0.17 to 0.37)
MOST_WOLVES = 100  # let go at a time
BY_WOLVES = -1  # a cause of death beside wights' own


def _pasture():
    from wights.herd import Land
    from wights.reluctance import WATER
    from wights.standin import AIR_SD, GROW, SHELTER, Square, Supply

    class Pasture(Square):
        """wights' stand-in food, laid on our habitats: under crowns its woodland floor; in the open its wet ground as far as roots stand in water,
        its grassland as far as the soil is rich, and its heath for the rest. Air is the place's own, so nothing is taken off for height."""

        def __init__(self, seed, cell_m, share, wet, base, walkable, width):
            self.p, self.seed, self.weather, self.age, self.last = Supply(chill=0.0), seed, None, None, None
            if on := [k for k in ("bare", "berry", "stand", "patch", "thick") if getattr(self.p, k)]:
                raise NotImplementedError(f"wights' {', '.join(on)}: `lay` and `_ungrazed` here are our own and do not follow it")
            self.share, self.base = share, np.clip(base, 0, 1)
            self.soak(wet)
            self.land = Land(cell_m, np.zeros(walkable.shape), walkable, wet=width, water=WATER._replace(round_m=ROUND_M))

        def soak(self, wet):
            """How much of the open ground is grassland, heath and wet ground, by the share of each habitat's growing season with roots in water."""
            w, b = np.clip(wet, 0, 1), self.base
            self.open = np.stack([(self.share * v).sum(-1) for v in ((1 - w) * b, (1 - w) * (1 - b), w)], -1)

        def food(self, month, stock):
            f = super().food(month, stock)
            if self.floor:
                grown = self.floor.live(month, self.much(month // 12))
                f = replace(f, **{k: np.concatenate([v, getattr(f, k)[..., BROWSE:]], -1) for k, v in zip(("growth", "loss", "digest"), grown, strict=True)})
            return f if self.browse is None else replace(f, twig=BROWSE)

        def standing(self, month=0):
            s = super().standing(month)
            if self.floor:
                s[..., :BROWSE] = self.floor.held()
            return s

        floor = None  # weald's ground plants in place of the grass and heather below
        browse = None  # kg dry/ha of cell a year of young trees within reach; without it wights' own under crowns, which is nobody's tree

        def lay(self, crowns, air):
            self.mean_air = air
            c = np.clip(crowns, 0, 1)[..., None]
            self.cover = np.concatenate([self.open * (1 - c), self.open.sum(-1, keepdims=True) * c], -1)
            self.land.shelter = self.cover @ SHELTER
            p, kept = self.p, (self.age, self.last)
            yearly = np.zeros((4, 4))
            yearly[0, 0], yearly[1, [0, 2]], yearly[2, [0, 2]], yearly[3, [0, 3]] = p.grassland, p.heath, p.wet, p.wood
            self.yearly, self.over = self.cover @ yearly, self._over(yearly)
            if self.browse is not None:
                self.yearly[..., BROWSE] = self.browse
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


LOOP = ("under", "came", "let", "offer", "eaten", "bitten", "lived")  # what deer that browse remember from month to month


class Deer(Process):
    name = "deer"
    step, exchange = MONTH, YEAR
    reads = {"cover": "last", "tas": "last"}

    def __init__(self, share, wet, base, treeless, recorded=False, browsing="", held=None, twig_mix=0.6, meets=1, body="working", floor="", classes=(), yearly=(), wet_rule=False, stands=1, wolves="middle", burns=False):
        """browsing: which of wights' tables says what they pick among trees, or nothing for deer that leave trees alone. held: the most deer a km2 left each autumn.
        twig_mix: how much better they fare on twigs with grass. meets: years between tellings of what they took, the mean of those years.
        wolves: which of wights' ways the wolves have, if any are let loose.
        burns: some part publishes the year's fires as `burned`, and what they take is gone from the deer's food.
        recorded: some part publishes each year's own warmth as `year_tas`. Without it wights deals the warmth of each month."""
        if recorded:
            self.reads = self.reads | {"year_tas": "last"}
        self.dry = ~treeless
        if burns:
            self.burns, self.suffers = True, ("burned",)
        if "usual_wetness" in yearly:
            self.reads = self.reads | {"usual_wetness": "last"}
        self.floor = None  # weald's ground plants, if they are the grass and heather; else wights' stand-in grows them by crown cover alone
        self.grows = (classes, wet_rule, floor == "bramble", stands) if floor else None
        if floor:
            from .ground import TREE_FIELDS

            self.reads = self.reads | dict.fromkeys((*TREE_FIELDS, *yearly, "floor_light"), "last")
        self.share, self.wet, self.base = share[..., ~treeless], wet[~treeless], base[..., ~treeless]
        self.water = share[..., treeless].sum(-1)
        self.held_first = held
        self.browsing, self.held, self.body = browsing, held, BODIES[body] | {"twig_mix": twig_mix}
        if browsing:
            from .trees import BITES, SHELTER, YOUNG

            self.exchange, self.writes = meets * YEAR, (*BITES, *([SHELTER] if floor == "bramble" else []))
            self.reads = self.reads | dict.fromkeys(YOUNG, "last")
        self.wolves, self.ways = None, wolves
        self.fenced = None  # cells inside a deer fence
        self.killed = 0  # by wolves, since the last film
        self.filming, self._film = False, []
        self._fell = []  # month and cell of each deer wolves killed
        self.kept, self.ended = {}, {}  # while filmed: by month, what it takes to live it over; by animal, its last day and what it died of
        self.births = self.deaths = 0  # since the last film
        self.culled = 0  # taken in autumn from a held herd since this world was opened
        self.years, self._year = {}, [0, 0, None]  # by year, for the page: how many, born, died, and the mean fat of the leanest month

    fences = True
    MOST_HELD = 40  # deer a km2

    def fence(self, cells, up: bool) -> dict:
        """Deer cannot set foot in a fenced cell; those inside when it goes up are out within the month. No fence here leaks, breaks or is jumped."""
        was = np.zeros(self.grid.shape, bool) if self.fenced is None else self.fenced
        self._enclose(was | cells if up else was & ~cells)
        return {"ha": float(cells.sum() * self.grid.cell_ha), "fenced ha": float(0 if self.fenced is None else self.fenced.sum() * self.grid.cell_ha)}

    def _enclose(self, fenced):
        self.fenced = fenced if fenced.any() else None
        self.herd.land.walkable = self.open_land & ~fenced

    @staticmethod
    def fits(cell_m: float, km2: float) -> bool:
        return cell_m <= LARGEST_CELL and km2 <= LARGEST_KM2

    def start(self, grid, seed):
        self.grid, self.seed = grid, seed
        if not self.browsing:
            return {}
        from wights import browse

        table = getattr(browse, self.browsing.upper())
        self.choice = np.array([table[t] for t in self.eats])
        n = (*grid.shape, len(self.eats))
        self.took = {"browse_lost": np.zeros(n), "browsed": np.zeros(n), "est_scale": np.ones(n)}  # what the trees are told now
        if self.grows and self.grows[2]:
            self.thorns = np.zeros((*grid.shape, len(self.grows[0]) * self.grows[3]))  # each stand's bramble cover, the mean of the year's months
        self.under = self.took["est_scale"]  # est_scale over the year before
        self.came, self.let = np.zeros(n), np.zeros(n)  # recruits, and the shares let through, over the years a seedling takes
        self.offer, self.eaten = np.zeros(n), np.zeros(grid.shape)
        self.bitten, self.lived = np.zeros(n), 0  # added up since the trees were last told
        return self.publish()

    thorns = None
    eats = ()  # the trees' species, in their order

    def publish(self):
        return (dict(self.took) | ({} if self.thorns is None else {"bramble_cover": self.thorns})) if self.browsing else {}

    def _greet(self, fields):
        """The first of January: what young trees there are to eat. Seedlings are not counted by the grower, only those that come through, so their
        number is recruits over the share let through, both summed over the years a seedling takes: one bare year must not empty a browsed wood."""
        from wights import browse

        keep = 1 - 1 / browse.SEEDLING_YEARS
        self.came, self.let = keep * self.came + fields["recruits"], keep * self.let + self.under
        self.under = self.took["est_scale"]
        seedlings = browse.SEEDLING_YEARS * self.came / np.maximum(self.let, 1e-12)
        self.offer = browse.offer(fields["young_stems"], fields["young_dbh"], fields["young_height"], seedlings)
        self.eaten = np.zeros(self.grid.shape)
        self.food.browse = self.offer.sum(-1)
        self.food.lay(self.crowns, self.air)

    def suffer(self, fields, t):
        """The year's fires, as it ends."""
        self.burn(fields)

    def burn(self, event):
        """wights' stand-in has no fire of its own: there grass and heather are gone from what burned, and grow back as after eating."""
        if self.floor:
            self.floor.burn(event["burned"])
            self.herd.put_stock(self.food.standing(self.herd.month))
            return {}
        open_ = self.share.sum(-1)
        gone = (self.share * event["burned"][..., self.dry]).sum(-1) / np.maximum(open_, 1e-9)
        stock = self.herd.standing
        stock[..., :BROWSE] *= (1 - np.clip(gone, 0, 1))[..., None]
        self.herd.put_stock(stock)
        return {}

    def _part(self, t):
        """The last of December: share the year's browsing out among the trees."""
        from wights import browse

        self.bitten = self.bitten + browse.split(self.eaten, self.offer, self.choice)
        self.lived += 1
        if (t + 1) % self.exchange == 0:
            self.took = browse.effect(self.bitten / self.lived)
            self.bitten, self.lived = np.zeros_like(self.bitten), 0
            if self.thorns is not None:
                self.thorns = self.floor.thorns.mean(0)

    def begin(self, fields):
        from scipy import ndimage
        from wights import RED_DEER, Herd

        g = self.grid
        lake = g.land & (self.water >= WADE)
        sea = ~g.land
        width = np.where(lake | sea, np.maximum(2 * ndimage.distance_transform_edt(lake | sea) - 1, 1) * g.cell_m, 0.0)
        self.most = int(min(10_000, PER_KM2 * (g.land & ~lake).sum() * g.cell_ha / 100))
        self.knobs = (dict(key="release", label="Release deer", min=0, max=self.most, step=10, unit="deer"), dict(key="take", label="Take deer away", min=0, max=1, step=0.05, unit="of them"), dict(key="hold", label="Keep deer down to", min=0, max=self.MOST_HELD, step=0.5, unit="a km²"))
        self.values = {"release": 0, "take": 0, "wolves": 0, "wolf": 0, "hold": self.held or 0}
        self.open_land = g.land & ~lake
        self.food = _pasture()(self.seed, g.cell_m, self.share, self.wet, self.base, g.land & ~lake, width)
        if self.grows:
            from .floor import Floor

            self.floor = self.food.floor = Floor(g, self.grows[0], fields, self.seed, *self.grows[1:])
            self.floor.settle()
        self._seen(fields)
        self.herd = Herd(self.food.land, self.food.standing(0), self.seed, species=RED_DEER._replace(**self.body))
        self.packs = len(self._pack().mid)
        self.knobs = (*self.knobs, dict(key="wolves", label="Let wolves loose", min=0, max=self.packs, step=1, unit="packs"), dict(key="wolf", label="Let wolves go", min=0, max=MOST_WOLVES, step=1, unit="wolves"))

    def _pack(self):
        """wights' wolves for this land, with no pack yet. None come from outside. An island's packs share out all of it, however little,
        and must live on what is there; on a square of a larger land a pack finds the rest of its food beyond the edge."""
        from wights.wolves import FEW, MANY, Pack, Ways, Wolves

        g, ways = self.grid, Ways(**{"few": FEW, "middle": {}, "many": MANY, "hunger": HUNGER}[self.ways])
        if self.ways == "hunger" or np.concatenate([g.land[0], g.land[-1], g.land[:, 0], g.land[:, -1]]).mean() < ISLAND:
            km2 = self.herd.land.walkable.sum() * g.cell_ha / 100
            ways = replace(ways, ground=min(ways.ground, km2 / max(1, round(km2 / ways.ground))))
        w = Wolves(self.herd, self.seed, ways, closed=True, packs=[Pack(0.0, 0.0)])
        w.packs = []
        return w

    def _hunt(self, t):
        """The wolves' month, before the deer feed."""
        h = self.herd
        h.month = t
        if not self.wolves.packs:
            return
        was, stood = h.a["ident"].copy(), h.a["cell"].copy()
        n = self.wolves.month()
        self.killed += n
        self.deaths += n
        self._year[1] += n
        if n and self.filming:
            from wights.herd import day_of

            gone = ~np.isin(was, h.a["ident"])
            self.ended |= {int(who): (int(day_of(t)), BY_WOLVES) for who in was[gone]}
            self._fell += [(t, int(c)) for c in stood[gone]]

    def resettle(self, fields):
        """The floor under a wood set down since `begin`: its plants have their years again in that wood's light, before any deer."""
        if self.floor:
            self._seen(fields)
            self.floor.settle()
            self.herd.put_stock(self.food.standing(0))

    def _seen(self, fields):
        over = lambda k: np.asarray(fields[k])[self.grid.land].mean(0).astype(float)  # noqa: E731
        crowns, air = np.array(fields["cover"], float), over("tas")
        if self.floor:
            self.floor.lay(fields)
        self.food.weather = over("year_tas") if "year_tas" in fields else None
        wet = np.asarray(fields.get("usual_wetness", 0.0), float)  # nothing but zeros before the water's first year
        wet = wet[..., self.dry] if wet.any() else self.wet
        if not hasattr(self, "crowns") or not (np.array_equal(crowns, self.crowns) and np.array_equal(air, self.air) and np.array_equal(wet, self.wet)):
            self.crowns, self.air, self.wet = crowns, air, wet
            self.food.soak(wet)
            self.food.lay(crowns, air)

    def run(self, t0, t1, fields):
        self._seen(fields)
        h = self.herd
        for t in range(t0, t1):
            if self.browsing and t % YEAR == 0:
                self._greet(fields)
            if self.wolves:
                self._hunt(t)
            if not h.n:
                h.month = t + 1
                if self.floor:
                    self.floor.live(t, self.food.much(t // YEAR))
                self._tell(t)
                if self.browsing and (t + 1) % YEAR == 0:
                    self._part(t)
                continue
            if self.held is not None and t % YEAR == OCTOBER + 1:
                from wights import hold

                self.culled += len(hold(h, self.held))
            food = self.food.food(h.month, h.standing)
            before = self._before(food) if self.filming and (t + 1) % SEASON == 0 else None
            m = h.step(food)
            if before:
                self._keep(t, (*before, h.digest()))
            if self.filming:
                self.ended |= {int(who): (int(day), int(cause)) for day, who, cause in m.deaths[:, :3]}
            if self.floor:
                self.floor.put(h.standing)
            if self.browsing:
                self.eaten += m.eaten[..., BROWSE] / h.ha
                if (t + 1) % YEAR == 0:
                    self._part(t)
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

    def _before(self, food):
        """Copies of the herd, its food and its land as a month begins. `lay` gives the land a new shelter and never changes the old one."""
        copies = {k: v.copy() for k, v in vars(food).items() if isinstance(v, np.ndarray)}
        return {k: np.array(v) for k, v in self.herd.state().items()}, replace(food, **copies), replace(self.herd.land)

    def _keep(self, t, month):
        self.kept[t] = month
        size = sum(v.nbytes for part in (month[0], vars(month[1])) for v in part.values() if isinstance(v, np.ndarray))
        while len(self.kept) > max(4, MEMORY // size):
            del self.kept[next(iter(self.kept))]

    def why(self, who: int, t: int) -> dict:
        """What one animal weighed each day of month t, by living that month over; changes nothing."""
        from wights.engine import CAUSES

        out = {}
        if who in self.ended:
            day, cause = self.ended[who]
            out["ended"] = {"day": day, "cause": "wolves" if cause == BY_WOLVES else CAUSES[cause]}
        month = self.kept.get(t)
        if month is None:
            return out | {"none": "too long ago" if self.kept and t < next(iter(self.kept)) else "not kept"}
        state, food, land, after = month
        try:
            diary = self.herd.retell(state, food, who, land, after).diary
        except ValueError:
            return out | {"none": "not known"}
        at = np.flatnonzero(state["ident"] == who)
        if at.size:
            i = at[0]
            out |= {"home": [float(state["hx"][i]), float(state["hy"][i])], "born": int(state["born"][i])}
        return out | {"day": diary.day, "days": [diary.on(d) for d in range(len(diary.days))]}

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
        elif knob == "hold":
            self.held = value or None
        elif knob == "take":
            h.reorder(np.flatnonzero(np.random.default_rng([self.seed, 7, h.month, h.n]).random(h.n) >= value))
        elif knob == "wolves":
            from wights.wolves import FOUND, Pack

            if self.wolves is None:
                self.wolves = self._pack()
            held = {(p.x, p.y) for p in self.wolves.packs}
            empty = [m for m in self.wolves.mid if tuple(m) not in held]
            self.wolves.packs += [Pack(*m, young=FOUND) for m in empty[: int(value)]]
        elif knob == "wolf":
            from wights.wolves import Pack

            if self.wolves is None:
                self.wolves = self._pack()
            w, n = self.wolves, int(value)
            held = {(p.x, p.y) for p in w.packs}
            w.packs += [Pack(*m, old=0) for m in w.mid if tuple(m) not in held][: max(1, n // 2)]
            for _ in range(n):  # each joins the smallest pack, as one that stays
                min(w.packs, key=lambda p: p.n).old += 1
            w.packs = [p for p in w.packs if p.n]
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

    def felled(self) -> list:
        """Month and cell of each deer killed by wolves since last asked."""
        out, self._fell = self._fell, []
        return out

    def counts(self) -> dict:
        k = np.bincount(self.kinds().astype(int), minlength=3)
        out = {"all": self.herd.n, "most": self.most, "births": self.births, "deaths": self.deaths} | {n: int(v) for n, v in zip(KIND, k, strict=True)}
        out["held"] = self.held or 0
        if self.fenced is not None:
            out["fenced"] = np.flatnonzero(self.fenced).tolist()
        if self.wolves:
            out |= {"wolves": self.wolves.n, "packs": len(self.wolves.packs), "killed": self.killed}
        self.births = self.deaths = self.killed = 0
        return out

    # ---- keeping

    def state(self):
        f = self.food
        grew, month, air = f.last or (np.zeros(self.grid.shape), -1, 0.0)
        herd = self.herd.state()
        if not herd["owed"].any():  # as wights loads a herd saved without it, so older saves still match
            del herd["owed"]
        return ({f"herd/{k}": np.array(v) for k, v in herd.items()} | {"crowns": self.crowns, "air": self.air, "wet": self.wet}
                | ({} if f.age is None else {"age": f.age, "grew": grew, "last": np.array([month, air])})
                | ({f"floor/{k}": v for k, v in self.floor.keep().items()} if self.floor else {})
                | ({f"took/{k}": v for k, v in self.took.items()} | {f"loop/{k}": np.array(getattr(self, k)) for k in LOOP} if self.browsing else {})
                | ({} if self.thorns is None else {"thorns": self.thorns})
                | ({} if self.fenced is None else {"fenced": self.fenced}) | ({} if self.held == self.held_first else {"held": np.array(self.held or 0.0)})
                | ({"wolves/packs": np.array([[p.x, p.y, p.old, p.young, p.pups, p.owed] for p in self.wolves.packs], float).reshape(-1, 6)} if self.wolves else {}))

    def load(self, state):
        f = self.food
        self.crowns, self.air = np.array(state["crowns"]), np.array(state["air"])
        if self.browsing:
            self.took = {k: np.array(state[f"took/{k}"]) for k in self.took}
            for k in LOOP:
                setattr(self, k, np.array(state[f"loop/{k}"]))
            self.lived = int(self.lived)
            self.thorns = None if self.thorns is None else np.array(state["thorns"])
            f.browse = self.offer.sum(-1)
        self.wet = np.array(state.get("wet", self.wet))
        f.soak(self.wet)
        f.lay(self.crowns, self.air)
        self.herd.load({k[5:]: v for k, v in state.items() if k.startswith("herd/")})
        if self.floor:
            self.floor.load({k[6:]: np.array(v) for k, v in state.items() if k.startswith("floor/")})
        self._enclose(np.array(state["fenced"]) if "fenced" in state else np.zeros(self.grid.shape, bool))
        self.held = float(state["held"]) or None if "held" in state else self.held_first
        self.wolves = None
        if "wolves/packs" in state:
            from wights.wolves import Pack

            self.wolves = self._pack()
            self.wolves.packs = [Pack(x, y, int(old), int(young), int(pups), owed) for x, y, old, young, pups, owed in np.array(state["wolves/packs"]).tolist()]
        f.age, f.last = None, None
        if "age" in state:
            f.age = np.array(state["age"])
            if state["last"][0] >= 0:
                f.last = (np.array(state["grew"]), int(state["last"][0]), float(state["last"][1]))

    def notes(self):
        eat = "They eat young trees" if self.browsing else "They do not eat the trees"
        food = ("weald's grass, heather and wet ground, grown month by month by light, water and soil, and gone once eaten. Shrubs and herbs of the wood floor are not told apart." if self.grows else
                "a stand-in, not measured here: grass, heath and wet ground by our soils, less under crowns")
        bramble = " The rule for young trees counts bramble as twigs, so where bramble is thick even low browsing may be too much." if self.browsing else ""
        kept = "are not hunted" if self.held is None else f"are brought down to {self.held:g} a km² each autumn"
        older = "" if self.body.get("breed") else ". This run's deer are of an older kind, which does so more often and was not measured for these numbers"
        return [dict(what="Red deer", status="prior", text="wights' deer: each with its own sex, age, weight, fat and calf. Their food is " + food + ". "
                     f"{eat}, {kept} and cannot leave.{bramble} Left alone, a herd on wights' own test ground settles at some 16 to 31 deer a km², other places will differ, and its numbers change from year to year about three times as much as Rum's did. After a poor summer for grass it can lose most of its deer in one year, at worst nine in ten, which no real herd we know of does{older}. They can also bite off two days' worth of grass in a day, a fault still open. Do not trust the number in any one year. "
                     f"Lakes and sea put them off as fjords did collared Norwegian deer; a river narrower than about half a cell ({self.grid.cell_m / 2:g} m) does not.")] + ([] if self.wolves is None else [dict(what="Wolves", status="prior", text="wights' wolves, by the pack: each has its ground, its pair, their young and what they need to eat, and once a month takes deer "
                     "that live on its ground, calves, the old and the thin first. wights has not taken them up: on its own tests they died out or left no deer, so read this as a trial. "
                     f"These are its {self.ways} ways: {self.wolves.ways.ground:.0f} km² to a pack{'. They kill until they are fed, however few deer are left, so they can take the last one and then starve' if self.ways == 'hunger' else ''}. No wolves come from outside, and deer do not learn to fear them.")])
