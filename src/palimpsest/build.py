"""Settings in, world out. A settings dict is plain JSON and is saved with every run."""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path

import numpy as np

from . import history
from .commands import Drift, Paint
from .world import World, read_run

SIZES = {"island": {32: "32 × 32, 240 m", 64: "64 × 64, 120 m", 128: "128 × 128, 60 m"},
         "britain": {10: "10 km, 10 × 10 cells", 40: "40 km, 40 × 40 cells"},
         **{k: {c: f"{name}, 10 km, {c} m cells" for c in (250, 100)} for k, name in (("humber_fine", "Humber"), ("lakes_fine", "Lake District"))}}
WATER = ("bucket", "engine")  # weald's monthly bucket on the average year, or wold's engine year by year
CELLS = (100, 250, 1000)  # metres, for a place anyone picks
MOST_CELLS, LEAST_SIDE = 40_000, 10
SIZES["place"] = {c: f"{c} m cells" for c in CELLS}
DEFAULTS = {"world": "island", "size": 64, "square": "", "box": [], "name": "", "start": [], "model": "light", "preset": "", "rules": "today", "precision": "float64", "seed": 1, "scientific": False, "exchange_years": 5, "begins": 0, "past": None, "lived": [], "grown": "", "water_steps": 0, "level_years": 0, "by_square": False, "opened": {}, "climate": {}, "drift": {}, "water": "", "weather": "", "streams": "", "ground": "", "rain": "", "deer": None, "browsing": "", "held": None, "twig_mix": 0.6, "meets": 1, "body": "working", "wolves": "middle", "floor": "", "disturbance": "reset", "starts": 1.0, "leafy": 0.2, "storm_adapt": 0.0, "stands": 1, "crowns": "", "shelter": "", "bog": "", "plants": False}
DISTURBANCE = ("reset", "none", "fire", "storm", "storm+fire")
OLD = {"water": "bucket", "weather": "average", "streams": "river", "ground": "dry", "rain": "terraclimate", "deer": -1, "water_steps": 1, "level_years": 1, "body": "default", "rules": "before"}  # what a run saved without a word on them was made with


def _git(*args) -> str | None:
    """git's answer, or None if it failed. An absolute path, no cwd and close_fds=False let Python use
    posix_spawn: forking after the geo libraries are loaded can crash the child on macOS."""
    exe = shutil.which("git")
    if not exe:
        return None
    r = subprocess.run([exe, "-C", str(HERE), *args], capture_output=True, text=True, close_fds=False)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def _made(name: str) -> str:
    """Which code of a package runs here: its commit if it came from git, its version if from PyPI, unknown if from a folder that may change."""
    try:
        d = distribution(name)
    except PackageNotFoundError:
        return ABSENT
    if (url := d.read_text("direct_url.json")) is None:
        return d.version
    return json.loads(url).get("vcs_info", {}).get("commit_id") or UNKNOWN


def _versions() -> dict:
    out = {k: version(k) for k in ("numpy", "jax", "jaxlib")} | {"python": platform.python_version(), "machine": platform.machine()}
    out |= {k: _made(name) for k, name in (("weald", "weald"), ("wold", "wold-ground"), ("wights", "wights"))}
    tracked = _git("ls-files", "--error-unmatch", "build.py")  # not some other repository around an install
    out["palimpsest"] = (tracked and _git("describe", "--always", "--dirty", "--abbrev=40")) or UNKNOWN
    h = hashlib.sha256()
    for f in sorted(HERE.rglob("*.py")):
        h.update(f"{f.relative_to(HERE)}\0".encode() + f.read_bytes() + b"\0")
    out["palimpsest_source"] = h.hexdigest()
    return out


UNKNOWN, ABSENT = "unknown", "not installed"
HERE = Path(__file__).parent
VERSIONS = _versions()  # once, at import: the code this process runs, whatever happens to the files later


