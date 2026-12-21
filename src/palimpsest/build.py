"""Settings in, world out. A settings dict is plain JSON and is saved with every run."""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
from importlib.metadata import distribution, version
from pathlib import Path

from .world import World, read_run

SIZES = {"island": {32: "32 × 32, 240 m", 64: "64 × 64, 120 m", 128: "128 × 128, 60 m"},
         "britain": {10: "10 km, 10 × 10 cells", 40: "40 km, 40 × 40 cells"},
         **{k: {c: f"{name}, 10 km, {c} m cells" for c in (250, 100)} for k, name in (("humber_fine", "Humber"), ("lakes_fine", "Lake District"))}}
DEFAULTS = {"world": "island", "size": 64, "square": "", "model": "light", "precision": "float64", "seed": 1, "scientific": False, "exchange_years": 5, "climate": {}}


def _git(*args) -> str | None:
    """git's answer, or None if it failed. An absolute path, no cwd and close_fds=False let Python use
    posix_spawn: forking after the geo libraries are loaded can crash the child on macOS."""
    exe = shutil.which("git")
    if not exe:
        return None
    r = subprocess.run([exe, "-C", str(HERE), *args], capture_output=True, text=True, close_fds=False)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def _versions() -> dict:
    out = {k: version(k) for k in ("numpy", "jax", "jaxlib")} | {"python": platform.python_version(), "machine": platform.machine()}
    for k in ("weald", "wold"):
        url = json.loads(distribution(k).read_text("direct_url.json") or "{}")
        out[k] = url.get("vcs_info", {}).get("commit_id") or UNKNOWN
    tracked = _git("ls-files", "--error-unmatch", "build.py")  # not some other repository around an install
    out["palimpsest"] = (tracked and _git("describe", "--always", "--dirty", "--abbrev=40")) or UNKNOWN
    h = hashlib.sha256()
    for f in sorted(HERE.rglob("*.py")):
        h.update(f"{f.relative_to(HERE)}\0".encode() + f.read_bytes() + b"\0")
    out["palimpsest_source"] = h.hexdigest()
    return out


UNKNOWN = "unknown"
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
    if s["world"] not in SIZES or s["size"] not in SIZES[s["world"]] or s["model"] not in ("light", "full"):
        raise ValueError("unknown world, size or model")
    if s["precision"] not in ("float64", "float32"):
        raise ValueError("precision must be float64 or float32")
    if s["scientific"] and s["precision"] != "float64":
        raise ValueError("a scientific run must use float64")
    if not 1 <= s["exchange_years"] <= 100:
        raise ValueError("exchange_years must be between 1 and 100")
    return s


def build(given: dict | None = None) -> World:
    from .models.ground import Island, WoldGround
    from .models.trees import Trees

    s = settle(given or {})
    if s["world"] == "island":
        ground = Island(s["size"], s["seed"], mosaic=s["model"] == "full")
    else:
        ground = WoldGround.square(s["square"], s["size"]) if s["world"] == "britain" else WoldGround.fine(s["world"], s["size"])
    knobs = {k["key"]: k for k in ground.knobs}
    for k, v in s["climate"].items():
        if k not in knobs or not knobs[k]["min"] <= float(v) <= knobs[k]["max"]:
            raise ValueError(f"climate {k}={v} is not allowed here")
        ground.turn(k, float(v))
    trees = Trees(ground.classes, s["model"], int(s["exchange_years"]), s["precision"])
    return World(ground.grid, [ground, trees], s["seed"], s["scientific"], s | {"versions": VERSIONS | ({"ground_store": ground.store} if s["world"] != "island" else {})})


def load(path) -> World:
    return build(read_run(path)[0]["settings"]).restore(path)


def replay(path) -> tuple[World, bool]:
    """Rebuild a saved run from its settings and log alone. True if it ends in the same state, bit for bit."""
    meta, (log, experiments) = read_run(path)
    w = build(meta["settings"]).replay(log, experiments, meta["t"])
    w.waiting = []
    return w, w.digest() == meta["digest"]
