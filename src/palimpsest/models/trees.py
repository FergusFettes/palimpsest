"""weald as a Process. The only module that knows trees."""

from __future__ import annotations

import jax
import jax.numpy as jnp
import numpy as np
from weald.core.model import RAW
from weald.ground.contract import Grid as WealdGrid
from weald.processes import rates
from weald.processes.registry import get
from weald.run import recipe
from weald.run.runner import make
from weald.taxa.library import load as load_taxa

from ..commands import EDGES, Refused
from ..parts import YEAR, Process
from . import drift
from .ground import SUN, TREE_FIELDS

COLOURS = {"birch": "#b9c56a", "pine": "#1f5a4c", "hazel": "#b08a45", "oak": "#6d7d2a", "elm": "#5c9a4a", "alder": "#3f6f8f",
           "lime": "#97c955", "ash": "#b3c29a", "beech": "#b85f3a", "yew": "#17392f", "willow": "#7db3a6", "holly": "#1c7d4a",
           "juniper": "#5f6aa0", "aspen": "#d9bb4e", "rowan": "#c9654f"}
SPARE = ["#b48ead", "#a3be8c", "#d08770", "#88c0d0", "#ebcb8b"]
# what weald's sources say each of its species stands for, then other names people search by
NAMES = {"birch": ("Betula pendula and pubescens", "silver downy"), "pine": ("Pinus sylvestris", "scots"), "hazel": ("Corylus avellana", "cob"),
         "oak": ("Quercus robur and petraea", "pedunculate sessile english"), "elm": ("Ulmus glabra", "wych"), "alder": ("Alnus glutinosa", "black common"),
         "lime": ("Tilia cordata", "small-leaved linden"), "ash": ("Fraxinus excelsior", "european"), "beech": ("Fagus sylvatica", "european"),
         "willow": ("Salix, from caprea and alba", "goat white sallow"), "juniper": ("Juniperus communis", "common"), "aspen": ("Populus tremula", "poplar"),
         "yew": ("Taxus baccata", "english"), "holly": ("Ilex aquifolium", "european"), "rowan": ("Sorbus aucuparia", "mountain ash")}
HEIGHT = dict(establishment="weald", gdd_scale="forclim", growth_state="height", canopy="weald", light_curve="weald", bin_axis="height", bin_flux="centre")  # weald's rules before 22 December 2026
MODELS = {"light": dict(n_bins=10, bin_move="mean"), "shared": dict(n_bins=20), "full": dict(n_bins=40), "height": dict(n_bins=20) | HEIGHT}
CROWNS = {k: dict(crowns=k, leaf_crown=(("hazel", 16.6),)) for k in ("counted", "crowded")}  # weald's counted crowns, hazel's leaf spread over its counted stool crown as weald's hazel bench has it
RULES = ("today", "before")  # which of weald's rules grow the trees: those Arran is grown by at 100 m, or those every world had before 26 December 2026
TODAY = CROWNS["crowded"] | dict(crown_elm="own", crown_hazel_cm2=19.0,
    young_light="counted", young_p0=0.05, young_m=10.0, young_k="today", young_hazel_l0=0.026, young_hazel_seed=0.05,
    mortality=("background_max_age", "slow_growth_forclim", "cold_dieback", "flood_stress", "shade_young"),
    drought_form="line", drought_end="hard", drought_keep=("alder",), growth_budget="light")
PLANTED_PER_HA = 2500.0
REACH = 1500.0  # m seed falls within, whatever the size of the cells: a wood must not spread by its squares
MOST_STEMS_HA = 10_000.0  # young trees have small crowns: without a limit, 80% cover of seedlings is a million stems
NEEDLES = ("pine", "juniper", "yew")
FALLEN_PER = 2.0  # stems per ha a century to one step of the map of storm-felled trees
AGES = 8  # ages drawn from a range
LONGEST = 800  # years a growth curve runs
OPENED = 24  # ages a box opened from a history starts with
I = {k: i for i, k in enumerate(RAW)}  # noqa: E741
SIZES = (0, 6, 17, 27, 37, 47, 57, 67, 77, 88)  # cm; the lower ends of ten groups of trunks, between the size classes of the 20-class trees
OF_ITSELF = {"fire": "none", "storm+fire": "storm"}  # what weald clears within its own year: our fires burn between years, by `burn`, and weald refuses a fire it is told of but given no field for
STOPS = {"grows": ("Grows here", "#2f7d4f"), "cold": ("Too cold", "#4a7fb5"), "dry": ("Too dry", "#d9a441"), "wet": ("Too wet", "#6a5a9c"),
         "full": ("Would grow, but trees cover half the cell or more", "#9aa89a"), "seed": ("Would grow, but no seed gets here", "#c9654f"), "room": ("Would grow, and has room and seed", "#cfe0a8")}
THERE = 0.25  # m² of trunk a hectare from which a species counts as growing in a cell
GROUND_FIELDS = (*TREE_FIELDS, "gust", "gust_50", "dams", "gyc_share")
SHELTER = "bramble_cover"  # by stand, 0 to 1: weald may turn bites away from it
BY_CELL = ("tas", "pr", "pet")  # by month; every other field with a third axis has the kinds of ground there
BITES = ("browse_lost", "browsed", "est_scale")  # by species, what browsers take: growth and stems within reach, and the share of seedlings that still come through
YOUNG = ("young_stems", "young_dbh", "young_height", "recruits")  # by species, and the first three by size: what a browser needs to know of the trees


def grown_by(model, rules, pet_form):
    """weald's settings for trees counted this finely under these rules."""
    return MODELS[model] | (TODAY | {"drought_slopes": pet_form} if rules == "today" and model != "height" else {})