def differences(was: dict, now: dict | None = None) -> list[str]:
    """How this program differs from the one that made a run. An unknown version never counts as the same."""
    return [f"{k}: was {was.get(k, UNKNOWN)}, now {v}" for k, v in (now or VERSIONS).items() if v == UNKNOWN or was.get(k) != v]


def settle(given: dict) -> dict:
    given = {k: v for k, v in given.items() if k != "versions"}
    if bad := set(given) - set(DEFAULTS):
        raise ValueError(f"unknown settings {sorted(bad)}")
    if given.get("world") == "humber":
        raise ValueError("the Humber world read a store with a river fault and is gone; use world britain, square SE82")
    s = DEFAULTS | given
    if s["world"] == "britain":
        s["square"] = str(s["square"] or "SE82").replace(" ", "").upper()
    elif s["square"]:
        raise ValueError("only britain has grid squares")
    s["water"] = s["water"] or ("bucket" if s["world"] == "island" else "engine")
    if not s["weather"]:
        from .models.cuts import weathered

        asked = s["begins"] or s["lived"] or s["rain"] == "haduk"  # only a record can give these: without one they are refused, not left out
        s["weather"] = "recorded" if s["water"] == "engine" and not s["opened"] and (asked or weathered()) else "average"
    s["ground"] = s["ground"] or ("wet" if s["water"] == "engine" else "dry")
    if s["ground"] not in ("wet", "dry") or (s["ground"] == "wet" and s["water"] != "engine"):
        raise ValueError("ground must be wet or dry, and only wold's engine knows wet ground")
    s["rain"] = s["rain"] or ("haduk" if s["weather"] == "recorded" else "terraclimate")
    if s["rain"] not in ("haduk", "terraclimate") or (s["rain"] == "haduk" and s["weather"] != "recorded"):
        raise ValueError("rain must be haduk or terraclimate, and only recorded weather uses haduk")
    if s["bog"] not in ("", "dry", "wet", "mapped") or (s["bog"] and (s["world"] != "place" or s["size"] != 100 or s["ground"] != "wet" or s["by_square"] or s["opened"])):
        raise ValueError("bog is mapped, or dry or wet, wold's two bounds, or nothing; it lies on a place of 100 m cells with wold's water by the cell")
    if s["water"] not in WATER or s["weather"] not in ("average", "recorded"):
        raise ValueError("water must be bucket or engine, and weather average or recorded")
    if s["water"] == "bucket" and s["weather"] != "average":
        raise ValueError("the bucket knows only the average year; choose water engine for recorded weather")
    if s["water"] == "engine" and s["world"] == "island":
        raise ValueError("wold's engine needs real ground, and the island is made up")
    if isinstance(s["begins"], bool) or not isinstance(s["begins"], int) or not (s["begins"] == 0 or 1000 <= s["begins"] <= 2100):
        raise ValueError("a world begins in a year from 1000 to 2100, or in 0 for no date")
    if s["past"] is not None:
        if isinstance(s["past"], bool) or not isinstance(s["past"], int) or not 0 <= s["past"] <= 12_000:
            raise ValueError("past is a date from 0 to 12000 years before 1950, or nothing for today's average weather")
        if s["world"] == "island" or s["weather"] != "average" or s["begins"]:
            raise ValueError("a world of the past needs real ground, the average weather and no recorded years")
    if s["opened"]:
        s = _opened(s, given)
    from .models.engine import MOST_LEVELS, MOST_STEPS, wolds

    for k, most in (("water_steps", MOST_STEPS), ("level_years", MOST_LEVELS)):
        if isinstance(s[k], bool) or not isinstance(s[k], int) or not 0 <= s[k] <= most:
            raise ValueError(f"{k} must be from 1 to {most}, or 0 for wold's own")
        s[k] = s[k] or (wolds()[k] if s["ground"] == "wet" else 1)  # dry ground is the ground as it was, its water too
    if not isinstance(s["by_square"], bool) or (s["by_square"] and s["water"] != "engine"):
        raise ValueError("by_square is true or false, and only wold's engine works water by the square")
    if not isinstance(s["lived"], (list, tuple)) or any(isinstance(y, bool) or not isinstance(y, int) for y in s["lived"]):
        raise ValueError("lived is a list of recorded years, in the order a world lives them first")
    s["lived"] = list(s["lived"])
    if s["lived"] and (s["weather"] != "recorded" or s["begins"]):
        raise ValueError("only a world with recorded weather and no date of its own can be told which years to live")
    if not isinstance(s["grown"], str) or (s["grown"] and (s["opened"] or s["start"] or s["begins"])):
        raise ValueError("a grown start is a name, and a world that has one is not opened from a history, painted or dated")
    s["name"] = " ".join(str(s["name"]).split())[:60]
    if (s["world"] == "place") != bool(s["box"]):
        raise ValueError("a place needs a box, and only a place has one")
    if s["world"] not in SIZES or s["size"] not in SIZES[s["world"]] or s["model"] not in ("light", "shared", "full", "height", "boxes"):
        raise ValueError("unknown world, size or model")
    if s["world"] == "place":
        s["box"] = _box(s["box"], s["size"])
    s["start"] = [Paint.from_dict(p | {"time": 0}).as_dict() for p in s["start"]]
    if s["drift"]:
        s["drift"] = Drift.from_dict({"time": 0, "how": s["drift"]}).how
    if s["model"] == "boxes":
        s = _boxes(s, given)
    if s["precision"] not in ("float64", "float32"):
        raise ValueError("precision must be float64 or float32")
    if s["scientific"] and s["precision"] != "float64":
        raise ValueError("a scientific run must use float64")
    if s["disturbance"] not in DISTURBANCE:
        raise ValueError(f"disturbance must be one of {', '.join(DISTURBANCE)}. The reset already stands for storms and fire, so it cannot run beside them")
    s["storm_adapt"] = float(s["storm_adapt"])
    if not 0 <= s["storm_adapt"] <= 1:
        raise ValueError("storm_adapt must be between 0 and 1")
    s["starts"] = float(s["starts"])
    if not 0 <= s["starts"] <= 100:
        raise ValueError("starts must be between 0 and 100 fires per 100 km² a year")
    s["leafy"] = float(s["leafy"])
    if not 0 <= s["leafy"] <= 1:
        raise ValueError("leafy, the speed of fire in broadleaves in leaf beside bare ones, must be between 0 and 1")
    from .models.deer import BODIES, CHOICES, WOLVES
    from .models.trees import CROWNS, RULES

    if s["browsing"] not in ("", *CHOICES):
        raise ValueError(f"browsing must be one of {', '.join(CHOICES)}, or nothing for deer that leave trees alone")
    if s["floor"] not in ("", "weald", "bramble"):
        raise ValueError("floor must be weald, for its ground plants as the deer's grass and heather, bramble, for those and bramble among them, or nothing for wights' stand-in")
    if isinstance(s["stands"], bool) or s["stands"] not in range(1, 17):
        raise ValueError("stands is how many each kind of ground of a cell is parted into, 1 to 16")
    if s["rules"] not in RULES:
        raise ValueError(f"rules must be one of {', '.join(RULES)}")
    if s["model"] == "height":  # weald's trees of before 22 December, which today's rules cannot grow
        s["rules"] = "before"
    if s["crowns"] not in ("", *CROWNS):
        raise ValueError(f"crowns must be one of {', '.join(CROWNS)}, or nothing for weald's own default")
    if s["shelter"] not in ("", "none", "half", "full"):
        raise ValueError("shelter must be none, half or full, or nothing")
    if s["shelter"] and not (s["browsing"] and s["floor"] == "bramble"):
        raise ValueError("shelter is bramble's from deer that browse: it needs browsing, and floor bramble")
    if not isinstance(s["plants"], bool):
        raise ValueError("plants must be true or false")
    if s["plants"] and s["floor"]:
        raise ValueError("deer that browse graze ground plants of their own: leave plants out, or let the deer leave trees alone")
    if s["plants"] and (s["grown"] or s["model"] == "height"):
        raise ValueError("ground plants need a world begun with them, and trees kept by trunk")
    if s["body"] not in BODIES:
        raise ValueError(f"body must be one of {', '.join(BODIES)}")
    if s["wolves"] not in WOLVES:
        raise ValueError(f"wolves must be one of {', '.join(WOLVES)}")
    number = lambda v, top: not isinstance(v, bool) and isinstance(v, (int, float)) and 0 <= v <= top  # noqa: E731
    if not (s["held"] is None or number(s["held"], 40)) or not number(s["twig_mix"], 5) or isinstance(s["meets"], bool) or s["meets"] not in range(1, 26):
        raise ValueError("held is 0 to 40 deer a km2 or nothing, twig_mix 0 to 5, and deer and trees meet every 1 to 25 years")
    if not s["browsing"] and (s["twig_mix"], s["meets"]) != (0.6, 1):
        raise ValueError("twig_mix and meets are for deer that browse")
    if not 1 <= s["exchange_years"] <= 100:
        raise ValueError("exchange_years must be between 1 and 100")
    return s


