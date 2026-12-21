"""Settings in, world out. A settings dict is plain JSON and is saved with every run."""

from __future__ import annotations

import platform
import subprocess
from importlib.metadata import distribution, version
from pathlib import Path

from .world import World, read_run

SIZES = {"island": {32: "32 × 32, 240 m", 64: "64 × 64, 120 m", 128: "128 × 128, 60 m"},
         "humber": {10: "10 km, 10 × 10 cells", 40: "40 km, 40 × 40 cells"}}
DEFAULTS = {"world": "island", "size": 64, "model": "light", "seed": 1, "scientific": False, "exchange_years": 5, "climate": {}}


def versions() -> dict:
    import json

    out = {k: version(k) for k in ("numpy", "jax", "jaxlib")} | {"python": platform.python_version(), "machine": platform.machine()}
    for k in ("weald", "wold"):
        url = json.loads(distribution(k).read_text("direct_url.json") or "{}")
        out[k] = url.get("vcs_info", {}).get("commit_id", version(k))
    git = subprocess.run(["git", "describe", "--always", "--dirty", "--abbrev=40"], cwd=Path(__file__).parent, capture_output=True, text=True)
    out["palimpsest"] = git.stdout.strip() or version("palimpsest-sim")
    return out


def settle(given: dict) -> dict:
    given = {k: v for k, v in given.items() if k != "versions"}
    if bad := set(given) - set(DEFAULTS):
        raise ValueError(f"unknown settings {sorted(bad)}")
    s = DEFAULTS | given
    if s["world"] not in SIZES or s["size"] not in SIZES[s["world"]] or s["model"] not in ("light", "full"):
        raise ValueError("unknown world, size or model")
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
        ground = WoldGround(s["size"])
    knobs = {k["key"]: k for k in ground.knobs}
    for k, v in s["climate"].items():
        if k not in knobs or not knobs[k]["min"] <= float(v) <= knobs[k]["max"]:
            raise ValueError(f"climate {k}={v} is not allowed here")
        ground.turn(k, float(v))
    trees = Trees(ground.classes, s["model"], int(s["exchange_years"]))
    return World(ground.grid, [ground, trees], s["seed"], s["scientific"], s | {"versions": versions()})


def load(path) -> World:
    return build(read_run(path)[0]["settings"]).restore(path)


def replay(path) -> tuple[World, bool]:
    """Rebuild a saved run from its settings and log alone. True if it ends in the same state, bit for bit."""
    meta, (log, experiments) = read_run(path)
    w = build(meta["settings"]).replay(log, experiments, meta["t"])
    w.waiting = []
    return w, w.digest() == meta["digest"]
