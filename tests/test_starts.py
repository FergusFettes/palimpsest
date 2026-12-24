"""Grown starts and told weather."""

import json

import numpy as np
import pytest

from palimpsest import history, starts
from palimpsest.build import build, load, replay
from palimpsest.commands import Blow
from palimpsest.models.ground import STORE
from palimpsest.parts import YEAR

pytestmark = pytest.mark.skipif(not STORE.exists(), reason="no wold store on this machine")
SMALL = dict(world="britain", size=10, square="SE82", precision="float32", deer=-1)


def part(w, name):
    return next(p for p in w.parts if p.name == name)


@pytest.fixture(scope="module")
def grown(tmp_path_factory):
    was, history.ROOT = history.ROOT, tmp_path_factory.mktemp("runs")
    w = build(SMALL)
    w.advance(30 * YEAR)
    starts.keep(w, "small")
    yield w
    history.ROOT = was


def test_a_start_goes_on_with_the_same_wood_and_water(grown, tmp_path):
    w = build(starts.settings("small") | {"seed": 5, "deer": -1, "disturbance": "fire", "starts": 0.0})
    old, new = part(grown, "trees"), part(w, "trees")
    assert w.t == 0 and all(np.array_equal(old.trees[k], new.trees[k]) for k in old.trees)
    assert np.array_equal(w.board.now("cover"), old._see()["cover"]) and w.board.now("cover").any()
    assert all(np.array_equal(v, part(w, "water").state()[k]) for k, v in part(grown, "water").state().items())
    w.advance(2 * YEAR)
    assert w.blow(Blow(w.t, {"gust": 40.0}))["ok"]
    w.advance(4 * YEAR)
    w.save(tmp_path)
    assert load(tmp_path).digest() == w.digest() and replay(tmp_path)[1]


def test_the_page_offers_each_grown_wood_once_and_opens_it(grown):
    """Expect copies of a place in one row, and a world of that name whose year 0 has the kept wood."""
    import json
    import shutil

    from palimpsest.server import Hub

    shutil.copy(starts.file("small"), starts.file("small-s2"))
    hub = Hub(history.ROOT)
    rows = json.loads(hub.handle("/menu", {})[0])["woods"]
    assert [sorted(r["names"]) for r in rows] == [["small", "small-s2"]] and rows[0]["place"] == "Small"
    s = hub.open[json.loads(hub.handle("/new", {"wood": "small", "seed": 9})[0])["id"]]
    assert s.settings["name"] == "Small" and s.settings["seed"] == 9
    assert np.array_equal(part(build(s.settings), "trees").trees["n"], part(grown, "trees").trees["n"])
    with pytest.raises(ValueError):
        hub.handle("/new", {"wood": "none", "seed": 1})


def test_a_start_is_refused_when_its_rules_have_changed(grown):
    path = starts.file("small")
    with np.load(path) as z:
        kept = {k: z[k] for k in z.files}
    head = json.loads(str(kept.pop("head")))
    head["rules"] |= {"weald": "another", "weald.wet_rule": "weald"}
    np.savez(starts.file("old"), head=json.dumps(head), **kept)
    with pytest.raises(ValueError, match="grown again: weald was another, now .*; weald.wet_rule was weald, now limits"):
        build(starts.settings("old") | {"deer": -1})
    with pytest.raises(ValueError, match="grown again: precision"):
        build(starts.settings("small") | {"deer": -1, "precision": "float64"})
    with pytest.raises(ValueError, match="already"):
        starts.keep(grown, "small")
    with pytest.raises(ValueError, match="no start"):
        build(SMALL | {"grown": "none"})


def test_a_world_lives_the_years_it_is_told():
    w = build(SMALL | {"lived": [1976, 1995]})
    water = part(w, "water")
    assert [int(water.record.years[water._pick(y)]) for y in (0, 1)] == [1976, 1995]
    plain = part(build(SMALL), "water")
    assert [water._pick(y) for y in range(2, 9)] == [plain._pick(y) for y in range(2, 9)]
    for wrong in ({"lived": [1776]}, {"lived": [1976], "begins": 1900}, {"lived": [1976], "weather": "average"}, {"lived": "1976"}):
        with pytest.raises(ValueError):
            build(SMALL | wrong)
