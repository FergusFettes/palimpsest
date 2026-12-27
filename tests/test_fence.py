"""Deer fences, herds held to a number, and a world beside itself without deer."""

import numpy as np
import pytest

from palimpsest.build import build
from palimpsest.commands import Experiment, Fence
from palimpsest.parts import YEAR
from palimpsest.session import Live

pytest.importorskip("wights")
ISLAND = dict(size=32, seed=2, deer=60, precision="float32")


def deer(w):
    return next(p for p in w.parts if p.name == "deer")


def box(w):
    ny, nx = w.grid.shape
    c = w.grid.cell_m
    return {"shape": "outline", "points": [[nx * c * a, ny * c * b] for a, b in ((0.35, 0.35), (0.65, 0.35), (0.65, 0.65), (0.35, 0.65))]}


@pytest.fixture(scope="module")
def fenced():
    w = build(ISLAND)
    w.advance(YEAR)
    assert w.fence(Fence.from_dict({"time": w.t, "area": box(w), "up": True}))["ok"]
    w.advance(4 * YEAR)
    return w


def test_no_deer_stands_inside_a_fence_and_it_comes_down_again(fenced):
    d = deer(fenced)
    assert d.fenced.sum() > 10 and d.herd.n and not d.fenced.ravel()[d.herd.a["cell"]].any()
    w = build(ISLAND)
    for up in (True, False):
        assert w.fence(Fence.from_dict({"time": 0, "area": {"shape": "all"}, "up": up}))["ok"]
    assert deer(w).fenced is None and np.array_equal(deer(w).herd.land.walkable, deer(w).open_land)


def test_a_fence_is_saved_and_replayed(fenced, tmp_path):
    from palimpsest.build import load

    fenced.save(tmp_path / "a")
    again = load(tmp_path / "a")
    assert np.array_equal(deer(again).fenced, deer(fenced).fenced)
    assert build(ISLAND).replay(fenced.log, fenced.experiments, fenced.t).digest() == fenced.digest()


def test_a_held_herd_is_brought_down_each_autumn():
    w = build(ISLAND)
    assert w.experiment(Experiment(0, "deer", "hold", 2.0))["ok"]
    w.advance(2 * YEAR)
    d = deer(w)
    assert d.culled and d.herd.n <= 1.6 * 2 * d.open_land.sum() * w.grid.cell_ha / 100


def test_a_world_beside_itself_without_deer():
    s = Live(ISLAND)
    s.act("fence", {"area": box(s.world), "up": True})
    s.world.advance(3 * YEAR)
    before = s.world.digest()
    r = s.act("without", {})
    assert r["deer"] > 0 and len(r["rows"]) == 4 and len(r["maps"]) == 2 and s.world.digest() == before


def test_hungry_wolves_are_held_back_by_nothing_but_their_appetite():
    kept = {}
    for ways in ("middle", "hunger"):
        w = build(ISLAND | {"wolves": ways, "deer": 200})
        assert w.experiment(Experiment(0, "deer", "wolf", 3.0))["ok"] and deer(w).wolves.n == 3
        w.advance(YEAR)
        kept[ways] = deer(w).killed
    assert 200 > kept["hunger"] > 1.3 * kept["middle"] > 0
    w = build(ISLAND | {"wolves": "hunger"})
    assert w.experiment(Experiment(0, "deer", "wolf", 40.0))["ok"] and deer(w).wolves.n == 40


def test_the_page_is_told_where_wolves_killed():
    s = Live(ISLAND | {"wolves": "hunger", "deer": 200})
    s.act("experiment", {"part": "deer", "knob": "wolf", "value": 3})
    s.world.advance(YEAR)
    d = deer(s.world)
    fell, killed = d.felled(), d.killed
    assert len(fell) == killed > 0 and all(0 <= t < YEAR and d.open_land.ravel()[c] for t, c in fell) and d.felled() == []