def _boxes(s: dict, given: dict) -> dict:
    """weald's preset for boxes is taken whole: nothing a world may choose beside it changes what grows."""
    from .models.boxes import MOST_CELLS as MOST
    from .models.boxes import preset

    if given.get("disturbance", "storm") != "storm":
        raise ValueError("weald's box preset has storms of its own in place of clearing at random, and no fire: choose disturbance storm")
    if s["world"] == "island" or s["water"] != "engine" or s["ground"] != "wet":
        raise ValueError("weald's box preset needs real ground with wold's water and wet ground")
    off = ("rules", "crowns", "shelter", "stands", "storm_adapt", "browsing", "floor", "plants", "opened", "grown", "start", "past")
    if bad := [k for k in off if s[k] != DEFAULTS[k]]:
        raise ValueError(f"weald's box preset is taken whole, so {', '.join(bad)} cannot be set beside it")
    cells = (s["box"][2] - s["box"][0]) * (s["box"][3] - s["box"][1]) // s["size"] ** 2 if s["box"] else (10_000 // s["size"]) ** 2 if s["world"].endswith("_fine") else s["size"] ** 2
    if cells > MOST:
        raise ValueError(f"that box has {cells:,} cells, and with every tree by itself the most is {MOST:,}")
    name = preset()[1]
    if s["preset"] not in ("", name):
        raise ValueError(f"this world grew under {s['preset']}, and weald's preset is now {name}; it can still be watched, but not gone on with")
    return s | {"disturbance": "storm", "preset": name}