def in_the_open(m, scale, slope, years, sun=SUN):
    """Trunk (cm) and height (m) of each species by year with nothing holding it back, (years, species): weald's own steps, and where it
    holds growth to the light, each year's to the wood that a lone tree's own light can make."""
    p = {k: np.asarray(v, float) for k, v in m.live(m.params0).items()}
    if m.cfg.growth_budget != "light":
        return rates._grow_np(p["h_max"], scale, slope, years)
    p, area, scale, slope = {k: v[:, None] if v.ndim == 1 else v for k, v in p.items()}, 1e4, scale[:, None], slope[:, None]

    def step(now, _):
        d, h = now
        q = p | {"d0": d - rates.dbh(h, p["h_max"])}
        fh = slope * (1 - (h - rates.H0) / (p["h_max"] - rates.H0))
        dd = jnp.maximum(scale * d * (1 - h / p["h_max"]) / (200 * h + 100 * fh * d), 0.0)
        floor = jnp.exp(-rates.leaf_area(h, q, q["fol94_a1"], q["fol94_a2"]) * rates.K_LATT / area)[:, 0]
        dd = dd * rates.light_budget(h, jnp.ones_like(h), fh * dd, 1.0, q, 1, floor, jnp.full(len(h), area), sun, dd)
        now = d + dd, jnp.minimum(h + fh * dd, p["h_max"])
        return now, now

    with jax.enable_x64(True):
        first = tuple(jnp.full((m.T, 1), v, float) for v in (rates.D_REC, rates.H0))
        d, h = jax.lax.scan(step, first, None, length=years)[1]
    return np.asarray(d)[..., 0], np.asarray(h)[..., 0]


class BoardGround:
    """weald's Ground, fed from the board. The fields hold for every year asked for; a year before the first asks what the last ones were like."""

    def __init__(self, grid, classes, fields, stands=1, pet_form=None):
        """stands: how many equal ones each kind of ground of a cell is parted into, alike but for chance. pet_form: weald's name for the evaporation its drought is worked on."""
        self.pet_form = pet_form
        self.stands, self.of = stands, len(classes)
        classes = tuple(c for c in classes for _ in range(stands))
        self.yearly, self.crowns, self.seed_in = "year_tas" in fields, None, None
        self.grid = WealdGrid(grid.ny, grid.nx, grid.cell_m, land=grid.land, y0=grid.y0, x0=grid.x0, NY=grid.NY, NX=grid.NX)
        self.classes = classes
        self.lay(fields)

    def lay(self, fields):
        part = lambda k, v: np.repeat(v, self.stands, 2) if self.stands > 1 and np.ndim(v) > 2 and np.shape(v)[2] == self.of and k not in BY_CELL else v  # noqa: E731
        self.now = {k: part(k, v) for k, v in fields.items() if k in GROUND_FIELDS}
        self.now["site_fraction"] = self.now["site_fraction"] / self.stands
        if SHELTER in fields:
            self.now[SHELTER] = fields[SHELTER]
        each = (*self.grid.shape, len(self.classes))
        self.now |= {k: np.broadcast_to(fields[k][:, :, None], (*each, fields[k].shape[-1])) for k in BITES if k in fields}
        self.year, self.usual = ({k[len(head):]: part(k[len(head):], v) for k, v in fields.items() if k.startswith(head)} for head in ("year_", "usual_"))
        if self.usual and not self.usual["moisture"].any():
            self.usual = {}

    def static(self):
        return {}

    def forcing(self, years):
        now = self.now | (self.usual if years.start < 0 else self.year) | ({} if self.seed_in is None else {"seed_in": self.seed_in})
        return {k: np.broadcast_to(v, (len(years), *v.shape)) for k, v in now.items()}

    def accept(self, year, fields):
        self.crowns = self.whole(fields["crown_cover"])

    def whole(self, x):
        """The mean of each kind of ground's stands."""
        x = np.asarray(x)
        return x if self.stands == 1 else x.reshape(*x.shape[:2], self.of, self.stands, *x.shape[3:]).mean(3)


