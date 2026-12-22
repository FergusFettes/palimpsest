import numpy as np
import pytest

from palimpsest.build import build
from palimpsest.commands import Experiment
from palimpsest.models import scenery
from palimpsest.models.ground import FINE, STORE, WoldGround
from palimpsest.models.layers import MISSING, layer

have = pytest.mark.skipif(not (STORE.exists() and FINE.exists()), reason="no wold stores on this machine")


def ground(w):
    return next(p for p in w.parts if hasattr(p, "layers"))


def back(m, q):
    return np.where(q == MISSING, np.nan, m["lo"] + q * m["step"])


def test_a_layer_keeps_its_values_and_its_gaps():
    a = np.array([[1.0, np.nan], [2.5, -3.0]])
    m, q = layer("k", "g", "l", "u", "measured", "heat", a, text="")
    assert np.allclose(back(m, q), a, atol=1e-3, equal_nan=True)


def test_looking_at_layers_changes_nothing():
    a, b = build({"size": 32}), build({"size": 32})
    ground(a).layers(), ground(a).scenery()
    for w in (a, b):
        w.advance(24)
    assert a.digest() == b.digest()


@have
def test_layers_show_the_store_and_say_what_is_assumed_or_missing():
    g = WoldGround.fine("humber_fine", 100)
    made = {m["key"]: (m, q) for m, q in g.layers()}
    land, t = g.grid.land, g.raw_tile.fields
    for key, field in (("elevation", "elevation"), ("base", "base_status")):
        got, want = back(*made[key]), np.where(land, t[field], np.nan)
        assert np.allclose(got, want, atol=1e-2, equal_nan=True)
    assert np.allclose(np.moveaxis(back(*made["pr"]), 0, -1), t["pr"], atol=1e-2)
    # the trees get 0.5 where geology is missing; the map must not
    assert (made["base"][1][land] == MISSING).sum() == g.unmapped > 0
    status = {k: m["status"] for k, (m, _) in made.items()}
    assert status["tas"] == "measured" and status["pet"] == "derived"
    assert {status[k] for k in ("base", "depth", "wetness", "habitat", "soilwater")} == {"assumed"}


@have
def test_a_changed_climate_is_called_invented_and_moves_its_layers():
    w = build(dict(world="lakes_fine", size=250))
    before = {m["key"]: back(m, q) for m, q in ground(w).layers()}
    assert w.experiment(Experiment(w.t, "ground", "warmer", 3.0))["ok"]
    after = {m["key"]: (m, back(m, q)) for m, q in ground(w).layers()}
    assert np.allclose(after["tas"][1], before["tas"] + 3, atol=1e-2)
    assert {k for k, (m, _) in after.items() if m["status"] == "invented"} == {"tas", "pr", "pet", "gdd5", "t_cold", "balance", "runoff"}


def test_river_length_adds_up_and_splits():
    up = scenery._upstream(np.array([1000.0, 2000, 500, 1000, 1000]), np.array(list("abccd")), np.array(list("ccdee")))
    assert np.allclose(up, [1, 2, 2, 2.5, 3])