def _opened(s: dict, given: dict) -> dict:
    """A box of a filed history, at one of its dates: that date's weather, and the trees and rules an opening is tried with."""
    o = s["opened"]
    if not isinstance(o, dict) or set(o) - {"label"} != {"history", "bp"} or not isinstance(o["history"], str) or isinstance(o["bp"], bool) or not isinstance(o["bp"], int):
        raise ValueError("an opened world needs the name of a history and a year before 1950")
    if s["world"] != "place" or s["water"] != "engine" or s["model"] != "light" or s["ground"] != "wet":
        raise ValueError("a history is opened as a place, with wold's water and the light trees")
    if s["disturbance"] != "reset":
        raise ValueError("a history is opened under the random clearing it was made with, not storms or fire of its own")
    if given.get("past", o["bp"]) not in (None, o["bp"]) or given.get("weather", "average") not in ("", "average") or s["begins"]:
        raise ValueError("an opened world has the average weather of its own date")
    if (path := history.ROOT / history.FOLDER / f"{o['history']}.npz").exists() and (label := history.History(path).head.get("label")):
        o = o | {"label": label}  # what must be said of the bogs goes with the world, and is kept with it
    return s | {"opened": o, "past": o["bp"], "weather": "average", "rain": "terraclimate"}


def _box(box, cell) -> list[int]:
    if not isinstance(box, (list, tuple)) or len(box) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or v % cell for v in box):
        raise ValueError(f"a box is west, south, east, north in metres on the British grid, in steps of {cell}")
    x0, y0, x1, y1 = box = [int(v) for v in box]
    ny, nx = (y1 - y0) // cell, (x1 - x0) // cell
    if min(nx, ny) < LEAST_SIDE:
        raise ValueError(f"that box is too small: each side needs {LEAST_SIDE} cells, {LEAST_SIDE * cell / 1000:g} km")
    if nx * ny > MOST_CELLS:
        raise ValueError(f"that box has {nx * ny:,} cells and the most is {MOST_CELLS:,}; make it smaller or use larger cells")
    return box