class Trees(Process):
    name = "trees"
    step = YEAR
    reads = dict.fromkeys(TREE_FIELDS, "last")
    writes = ("cover", "height", "stems", "basal_area")
    visible = ("cover", "height")
    handles = ("clear", "plant")
    drifts = True
    blows = True
    preset = None  # the name of weald's own settings, where they are taken whole

    def __init__(self, classes, model="light", exchange_years=5, precision="float64", seed=None, native=None, yearly=(), wet=False, disturbance="reset", storm_adapt=0.0, browsed=False, past=None, lit=False, stands=1, crowns="", shelter="", rules="today", pet_form="runs", plants=False):
        """exchange_years: how often others hear of the trees, where every year is alike. Where years differ they hear each year.
        yearly: the fields of each year's own weather and water, if something publishes them.
        native: a function from species names to how native each is in each cell, or None for a world that is nowhere.
        disturbance: "reset" is weald's own stand-in for storms and fire, a stand wiped once in 300 years. Under anything else it is off.
        browsed: something eats the young trees. It is told of them each year, and tells what it took.
        rules: today or before. crowns, shelter: weald's own words, over those. pet_form: whose evaporation the ground's drought is worked on; each has its own slopes.
        storm_adapt: how far trees are used to the wind of their place, 0 to 1. At 0 a gust fells as many on a hilltop as in a sheltered lowland."""
        self.stands = stands  # to a kind of ground; crowns, shelter: weald's own words for how wide crowns are and how far bramble turns browsers away, or its defaults
        self.pace = exchange_years * YEAR
        self.exchange = YEAR if yearly or browsed else self.pace
        self.lit = lit  # tells how much light its floor gets, for plants another part grows there
        self.eaten, self.past = browsed, past  # past: years before 1950, for the notes alone
        self.precision = precision
        self.classes, self.kinds, self.outside = tuple(c for c in classes for _ in range(stands)), classes, seed or None
        self.pet_form, self.rules = pet_form, "before" if model == "height" else rules
        self.cfg = grown_by(model, rules, pet_form) | {"wet_rule": "limits" if wet else "weald"} | (CROWNS[crowns] if crowns else {}) | ({"browse_shelter": shelter} if shelter else {})
        self.native = native
        self.plants = plants  # grass, heather, bracken and wet grass under the trees
        if plants:
            self.cfg |= {"ground_layer": "simple"}
        self.filming, self._film = False, []
        self.disturbance = disturbance
        self.wind = {"storm_adapt": float(storm_adapt)} if self.windy else {}
        if self.windy:
            self.reads = self.reads | {"gust": "last", "gust_50": "last"}
        if self.burns:
            self.suffers = ("burned", "fire_intensity")
            self.writes += ("cover_needle", "cover_broad")
        if yearly:
            self.reads = self.reads | dict.fromkeys(yearly, "last")
            self.writes += ("crown_cover",)
        if browsed:
            self.reads = self.reads | dict.fromkeys((*BITES, *([SHELTER] if shelter else [])), "last")
            self.writes += YOUNG
        if lit:
            self.writes += ("floor_light",)

    def start(self, grid, seed):
        self.grid, self.seed = grid, seed
        self.recruits = None
        each = (*grid.shape, len(self.species()))
        young = {k: np.zeros(each if k == "recruits" else (*each, self.cfg["n_bins"])) for k in YOUNG} if self.eaten else {}
        out = young | {k: np.zeros((*grid.shape, len(self.kinds)) if k == "crown_cover" else grid.shape) for k in self.writes if k not in YOUNG}
        return out | ({"floor_light": np.ones((*grid.shape, len(self.classes)))} if self.lit else {})  # no tree yet, so all of it

    @staticmethod
    def species() -> list[str]:
        return list(load_taxa(recipe.load("forclim-like").get("taxa", "british15")).names)

    def begin(self, fields):
        self.ground = BoardGround(self.grid, self.kinds, fields, self.stands, self.pet_form)
        self.runner = make(recipe.load("forclim-like"), self.ground, dtype=self.precision, **({"chunk": 1} if self.ground.yearly else {}),
                           **({"observe": "stand", "seed_rain": 0.0, "dispersal": "two_dt", "support_m": REACH, "disturbance": OF_ITSELF.get(self.disturbance, self.disturbance)} | self.wind | self.cfg))
        self.taxa = list(self.runner.lib.names)
        self.native = self.native and self.native(self.taxa)
        self.usual = self._usual()
        self.drift(self.outside or self.usual)
        self.trees = self.runner.init_state(0)
        self.acts = 0
        # stems since year 0, by taxon: standing = recruited + planted - died - felled - burned
        self.ledger = {k: np.zeros(len(self.taxa)) for k in ("recruited", "died", "planted", "felled", *(["burned"] if self.burns else []))}
        self.blown = np.zeros(self.grid.shape)  # share of basal area felled by the last storm sent by hand
        self.thrown = 0.0  # stems felled by any storm since this world was opened; for the page alone
        self.fallen, self.years = np.zeros(self.grid.shape), 0  # stems felled by the yearly storms, over how many years
        self._look, self._told = jax.jit(self._observe), jax.jit(self._stand)
        self.seen = self._see()

    def _usual(self):
        return drift.usual(self.taxa, "" if self.native is None else "today")

    def natives(self) -> dict | None:
        """Share of the land where each species is native. None for a world that is nowhere."""
        return None if self.native is None else {t: round(float(self.native[self.grid.land][..., i].mean()), 3) if self.grid.land.any() else 0.0 for i, t in enumerate(self.taxa)}

    around, opened, void = None, None, None  # of a world opened from a history: the seed of the cells around, what is told of it, and the ground whose trees are void

    def surround(self, seeds):
        """Take the seed of a history's cells around the box as the usual one."""
        self.around = seeds
        self.usual = self.usual | {"native": "", "around": True}
        self.drift(self.usual)

    def take(self, other):
        """Go on from another world's trees, on the same ground."""
        self.trees, self.acts = dict(other.trees), 0
        self.ledger = {k: np.zeros(len(self.taxa)) for k in self.ledger} | {"planted": np.asarray(self.trees["n"], float).sum((0, 1, 2, 4))}
        self.seen = self._see()

    def drift(self, how):
        """Set the seed that comes from outside the map."""
        if how.get("around"):
            if self.around is None:
                raise Refused("only a world opened from a history has cells around it")
            self.arriving = self.ground.seed_in = self.around
            self.outside = how
            return
        lib = self.runner.lib.arrays(("disp_m", "seed_m2"))
        self.arriving = self.ground.seed_in = drift.arriving(self.grid, self.taxa, lib["disp_m"], lib["seed_m2"], how, self.native)
        self.outside = how

    def run(self, t0, t1, fields):
        self.ground.lay(fields)
        y, end, block = t0 // YEAR, t1 // YEAR, self.exchange // YEAR
        while y < end:
            # Whole exchanges in one call, single years around a command: two lengths to compile, the same bits.
            n = block if end - y >= block else 1
            self.runner.chunk = n
            self.trees, raw, area = self.runner.run(range(y, y + n), seed=self.seed, state=self.trees)
            for k, col in (("recruited", "recruits"), ("died", "deaths")):
                self.ledger[k] += raw[..., I[col]].sum((0, 1, 2, 3), dtype=float)
            self.recruits = raw[n - 1][..., I["recruits"]].sum(2, dtype=float) / self.grid.cell_ha if self.eaten else None
            for i in range(n):
                self.fallen = self.fallen + raw[i][..., I["felled"]].sum((2, 3), dtype=float)
                self.thrown += float(raw[i][..., I["felled"]].sum(dtype=float))
                self.years += 1
                if self.filming or y + i + 1 == end:
                    self.seen = self._reduce(raw[i], area[i])
                if self.filming:
                    self._film.append(((y + i + 1) * YEAR, self.pixels()))
            y += n

    def see(self, fields):
        self.ground.lay(fields)

    def suffer(self, fields, t):
        """The year's fires, as it ends."""
        self._burn(fields, [self.seed, 0xF14E, t // YEAR])
        self.seen = self._see()
        if self.filming and self._film and self._film[-1][0] == t:
            self._film[-1] = (t, self.pixels())

    def _burn(self, event, key):
        draw = np.random.SeedSequence(key).generate_state(1)[0]
        burned = np.repeat(np.asarray(event["burned"]), self.stands, 2)
        self.trees, killed = self.runner.burn(self.trees, burned, np.asarray(event["fire_intensity"]), seed=draw)
        gone = self._all(killed).sum((0, 1, 2), dtype=float)
        self.ledger["burned"] += gone
        return int(gone.sum())

    @property
    def burns(self):
        return "fire" in self.disturbance

    @property
    def windy(self):
        """Storms come by themselves, year by year."""
        return "storm" in self.disturbance

    def burn(self, event):
        """A fire lit by hand, now."""
        gone = self._burn(event, [self.seed, 0xF14E, 1, self.acts])
        self.acts += 1
        self.seen = self._see()
        return {"stems killed": gone}

    def _all(self, stems):
        """Stems of all the ground, from those weald counts by stand."""
        return stems

    def _patch(self, stems, draw):
        """The other way: how many weald is to set down by stand."""
        return stems

    BANDS = (0, 5, 10, 15, 20, 25, 30)  # heights in m that a storm's toll is counted by; the last is open

    def blow(self, how):
        """One storm sent by hand, now, by weald's rule, with shelter from the cells around."""
        m, before = self.runner.model, self._raw_now()[..., I["ba"]].sum((2, 3))
        draw = np.random.SeedSequence([self.seed, 0x5708, self.acts]).generate_state(1)[0]
        with jax.enable_x64(self.precision == "float64"):
            p = m.live(self.runner.params)
            h, n, _, _ = m._elements(self.trees, p)
        self.trees, gone = self.runner.blow(self.trees, how["gust"], seed=draw)
        gone = self._all(gone)
        h, n, left = np.asarray(h, float), np.asarray(self._all(n), float), np.asarray(self._all(self.trees["n"]), float)
        after = self._raw_now()[..., I["ba"]].sum((2, 3))
        self.blown = np.where(before > 0, 1 - after / np.maximum(before, 1e-12), 0.0).clip(0, 1)
        self.ledger["died"] += gone.sum((0, 1, 2), dtype=float)
        self.thrown += float(gone.sum(dtype=float))
        self.acts += 1
        self.seen = self._see()
        band = np.searchsorted(self.BANDS, h, side="right") - 1
        stood, fell = (np.bincount(band.ravel(), v.ravel(), len(self.BANDS)) for v in (n, n - left))
        return {"stems felled": int(fell.sum()), "basal area felled %": round(100 * float((before.sum() - after.sum()) / max(before.sum(), 1e-12)), 1),
                "by height": [dict(above=b, stood=int(s), fell=int(f)) for b, s, f in zip(self.BANDS, stood, fell, strict=True)]}

    def _observe(self, state):
        m = self.runner.model
        area = state["frac"] * m.cell_area
        none = jnp.zeros((*area.shape, m.T))
        return m.observe(state, self.runner.params, none, {"deaths": none}, area)

    def _see(self):
        """The trees as they stand, from the state alone, so a loaded world answers a command as the first one did."""
        with jax.enable_x64(self.precision == "float64"):
            raw, area = self._look(self.trees)
            if self.ground.yearly:
                self.ground.crowns = self.ground.whole(self.runner.export(raw, area)["crown_cover"])
            return self._reduce(raw, area)

    def _reduce(self, raw, area):
        raw = np.asarray(raw, float)
        cell = np.maximum(np.asarray(area, float).sum(-1), 1e-9)
        x = raw.sum(2)
        crown = x[..., I["ca"]]
        needle = crown[..., np.isin(self.taxa, NEEDLES)].sum(-1) / np.maximum(crown.sum(-1), 1e-9)
        return dict(needle=needle, ba=x[..., I["ba"]] / cell[..., None] * 1e4, cover=np.minimum(1, x[..., I["ca"]].sum(-1) / cell),
                    height=raw[..., I["hmax"]].max((2, 3)), stems=x[..., I["stems"]].sum(-1) / cell * 1e4)

    def publish(self):
        s = self.seen
        out = {"cover": s["cover"], "height": s["height"], "stems": s["stems"], "basal_area": s["ba"].sum(-1)} | ({"crown_cover": self.ground.crowns} if self.ground.yearly else {})
        if self.eaten or self.lit:
            with jax.enable_x64(self.precision == "float64"):
                h, n, d, floor = self._told(self.trees, self.runner.params)
            out |= self._young(h, n, d) if self.eaten else {}
            out |= {"floor_light": np.asarray(floor, float)} if self.lit else {}
        return out | {"cover_needle": s["cover"] * s["needle"], "cover_broad": s["cover"] * (1 - s["needle"])} if self.burns else out

    def _stand(self, trees, params):
        """Height, stems and trunk by class, and the share of open light that reaches the floor of each habitat, by the light rule the trees grow in."""
        m = self.runner.model
        h, n, pe, _ = m._elements(trees, m.live(params))
        d = trees["d"] if m.mean_bins else m.d_bins if m.dbh_bins else rates.dbh(h, m.params0["h_max"][:, None])
        return h, n, d, get("light", "layered_beer_lambert").fn(m._tau(trees, h, n, pe, trees["frac"] * m.cell_area))[1] if self.lit else ()

    def _young(self, h, n, d):
        """Stems a hectare of cell by species and size, the mean trunk and height of each size, and last year's recruits."""
        h, n, d = (np.asarray(v, float) for v in (h, n, d))
        stems, d = n.sum(2), np.broadcast_to(d, n.shape)
        mean = lambda v: np.where(stems > 0, (n * v).sum(2) / np.maximum(stems, 1e-12), v.mean(2))  # noqa: E731
        none = np.zeros((*self.grid.shape, len(self.taxa)))
        return dict(zip(YOUNG, (stems / self.grid.cell_ha, mean(d), mean(h), none if self.recruits is None else self.recruits), strict=True))

    # ---- commands ------------------------------------------------------------------------------------

    def effect(self, kind, share, what):
        basal = self._see()["ba"].sum()
        # weald keys an edit's draws by seed and year; a seed per edit keeps two in one year independent
        draw = np.random.SeedSequence([self.seed, self.acts]).generate_state(1)[0]  # uint32: an int may not fit in 32-bit mode
        if kind == "clear":
            # Felling part of a cell thins its stands: weald has no place inside a cell to put a gap.
            self.trees, moved = self.runner.clear(self.trees, share, seed=draw, year=0)
            moved, book, done = self._all(moved), "felled", 1.0
        elif what in self.taxa:
            stand_ha = np.asarray(self.trees["frac"]) * self.grid.cell_ha
            asked = PLANTED_PER_HA * stand_ha * share[..., None]
            self.trees, moved = self.runner.plant(self.trees, what, self._patch(asked, draw))
            moved = self._all(moved)
            book, done = "planted", float(moved.sum() / max(asked.sum(), 1e-9))
        else:
            raise Refused(f"cannot plant {what!r}; choose from {', '.join(self.taxa)}")
        self.acts += 1
        self.ledger[book] += moved.sum((0, 1, 2), dtype=float)
        self.seen = self._see()
        did = {f"stems {book}": int(moved.sum(dtype=float))}
        if kind == "clear":
            did["m² of basal area felled"] = round(float(basal - self.seen["ba"].sum()) * self.grid.cell_ha, 1)
        return done, did

    # ---- painting ------------------------------------------------------------------------------------

    paints = True

    def vigour(self) -> np.ndarray:
        """weald's growth factor in full light, (ny, nx, class, taxon), from its light, warmth, drought and wetness factors. Under
        ForClim's light curve it can pass 1. A species has one growth curve, run faster or slower by this."""
        m, key = self.runner.model, tuple(id(v) for v in (*self.ground.now.values(), *self.ground.usual.values()))
        if getattr(self, "_vigour", (None,))[0] != key:
            with jax.enable_x64(self.precision == "float64"):
                f = {k: v[0] for k, v in self.runner.forcing(range(-1, 0) if self.ground.yearly else range(1)).items()}
                p = m.live(self.runner.params)
                sun = rates.light_response(1.0, p["lc"]) if m.cfg.light_curve == "weald" else rates.light_response_94(1.0, p["kla94"])
                line = {"drought_line": True, "drought_line_entry": m.cfg.drought_entry == "line"} if m.cfg.drought_form == "line" else {}
                d = get("drivers", m.cfg.drivers).fn(m._env(f, self.trees, 0.0, p) | line, p, m.cfg.off)
                v = rates.combine([sun, d["f_gdd"], d["f_drought"], d["f_wet"]], m.cfg.combine)
                whole = lambda a: np.asarray(jnp.broadcast_to(a, (*self.trees["frac"].shape, m.T)), float)  # noqa: E731
                self._vigour = key, whole(v), {"cold": whole(d["f_gdd"]), "dry": whole(d["f_drought"]), "wet": whole(d["f_wet"])}
        return self._vigour[1]

    def _curve(self):
        """Height (m) and diameter (cm) of each species by year of growth in the open at a factor of 1, (years, taxon)."""
        if not hasattr(self, "_grown"):
            m, p = self.runner.model, {k: np.asarray(v, float) for k, v in self.runner.model.params0.items()}
            years = np.arange(LONGEST + 1)[:, None]
            if m.dbh_bins:
                slope, scale = m._slope(p, 1.0)
                sun = np.asarray(self.ground.now["rsds"])[self.grid.land] if self.grid.land.any() else SUN
                d, h = in_the_open(m, np.asarray(scale, float), np.asarray(slope, float), LONGEST, float(np.mean(sun)))
                self._grown = np.vstack([np.full_like(h[:1], rates.H0), h]), np.vstack([np.full_like(d[:1], rates.D_REC), d])
            else:
                h = rates.logistic_height(years, p["h_max"], p["r"])
                self._grown = h, np.asarray(rates.dbh(jnp.asarray(h), p["h_max"]), float)
        return self._grown

    def _crown(self, t, d):
        """m² of crown of a stem of species t by its trunk (cm)."""
        p = {k: v[t] if np.ndim(v) == 1 else v for k, v in self.runner.model.params0.items()}
        return np.asarray(rates.crown_area(rates.H0, p | {"d0": np.asarray(d, float) - float(rates.dbh(rates.H0, p["h_max"]))}), float)

    def _classes(self, t):
        """Size classes for species t: where each stands on the axis weald divides, and its height (m) and diameter (cm) in the open."""
        m, h = self.runner.model, self._curve()[0]
        if m.dbh_bins:
            each = {k: v[:, None] for k, v in m.params0.items()}  # mean classes differ by species, shared ones do not
            at, h = (np.broadcast_to(np.asarray(v, float), (m.T, m.cfg.n_bins))[t] for v in (m.d_bins, m._h_ref(each)))
            return at, h, at
        at = np.asarray(m.h_bins, float)
        return at, at, np.asarray(rates.dbh(jnp.asarray(at), m.params0["h_max"][t]), float)

    def growth(self) -> dict:
        """What the page needs to say how tall a species of some age would be here."""
        w = (np.asarray(self.trees["frac"]) * [not c.treeless for c in self.classes] * self.grid.land[..., None]).ravel()
        on = w > 0
        v = self.vigour().reshape(-1, len(self.taxa))[on]
        w, tall = w[w > 0], self._curve()[0][::5]
        q = []
        for t in range(len(self.taxa)):
            o = np.argsort(v[:, t])
            c = np.cumsum(w[o])
            q.append([round(float(v[o[np.searchsorted(c, k * c[-1])], t]), 4) for k in (0.1, 0.5, 0.9)] if len(w) else [0, 0, 0])
        bad = w[:, None] * (v < rates.STRESS_R)
        poor = bad.sum(0) / max(w.sum(), 1e-9)
        limits = self._vigour[2]
        left = [(bad * f.reshape(-1, len(self.taxa))[on]).sum(0) for f in limits.values()]
        why = [list(limits)[k] for k in np.argmin(left, 0)]
        oldest = self.runner.lib.arrays(("max_age",))["max_age"]
        h_max = np.asarray(self.runner.model.params0["h_max"], float)
        return dict(every=5, taxa=[dict(name=n, h_max=float(h_max[t]), tall=[round(float(x), 1) for x in tall[:, t]], vigour=q[t], dies=round(float(poor[t]), 3), why=why[t], oldest=float(oldest[t]))
                                       for t, n in enumerate(self.taxa)])

    def paint(self, share, where, how):
        for m in how.get("mix", []):
            if m["what"] not in self.taxa:
                raise Refused(f"cannot plant {m['what']!r}; choose from {', '.join(self.taxa)}")
        names = [c.name for c in self.classes]
        if bad := set(where.get("habitats", names)) - set(names):
            raise Refused(f"no habitat called {', '.join(sorted(bad))} here")
        frac = np.asarray(self.trees["frac"], float)
        keep = np.array([not c.treeless and c.name in where.get("habitats", names) for c in self.classes])
        share = share[..., None] * keep * (frac > 0)
        area = frac * self.grid.cell_m**2
        if not share.any():
            raise Refused("no ground there can hold trees within those limits")
        rng = np.random.default_rng([20261222, self.acts])  # not the world's seed: a kept starting forest is the same in every run
        did = {"ha": round(float((share * area).sum() / 1e4), 2)}
        if how["mode"] != "fill":
            self.trees, moved = self.runner.clear(self.trees, share, seed=rng.integers(2**31), year=0)
            self.ledger["felled"] += moved.sum((0, 1, 2), dtype=float)
            did["stems felled"] = int(moved.sum(dtype=float))
        if how["mode"] != "clear":
            planted = np.zeros(len(self.taxa))
            wanted, poor = self._wanted(share, area, how)
            for t, stems in wanted.items():
                stems = np.floor(stems + rng.random(stems.shape))  # whole stems, right on average
                _, h, d = self._classes(t)
                for k in np.flatnonzero(stems.any((0, 1, 2))):
                    size = {"dbh": float(d[k])} if self.runner.model.dbh_bins else {}
                    self.trees, moved = self.runner.plant(self.trees, self.taxa[t], stems[..., k], float(h[k]), **size)
                    planted[t] += moved.sum(dtype=float)
            self.ledger["planted"] += planted
            did["cannot live on %"] = poor
            did["planted"] = {self.taxa[t]: int(planted[t]) for t in np.flatnonzero(planted)}
        self.acts += 1
        self.seen = self._see()
        crown = self._raw_now()[..., I["ca"]].sum(-1)
        did["cover"] = round(100 * float((np.minimum(1, crown / np.maximum(area, 1e-9)) * share * area).sum() / (share * area).sum()), 1)
        return did

    def open(self, crown_m2, interval: float):
        """Clear the world and set down this much crown (m² by cell, habitat and species). Of a species' crowns, those of an age fall off with it as
        ground wiped at random once in `interval` years would; a tree is as large as that age makes it in full light there."""
        self.trees = self.runner.init_state(0)
        m, grown = self.runner.model, self._curve()[1 if self.runner.model.dbh_bins else 0]
        oldest, vigour, rng = self.runner.lib.arrays(("max_age",))["max_age"], self.vigour(), np.random.default_rng([20261224, self.seed])
        planted, K = np.zeros(len(self.taxa)), m.cfg.n_bins
        for t in np.flatnonzero(crown_m2.any((0, 1, 2))):
            v, (line, h, d) = vigour[..., t].ravel(), self._classes(t)
            each = self._crown(t, d)  # m² of crown a stem, by size
            ages = (np.arange(OPENED) + 0.5) / OPENED * min(oldest[t], 3 * interval)
            part = np.exp(-ages / interval)
            stems, flat = np.zeros((v.size, K)), np.arange(v.size)
            for age, w in zip(ages, part / part.sum(), strict=True):
                at = np.interp(np.interp(np.minimum(v * age, LONGEST), np.arange(LONGEST + 1), grown[:, t]), line, np.arange(K))
                k = np.minimum(at.astype(int), K - 2)
                n = w * crown_m2[..., t].ravel() / ((k + 1 - at) * each[k] + (at - k) * each[k + 1])
                stems[flat, k] += n * (k + 1 - at)
                stems[flat, k + 1] += n * (at - k)
            stems = np.floor(stems + rng.random(stems.shape)).reshape(*crown_m2.shape[:3], K)
            for k in np.flatnonzero(stems.any((0, 1, 2))):
                self.trees, moved = self.runner.plant(self.trees, self.taxa[t], stems[..., k], float(h[k]), **({"dbh": float(d[k])} if m.dbh_bins else {}))
                planted[t] += moved.sum(dtype=float)
        self.ledger = {k: np.zeros(len(self.taxa)) for k in self.ledger} | {"planted": planted}
        self.seen = self._see()

    def scale(self, times):
        """Multiply the stems by cell and species, in every habitat alike; whole stems, right on average."""
        n, rng = np.asarray(self.trees["n"]), np.random.default_rng([20261224, self.seed, 2])
        self.trees = self.trees | {"n": jnp.asarray(np.floor(n * times[:, :, None, :, None] + rng.random(n.shape)).astype(n.dtype))}
        self.ledger = {k: np.zeros(len(self.taxa)) for k in self.ledger} | {"planted": np.asarray(self.trees["n"], float).sum((0, 1, 2, 4))}
        self.seen = self._see()

    def crown_m2(self) -> np.ndarray:
        """m² of crown by cell and species, as the trees stand."""
        return self._raw_now()[..., I["ca"]].sum(2)

    def _raw_now(self):
        with jax.enable_x64(self.precision == "float64"):
            return np.asarray(self._look(self.trees)[0], float)

    def _wanted(self, share, area, how) -> tuple[dict, dict]:
        """Stems to set down per cell, class and size class, by species number, and the % of the ground each species
        is left out of because it would grow too slowly to live. A tree's size is that of its age in
        full light on that ground; it is split between the two nearest size classes so the mean holds."""
        m = self.runner.model
        K, grown = m.cfg.n_bins, self._curve()[1 if m.dbh_bins else 0]
        (unit, amount), = how["amount"].items()
        lack = 1.0
        if how["mode"] == "fill":
            raw = self._raw_now()
            have = 100 * raw[..., I["ca"]].sum(-1) if unit == "cover" else 1e4 * raw[..., I["stems"]].sum(-1)
            lack = np.clip(1 - have / np.maximum(area, 1e-9) / amount, 0, 1)
        total, flat = sum(x["share"] for x in how["mix"]), np.arange(area.size)
        out: dict[int, np.ndarray] = {}
        poor: dict[str, float] = {}
        for row in how["mix"]:
            if not row["share"]:
                continue
            t, part, (a, b) = self.taxa.index(row["what"]), row["share"] / total, row["ages"]
            v = self.vigour()[..., t].ravel()
            line, _, d = self._classes(t)
            crowns = self._crown(t, d)
            ages = [a] if a == b else a + (b - a) * (np.arange(AGES) + 0.5) / AGES
            spread = np.zeros((area.size, K))  # share of this row's stems in each size class
            for age in ages:
                at = np.interp(np.interp(v * age, np.arange(LONGEST + 1), grown[:, t]), line, np.arange(K))
                k = np.minimum(at.astype(int), K - 2)
                spread[flat, k] += (k + 1 - at) / len(ages)
                spread[flat, k + 1] += (at - k) / len(ages)
            if unit == "cover":
                each = np.maximum(spread @ crowns, 1e-9)  # m² of crown a stem
                n = np.minimum(amount / 100 * part / each, MOST_STEMS_HA / 1e4 * part)
            else:
                n = np.full(area.size, amount / 1e4 * part)
            lives = (v >= rates.STRESS_R).reshape(area.shape)
            if (lost := 100 * float((share * area * ~lives).sum() / (share * area).sum())) >= 0.5:
                poor[row["what"]] = round(lost)
            n = (n.reshape(area.shape) * share * area * lack * lives)[..., None] * spread.reshape(*area.shape, K)
            out[t] = out.get(t, 0.0) + n
        return out, poor

    def state(self):
        return ({k: np.asarray(v) for k, v in self.trees.items()} | {f"ledger/{k}": v for k, v in self.ledger.items()}
                | {"acts": np.int64(self.acts)} | self._outside() | ({"storm/blown": self.blown} if self.blown.any() else {})
                | ({"storm/fallen": self.fallen, "storm/years": np.int64(self.years)} if self.windy else {})
                | ({} if self.recruits is None else {"young/recruits": self.recruits}))

    def _outside(self):
        """The seed from outside as arrays. Nothing when it is the usual, so older saves still match."""
        how = self.outside
        if how == self.usual:
            return {}
        return {"drift/native": np.bool_(how.get("native") == "today"), "drift/mix": np.array([how["mix"].get(t, 0.0) for t in self.taxa]), "drift/amount": np.float64(next(iter(how["amount"].values()))),
                "drift/edges": np.array([e in how["edges"] for e in EDGES])}

    def load(self, state):
        self.acts = int(state["acts"])
        self.ledger = {k: np.array(state[f"ledger/{k}"]) for k in self.ledger}
        if missing := set(self.trees) - set(state):
            raise ValueError(f"this run was saved under other growth rules of weald's and cannot go on; it can still be watched (it lacks {', '.join(sorted(missing))})")
        self.trees = {k: jnp.asarray(v) for k, v in state.items() if k != "acts" and not k.startswith(("ledger/", "drift/", "storm/", "young/"))}
        self.blown = np.array(state.get("storm/blown", self.blown))
        self.fallen, self.years = np.array(state.get("storm/fallen", self.fallen)), int(state.get("storm/years", 0))
        self.recruits = np.array(state["young/recruits"]) if "young/recruits" in state else None
        if "drift/mix" in state:
            edges = [e for e, on in zip(EDGES, state["drift/edges"], strict=True) if on]
            self.drift({"native": "today" if state.get("drift/native", False) else "", "edges": edges, "amount": {"cover" if edges else "seeds": float(state["drift/amount"])}, "mix": dict(zip(self.taxa, state["drift/mix"].tolist(), strict=True))})
        else:
            self.drift(self.usual)
        self.seen = self._see()

    def notes(self):
        return self._opened_note() + [dict(what="Trees", status="prior", text=self._kept() + f"{self._seed_note()}"
                     " Elm's and lime's seed falls some 25 m from the tree, a guess lent by ash; histories filed before 25 December 2026 had 64 m."
                     + (" Run in 32-bit numbers, for trying things." if self.precision == "float32" else "")),
                *([dict(what="Ground plants", status="prior", text="weald's simple layer of four kinds by month, in the trees' shade. Most of its numbers are assumed. Deer let go here do not eat from it.")] if self.plants else []),
                dict(what="Work costs", status="invented", text="Game rules. They describe nobody.")]

    def _kept(self):
        """How the trees are counted, and by which rules they grow."""
        return (f"weald's trees, kept by size class: {self.cfg['n_bins']} classes of {'height' if self.runner.model.fixed_h else 'trunk'} to a species, not tree by tree. "
                + ("They grow by today's rules for crowns, shade, drought and sunshine. " if self.rules == "today" else "They grow by the rules from before 26 December 2026. "))

    def _opened_note(self):
        o = self.opened
        if not o:
            return []
        text = (f"From {o['title']}, {o['bp']:,} years before 1950: how much crown each species has in each {o['coarse'] / 1000:g} km square. Sizes, ages and places inside a square are this model's own, grown for {o['grown']} years and "
                "then scaled to what is filed. After 100 years of its own, a box in the Chilterns had 7 to 14% more crown than the history, and one by the Humber 20 to 24%.")
        if o.get("label"):
            text += f" Its bogs: {o['label']}."
        if o["lost"] >= 0.005:
            text += f" {100 * o['lost']:.0f}% of the filed crowns found no ground here that suits them and were left out."
        if o["void"]:
            text += f" In {o['void']} of {o['of']} squares, hatched, the trees are void: {o['why']}"
        return [dict(what="Opened from a history", status="modelled", text=text)]

    def _seed_note(self):
        if self.outside.get("around"):
            return "Seed from outside comes from the trees that stand in the history's squares around this box in the year it was opened, and stays so. It spreads by each species' own distance."
        how, sent = self.outside, {k for k, v in self.outside["mix"].items() if v > 0}
        only = ""
        if how.get("native"):
            kept = {t for i, t in enumerate(self.taxa) if self.native[self.grid.land][..., i].any()}
            out = sorted(sent - kept)
            only = " Only species native here today come in" + (f", so not {', '.join(out)}" if out else "") + "; ranges are mostly from the Plant Atlas 2020, by broad region."
            if self.past:
                only += " They are today's ranges, on a world of the past: pine, for one, once grew further out."
            sent &= kept
        n = len(sent)
        if not how["edges"]:
            return f"Seed from outside falls everywhere, {how['amount']['seeds']:g} per m² a year over {len(how['mix'])} species, which is assumed.{only}"
        return f"Seed from outside comes from a wood with {how['amount']['cover']:g}% cover and {n} species beyond the {' and '.join(how['edges'])} edge{'s' * (len(how['edges']) > 1)}, which is assumed. It spreads by weald's own seed numbers.{only}"

    # ---- questions from the page -----------------------------------------------------------------------

    def inside(self, cells=None) -> dict:
        """What stands on each kind of ground in some cells (numbers along the map; all of it for None), and how thick the trunks are."""
        at = np.flatnonzero(self.grid.land) if cells is None else np.unique(np.asarray(cells, int))
        if not at.size or at.min() < 0 or at.max() >= self.grid.land.size:
            raise ValueError("no such cells")
        flat = lambda a: np.asarray(a, float).reshape(self.grid.land.size, *np.shape(a)[2:])[at]  # noqa: E731
        frac, basal = flat(self.trees["frac"]), flat(self._raw_now()[..., I["ba"]])
        area, ha = frac.sum(0) * self.grid.cell_m**2, len(at) * self.grid.cell_ha
        water = {k: flat(self.ground.year[k]) for k in ("aet_pet_tm", "wetness") if k in self.ground.year}
        known = bool(water) and any(v.any() for v in water.values())
        rows = []
        for c, kind in enumerate(self.classes):
            if area[c] < 0.002 * ha * 1e4:
                continue
            m2 = basal[:, c].sum(0)
            top = [[self.taxa[t], round(float(1e4 * m2[t] / area[c]), 2)] for t in np.argsort(-m2)[:3] if m2[t] > 0]
            wet = {k: round(float((v[:, c] * frac[:, c]).sum() / frac[:, c].sum()), 3) for k, v in water.items()} if known else {}
            rows.append(dict(label=kind.name.replace("_", " "), bare=bool(kind.treeless), share=round(float(area[c] / ha / 1e4), 4), basal=round(float(1e4 * m2.sum() / area[c]), 2), top=top,
                             drink=wet.get("aet_pet_tm"), wet=wet.get("wetness")))
        return dict(habitats=rows, sizes=list(SIZES), stems=np.round(self._trunks(at) / ha, 2).tolist())

    def _trunks(self, at):
        """Stems in these cells by size of trunk and species."""
        flat = lambda a: np.asarray(a, float).reshape(self.grid.land.size, *np.shape(a)[2:])[at]  # noqa: E731
        n, stems = flat(self.trees["n"]), np.zeros((len(SIZES), len(self.taxa)))
        for t in range(len(self.taxa)):
            here = n[:, :, t]
            thick = np.where(here > 0, flat(self.trees["d"])[:, :, t], SIZES[0]) if "d" in self.trees else np.broadcast_to(self._classes(t)[2], here.shape)
            np.add.at(stems[:, t], (np.searchsorted(SIZES, thick, side="right") - 1).ravel(), here.ravel())
        return stems

    def _has(self, t):
        return np.asarray(self.trees["n"])[..., t, :].any()

    def stops(self, species: str) -> np.ndarray:
        """What keeps a species out of each cell, as a place in STOPS; 255 where no ground could hold a tree. Told for the kind of ground that suits it best there."""
        if species not in self.taxa:
            raise ValueError(f"no species called {species}")
        t, v = self.taxa.index(species), self.vigour()
        ground = (np.asarray(self.trees["frac"]) > 0) & np.array([not c.treeless for c in self.classes])
        fit = np.where(ground, v[..., t], -1)
        best = fit.argmax(-1)[..., None]
        pick = lambda a: np.take_along_axis(a, best, -1)[..., 0]  # noqa: E731
        limits, names = self._vigour[2], list(STOPS)
        out = np.where(self.seen["cover"] >= 0.5, names.index("full"), names.index("room"))
        if not self._has(t):
            out[self.arriving[..., t] <= 0] = names.index("seed")
        weak = np.stack([pick(limits[k][..., t]) for k in ("cold", "dry", "wet")]).argmin(0) + names.index("cold")
        out = np.where(pick(fit) < rates.STRESS_R, weak, out)
        out[self.seen["ba"][..., t] >= THERE] = names.index("grows")
        out[~self.grid.land | ~ground.any(-1)] = 255
        return out.astype("u1")

    def plant_table(self) -> dict:
        """The last year of the ground plants by month (weald's Runner.ground_table)."""
        return self.runner.ground_table(self.trees)

    def plant_ground(self) -> np.ndarray:
        """How much of each cell each stand of that table is."""
        return np.asarray(self.trees["frac"], float)

    # ---- pictures ------------------------------------------------------------------------------------

    def look(self) -> dict:
        """What the page needs to draw `pixels` and `detail`, in its own terms."""
        spare = iter(SPARE * 4)
        cols = [COLOURS.get(t) or next(spare) for t in self.taxa]
        ramp = ["#4a3e30", "#748042", "#589652", "#bed678"]
        return {
            "layers": [
                dict(key="taxon", label="Species", type="class", labels=self.taxa, colours=cols, weight="cover"),
                dict(key="height", label="Height", type="ramp", max=40, unit="m", per=0.2, colours=ramp),
                dict(key="cover", label="Cover", type="ramp", max=100, unit="%", per=100 / 255, colours=ramp),
                dict(key="blown", group="Storms", label="Felled by your last storm", type="ramp", ramp="dry", status="modelled", unit="%", per=100 / 255, max=25, text="Share of each cell's basal area felled by the last storm sent by hand. Full colour is a quarter or more. An experiment: weald's storm rule is new, and which species fall first is not to be trusted."),
                *([dict(key="fallen", group="Storms", label="Felled by yearly storms", type="ramp", ramp="dry", status="modelled", unit="stems/ha a century", per=FALLEN_PER, max=255 * FALLEN_PER, text="Trees felled by the yearly storms, per hectare in a century, averaged over the run so far. An experiment: weald's storm rule is new, and wold's hill winds are untried in Britain.")] if self.windy else []),
            ],
            "detail": dict(label="Basal area", unit="m²/ha", labels=self.taxa, colours=cols, per=0.5),
            "choices": {"plant": self.taxa},
            "names": {t: NAMES[t] for t in self.taxa if t in NAMES},
            "habitats": self._habitats(),
            "stops": [dict(label=a, colour=b) for a, b in STOPS.values()],
        }

    def _habitats(self) -> list:
        """Kinds of ground trees can stand on, with their share of the land."""
        a = np.asarray(self.trees["frac"])[self.grid.land].mean(0)
        return [dict(name=c.name, label=c.name.replace("_", " "), share=round(float(a[i]), 4)) for i, c in enumerate(self.classes) if not c.treeless and a[i] > 0]

    def pixels(self) -> dict:
        s, land = self.seen, self.grid.land
        lead = np.where((s["ba"].sum(-1) > 0.5) & land, s["ba"].argmax(-1), 255)
        return dict(taxon=lead.astype("u1"), height=np.clip(np.round(s["height"] * 5), 0, 255).astype("u1"),
                    cover=np.round(255 * s["cover"]).astype("u1"), blown=np.ceil(255 * self.blown).astype("u1"),
                    **({"fallen": np.clip(np.round(self.fallen * 100 / max(self.years, 1) / self.grid.cell_ha / FALLEN_PER), 0, 255).astype("u1")} if self.windy else {}))

    def film(self) -> list:
        out, self._film = self._film, []
        return out

    def detail(self) -> dict:
        ba, land = self.seen["ba"], self.grid.land
        tot = ba.sum(-1)
        gone = {k: float(self.ledger[k].sum()) for k in ("recruited", "died", "felled", "burned") if k in self.ledger}
        return dict(fate=gone | {"thrown": self.thrown}, total=np.clip(np.round(tot * 2), 0, 255).astype("u1"),
                    share=np.round(255 * ba / np.maximum(tot, 1e-9)[..., None]).astype("u1"),
                    mean=[round(float(v), 3) for v in ba[land].mean(0)],
                    stats=[f"{self.seen['stems'][land].mean():.0f} trees/ha", f"{100 * self.seen['cover'][land].mean():.0f}% cover"])
