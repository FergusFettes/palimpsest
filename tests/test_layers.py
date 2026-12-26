import numpy as np
import pytest
from have import needs_records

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
    w = build(dict(world="lakes_fine", size=250, rules="before"))
    before = {m["key"]: back(m, q) for m, q in ground(w).layers()}
    assert w.experiment(Experiment(w.t, "ground", "warmer", 3.0))["ok"]
    after = {m["key"]: (m, back(m, q)) for m, q in ground(w).layers()}
    assert np.allclose(after["tas"][1], before["tas"] + 3, atol=1e-2)
    assert {k for k, (m, _) in after.items() if m["status"] == "invented"} == {"tas", "pr", "pet", "gdd5", "t_cold", "balance", "runoff"}


def test_river_length_adds_up_and_splits():
    up = scenery._upstream(np.array([1000.0, 2000, 500, 1000, 1000]), np.array(list("abccd")), np.array(list("ccdee")))
    assert np.allclose(up, [1, 2, 2, 2.5, 3])


@needs_records
def test_the_ground_inside_a_cell_adds_up_to_the_cell():
    """Expect shares of ground that sum to 1, trunk area that sums to what the map shows, and every stem in one group of sizes."""
    from palimpsest.build import build

    w = build(dict(world="britain", square="SE82", size=10, precision="float32", deer=-1))
    w.advance(12 * 30)
    t = next(p for p in w.parts if p.name == "trees")
    i = int(t.seen["ba"].sum(-1).argmax())
    r = t.inside([i])
    assert sum(h["share"] for h in r["habitats"]) == pytest.approx(1, abs=0.02)
    assert sum(h["share"] * h["basal"] for h in r["habitats"]) == pytest.approx(t.seen["ba"].reshape(-1, len(t.taxa))[i].sum(), rel=0.03)
    assert all(0 <= h["drink"] <= 1 for h in r["habitats"])
    whole = t.inside()
    assert np.sum(whole["stems"]) == pytest.approx(t.seen["stems"][w.grid.land].mean(), rel=0.02)
    for bad in ([-1], [10**6], []):
        with pytest.raises(ValueError):
            t.inside(bad)


@needs_records
def test_what_stops_a_species_is_told_by_cell():
    """Expect "grows" just where it does, "no seed" for one sent none, and the limit weald names where growth fails."""
    from palimpsest.build import build
    from palimpsest.commands import Drift
    from palimpsest.models.trees import STOPS

    w = build(dict(world="britain", square="SE82", size=10, precision="float32", deer=-1))
    w.drift(Drift.from_dict({"time": 0, "how": {"edges": [], "amount": {"seeds": 1}, "mix": {"birch": 1, "oak": 1}}}))
    w.advance(12 * 40)
    t, names = next(p for p in w.parts if p.name == "trees"), list(STOPS)
    oak, elm = t.stops("oak"), t.stops("elm")
    assert np.array_equal(oak == names.index("grows"), (t.seen["ba"][..., t.taxa.index("oak")] >= 0.25) & (oak != 255)) and (oak == 0).any()
    assert (elm == names.index("seed")).any() and not (elm == names.index("grows")).any()
    t._vigour = (t._vigour[0], np.zeros_like(t._vigour[1]), {"cold": np.ones_like(t._vigour[1]), "dry": np.full_like(t._vigour[1], 0.02), "wet": np.ones_like(t._vigour[1])})
    assert set(np.unique(t.stops("elm"))) <= {names.index("dry"), 255}
    with pytest.raises(ValueError):
        t.stops("palm")