def title(s: dict) -> str:
    if s["world"] != "place":
        return f'{s.get("square", "")} {SIZES[s["world"]][s["size"]]}'.strip()
    w, h = ((s["box"][i + 2] - s["box"][i]) / 1000 for i in (0, 1))
    return f'{s["name"] or "Somewhere in Britain"}, {w:g} × {h:g} km, {s["size"]} m cells'


def build(given: dict | None = None, fresh: bool = True) -> World:
    """fresh: grow what a new world begins with. False for one about to be put into a saved state."""
    from .models.cuts import ground as cut_ground
    from .models.fire import Fire
    from .models.ground import FINE_BOXES, Island, WoldGround, land_in, store
    from .models.native import share
    from .models.storm import Storm
    from .models.trees import Trees

    s = settle(given or {})
    if s["world"] == "island":
        ground = Island(s["size"], s["seed"], mosaic=s["model"] == "full")
    elif s["world"] == "place":
        if not land_in(s["box"]):
            raise ValueError("there is no land there that the Ordnance Survey maps")
        root = store() if s["size"] == 1000 else cut_ground(s["box"], s["size"], VERSIONS["wold"])
        ground = WoldGround(root, tuple(s["box"]), title(s), s["bog"])
    elif s["world"] in FINE_BOXES:
        name, box = FINE_BOXES[s["world"]]
        ground = WoldGround(cut_ground(box, s["size"], VERSIONS["wold"]), box, f"{name} at {s['size']} m")
    else:
        ground = WoldGround.square(s["square"], s["size"])
    if s["past"] is not None:
        ground.go_back(s["past"])
    if s["world"] != "island" and s["rules"] == "today" and s["model"] != "height":
        ground.shut = {"warmer": "a warmer run would work out evaporation by another formula than the one today's drought rule was drawn on"}
    knobs = {k["key"]: k for k in ground.knobs}
    for k, v in s["climate"].items():
        if k not in knobs or not knobs[k]["min"] <= float(v) <= knobs[k]["max"]:
            raise ValueError(f"climate {k}={v} is not allowed here")
        if v and k in ground.shut:
            raise ValueError(ground.shut[k])
        ground.turn(k, float(v))
    if s["world"] != "island":
        ground.flood(s["ground"] == "wet")
    native = None if s["world"] == "island" else lambda taxa: share(*ground.national(), taxa)
    water = None
    if s["water"] == "engine":
        from .models.engine import Water

        water = Water(ground.root, ground.box, ground.grid.land, ground.publish()["site_fraction"], ground.classes, s["seed"], s["weather"], s["streams"], s["ground"] == "wet", s["rain"], s["begins"], s["lived"], s["water_steps"], s["level_years"], s["by_square"], ground.bog)
        s["streams"] = water.streams
    if s["model"] == "boxes":
        from .models.boxes import Singles

        ground.for_boxes()
        trees = Singles(ground.classes, exchange_years=int(s["exchange_years"]), precision=s["precision"], seed=s["drift"], native=native, yearly=water.writes, wet=True)
    else:
        trees = Trees(ground.classes, s["model"], int(s["exchange_years"]), s["precision"], {} if s["opened"] else s["drift"], native, water.writes if water else (), wet=s["ground"] == "wet", disturbance=s["disturbance"], storm_adapt=s["storm_adapt"], browsed=bool(s["browsing"]), past=s["past"], lit=bool(s["floor"]), stands=s["stands"], crowns=s["crowns"], shelter=s["shelter"], rules=s["rules"], pet_form="thornthwaite" if s["world"] == "island" else "runs", plants=s["plants"])
    parts = [ground, trees, *([water] if water else [])]
    recorded = s["weather"] == "recorded"
    if trees.burns:
        ground.for_fire()
        parts.append(Fire(ground.classes, s["starts"], water is not None, recorded, s["leafy"]))
    if trees.windy:
        parts.append(Storm(*ground.national(), ground.lift(), ground.publish()["site_fraction"]))
    from .models.deer import Deer

    fits = Deer.fits(ground.grid.cell_m, ground.grid.land.size * ground.grid.cell_ha / 100)
    if s["deer"] is None:
        s["deer"] = 0 if fits and VERSIONS["wights"] != ABSENT else -1
    if s["deer"] < 0 and (s["browsing"] or s["held"] is not None or s["floor"]):
        raise ValueError("there are no deer here to browse or to hold")
    if s["deer"] >= 0:
        if VERSIONS["wights"] == ABSENT:
            raise ValueError("deer need wights, which is not installed here: uv sync --extra deer")
        if not fits:
            raise ValueError("deer need cells of 500 m or less and a place of 400 km² or less")
        f = ground.publish()
        parts.append(Deer(f["site_fraction"], np.array([c.wetness for c in ground.classes]), f["base_status"], np.array([c.treeless for c in ground.classes]), recorded, s["browsing"], s["held"], s["twig_mix"], s["meets"], s["body"],
                          s["floor"], ground.classes, water.writes if water else (), s["ground"] == "wet", s["stands"], s["wolves"], bool(trees.burns)))
        parts[-1].eats = trees.species()
    w = World(ground.grid, parts, s["seed"], s["scientific"], s | {"versions": VERSIONS | ({"ground_store": ground.store} if s["world"] != "island" else {})})
    if s["opened"]:
        from .models.zoom import begin

        begin(w, trees, s, build if fresh else None)
    if s["grown"] and fresh:
        from .starts import begin as go_on

        go_on(w, s["grown"])
    for p in s["start"]:
        w.paint(Paint.from_dict(p), record=False)
    if s["floor"] and fresh and (s["opened"] or s["grown"] or s["start"]):
        parts[-1].resettle({k: w.board.now(k) for k in parts[-1].reads})
    if s["deer"] > 0:
        parts[-1].turn("release", s["deer"])
    return w


