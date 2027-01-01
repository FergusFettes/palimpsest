"""weald's preset for boxes, every tree by itself."""

import numpy as np
import pytest
from have import needs_maps, needs_records

from palimpsest import Command
from palimpsest.build import load, replay, settle
from palimpsest.models.boxes import ENDS, exposed
from palimpsest.parts import YEAR
from palimpsest.session import Live

WICKEN = dict(world="place", name="Wicken", box=[555000, 269000, 556000, 270000], size=100, model="boxes", precision="float32")


def trees(w):
    return next(p for p in w.parts if p.name == "trees")


def standing(t):
    out = np.zeros(len(t.taxa))
    np.add.at(out, np.asarray(t.trees["tx"]).ravel(), t._all(t.trees["n"]).ravel())
    return out


def test_nothing_is_this_choice_unless_asked_for():
    assert settle({})["model"] == "light" and settle({})["preset"] == ""


def test_the_preset_is_taken_whole():
    from weald.run.boxes import HASH

    s = settle(WICKEN)
    assert f"boxes@{HASH}" in s["preset"] and "young_end=middle" in s["preset"] and s["disturbance"] == "storm" and settle(s) == s
    for bad in ({"disturbance": "reset"}, {"disturbance": "fire"}, {"stands": 2}, {"plants": True}, {"rules": "before"}, {"water": "bucket"}, {"crowns": "counted"}, {"storm_adapt": 0.5}):
        with pytest.raises(ValueError, match="preset"):
            settle(WICKEN | bad)
    with pytest.raises(ValueError, match="now"):
        settle(WICKEN | {"preset": "weald preset: boxes@00000000"})
    with pytest.raises(ValueError, match="cells"):
        settle(WICKEN | {"box": [550000, 265000, 560000, 275000]})
    with pytest.raises(ValueError, match="real ground"):
        settle({"model": "boxes"})


def test_exposure_is_as_in_wealds_own_box_runs():
    low, high = (exposed(np.array([z]), np.array([0.0])) for z in (5.0, 600.0))
    assert low["dams"] == pytest.approx(12.05) and high["dams"] == 18 and high["gyc_share"] < low["gyc_share"]


@needs_maps
@needs_records
def test_wealds_settings_reach_the_trees_unchanged_and_every_tree_is_booked(tmp_path):
    from weald.processes.rates import YOUNG_MIDDLE
    from weald.run.boxes import boxes

    s = Live(WICKEN)
    w, t = s.world, trees(s.world)
    cfg, want = t.runner.model.cfg, boxes(**ENDS, drought_slopes="runs")[0]
    assert {k: getattr(cfg, k) for k in want} == want and cfg.representation == "individuals"
    assert t.runner.model._young_m2[t.taxa.index("oak")] == pytest.approx(YOUNG_MIDDLE["oak"]) == pytest.approx(0.0046)
    head = s.head()[0]
    assert head["preset"] == w.settings["preset"] and not head["can_paint"] and any("oak=0.0046" in n["text"] for n in head["notes"])
    w.advance(30 * YEAR)
    w.join("ann")
    at = (w.grid.nx * 50.0, w.grid.ny * 50.0)
    planted = w.submit(Command("ann", w.t, "plant", at, 200.0, "oak"))
    felled = w.submit(Command("ann", w.t, "clear", at, 100.0))
    assert planted["ok"] and planted["did"]["stems planted"] > 0 and felled["did"]["stems felled"] > 0
    blown = s.act("blow", {"how": {"gust": 60}})
    assert blown["ok"]
    w.advance(33 * YEAR)
    b, n = t.ledger, standing(t)
    assert n.sum() > 0 and np.allclose(n, b["recruited"] + b["planted"] - b["died"] - b["felled"], rtol=1e-5, atol=1)
    told = t.inside()
    assert np.sum(told["stems"]) * 100 == pytest.approx(n.sum(), rel=1e-3) and t.stops("oak").shape == w.grid.shape
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    for x in (w, again):
        x.advance(35 * YEAR)
    assert again.digest() == w.digest() and replay(tmp_path / "s")[1]


def test_a_trees_page_says_that_such_a_world_has_other_rules():
    from palimpsest.profiles.trees import tree

    assert tree("oak", {"model": "boxes", "world": "place", "disturbance": "storm"})["old"] == "single" and tree("oak")["old"] is False
