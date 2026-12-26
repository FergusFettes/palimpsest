"""Grown starts: a wood and its soil water kept after a long run, for new worlds to begin from.

A start is refused, never converted, once the rules that grew it have changed. It hides how a wood grows up, so it is no use for questions of growth, entry or arrival."""

from __future__ import annotations

import dataclasses
import json
from types import SimpleNamespace

import numpy as np

from . import history

FOLDER = "starts"
FREE = ("disturbance", "storm_adapt", "browse_shelter")  # of weald's settings, those a world may change after its start: they strike a wood and do not shape its growth
SAME = ("world", "square", "box", "size", "model", "precision", "water", "weather", "streams", "ground", "rain", "water_steps", "level_years", "by_square", "past", "climate", "drift")  # settings a world must share with its start

LATER = {"bog": "", "stands": 1, "crowns": "", "rules": "before"}  # the same, told only when not the usual, so that older starts still serve


def file(name: str):
    if not name.replace("-", "").isalnum():
        raise ValueError("a start's name is letters, numbers and dashes")
    return history.ROOT / FOLDER / f"{name}.npz"


def rules(world) -> dict:
    """What grew a wood, by name: the packages, the ground, weald's settings and ours."""
    s, trees = world.settings, _part(world, "trees")
    out = {k: s["versions"][k] for k in ("weald", "wold", "ground_store") if k in s["versions"]}
    out |= {f"weald.{f.name}": str(getattr(trees.runner.model.cfg, f.name)) for f in dataclasses.fields(trees.runner.model.cfg) if f.name not in FREE}
    return json.loads(json.dumps(out | {k: s[k] for k in SAME} | {k: s[k] for k, usual in LATER.items() if s[k] != usual}))


def _part(world, name):
    return next((p for p in world.parts if p.name == name), None)


def keep(world, name: str):
    """File the wood of a world as a start."""
    path, trees, water = file(name), _part(world, "trees"), _part(world, "water")
    if path.exists():
        raise ValueError(f"there is a start called {name} already")
    if world.t % 12 or world.covered["trees"] != world.t:
        raise ValueError("a start is kept at the end of a year")
    s = world.settings
    head = dict(name=name, years=world.t // 12, seed=s["seed"], disturbance=s["disturbance"], events=len(world.experiments) + len(world.log), rules=rules(world), versions=s["versions"])
    arrays = {f"trees/{k}": np.asarray(v) for k, v in trees.trees.items()} | {f"water/{k}": v for k, v in (water.state() if water else {}).items()}
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part.npz")
    np.savez_compressed(part, head=json.dumps(head), **arrays)
    part.rename(path)
    return path


def head(name: str) -> dict:
    if not (path := file(name)).exists():
        raise ValueError(f"there is no start called {name}")
    with np.load(path) as z:
        return json.loads(str(z["head"]))


def settings(name: str) -> dict:
    """The settings a world needs to begin from this start; its seed and what strikes it are free."""
    return LATER | {k: v for k, v in head(name)["rules"].items() if k in SAME or k in LATER} | {"grown": name}


def begin(world, name: str) -> None:
    """Give a new world the wood and the soil water of a start."""
    import jax.numpy as jnp

    was, now = head(name)["rules"], rules(world)
    if changed := sorted(k for k in was.keys() | now.keys() if was.get(k) != now.get(k)):
        raise ValueError(f"the start {name} was grown under other rules and must be grown again: " + "; ".join(f"{k} was {was.get(k)}, now {now.get(k)}" for k in changed[:5]) + (f"; and {len(changed) - 5} more" if len(changed) > 5 else ""))
    with np.load(file(name)) as z:
        kept = {k: z[k] for k in z.files if k != "head"}
    of = lambda part: {k.split("/", 1)[1]: v for k, v in kept.items() if k.startswith(part + "/")}  # noqa: E731
    trees, water = _part(world, "trees"), _part(world, "water")
    trees.take(SimpleNamespace(trees={k: jnp.asarray(v) for k, v in of("trees").items()}))
    if water:
        water.load(of("water"))
        world.show(water)
    world.show(trees)