def saved(meta: dict) -> dict:
    """The settings of a saved run, in today's words."""
    s = OLD | meta["settings"]
    return s | {"model": "shared"} if meta.get("format", 1) < 3 and s.get("model", "light") == "light" else s


MOVED = 0.05  # share of a cell whose ground may be another kind on a newer map before a saved world is refused; ours


def load(path) -> World:
    meta = read_run(path)[0]
    w = build(saved(meta), fresh=False)
    trees, store = next((p for p in w.parts if p.name == "trees"), None), w.settings["versions"].get("ground_store")
    if trees is None or store == meta["settings"].get("versions", {}).get("ground_store"):
        return w.restore(path)
    now = np.asarray(trees.trees["frac"])
    w.restore(path)
    was = np.asarray(trees.trees["frac"])
    if moved := int((np.abs(was - now).max(-1) > MOVED).sum()):
        raise ValueError(f"this world was saved on an older map of the ground, and {moved} of its {was[..., 0].size} cells have changed since, some to lake, so its trees would stand in the wrong places; it can still be watched, but not gone on with")
    return w


def replay(path) -> tuple[World, bool]:
    """Rebuild a saved run from its settings and log alone. True if it ends in the same state, bit for bit."""
    meta, (log, experiments) = read_run(path)
    w = build(saved(meta)).replay(log, experiments, meta["t"])
    w.waiting = []
    return w, w.digest() == meta["digest"]
