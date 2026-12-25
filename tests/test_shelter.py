"""Bramble that shelters young trees: its cover reaches the trees stand by stand, and stands of one kind of ground are alike but for chance."""

import dataclasses

import numpy as np
import pytest
from weald.core.model import Config

from palimpsest.build import build, load
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, precision="float32", floor="bramble", browsing="scottish", deer=300)
KNOWS = "browse_shelter" in {f.name for f in dataclasses.fields(Config)}


def part(w, name):
    return next(p for p in w.parts if p.name == name)


def test_four_stands_share_the_ground_of_one_and_each_has_its_own_bramble(tmp_path):
    w = build(ISLAND | dict(stands=4))
    w.advance(8 * YEAR)
    t, d = part(w, "trees"), part(w, "deer")
    one = np.asarray(w.board.now("site_fraction"))
    f = np.asarray(t.trees["frac"])
    assert f.shape[2] == 4 * one.shape[2] and np.allclose(f.reshape(*one.shape, 4).sum(-1), one, atol=1e-5)
    assert np.allclose(d.floor.frac.sum(-1), one.sum(-1), atol=1e-5)
    assert d.thorns.shape == f.shape and 0 < d.thorns.max() <= 1
    assert np.array_equal(w.board.now("bramble_cover"), d.thorns)
    w.save(tmp_path / "w.npz")
    again = load(tmp_path / "w.npz")
    for x in (w, again):
        x.advance(11 * YEAR)
    assert w.digest() == again.digest()


def test_shelter_needs_deer_that_browse_and_bramble():
    for less in (dict(browsing=""), dict(floor="weald")):
        with pytest.raises(ValueError, match="shelter"):
            build(ISLAND | less | dict(shelter="full"))


@pytest.mark.skipif(not KNOWS, reason="weald's pin has no browse_shelter")
def test_shelter_reaches_weald_and_moves_what_grows():
    seen = {}
    for s in ("none", "full"):
        w = build(ISLAND | dict(stands=4, shelter=s))
        w.advance(12 * YEAR)
        t = part(w, "trees")
        told = t.ground.now["bramble_cover"]  # as it was a year ago
        assert t.runner.model.cfg.browse_shelter == s and told.shape == np.asarray(t.trees["frac"]).shape and told.max() > 0
        seen[s] = np.asarray(t.trees["n"])
    assert not np.array_equal(seen["none"], seen["full"])
