"""Painting trees by hand, starting forests, and the ages they are given."""

import dataclasses
import json

import numpy as np
import pytest
from weald.core.model import RAW

from palimpsest import Command
from palimpsest.build import build, load, replay
from palimpsest.commands import Paint
from palimpsest.models.trees import MODELS, Trees
from palimpsest.parts import YEAR, Grid, painted

ISLAND = dict(world="island", size=32, model="light")
PINE = [dict(what="pine", share=70, ages=[40, 120]), dict(what="birch", share=30, ages=[10, 40])]
ALL = {"shape": "all"}


def stroke(area=ALL, where=None, t=0, **how):
    return Paint.from_dict(dict(time=t, area=area, where=where or {}, how=dict(mode="replace", amount={"cover": 40}, mix=PINE) | how))


def test_painted_areas_have_the_right_size():
    g = Grid(40, 50, 100.0, np.ones((40, 50), bool))
    line = painted(g, dict(shape="brush", points=[[1000, 1000], [3000, 1000]], radius=300.0))
    assert line.sum() * 1e4 == pytest.approx(2000 * 600 + np.pi * 300**2, rel=0.01)
    tri = painted(g, dict(shape="outline", points=[[500, 500], [2500, 500], [500, 3500]]))
    assert tri.sum() * 1e4 == pytest.approx(3e6, rel=0.01) and tri[10, 6] == 1 and tri[34, 20] == 0
    off = painted(g, dict(shape="brush", points=[[-200.0, 100.0]], radius=300.0))
    assert 0 < off.sum() * 1e4 < np.pi * 300**2 / 2 and painted(g, ALL).all()
    assert painted(g, dict(shape="brush", points=[[9e6, 9e6]], radius=300.0)).sum() == 0


def test_cover_mix_and_limits_are_what_was_asked():
    w = build(ISLAND)
    trees, elev, land = w.parts[1], w.board.now("elevation"), w.grid.land
    e = w.paint(stroke(where={"height": [0, 150]}))
    assert e["ok"] and e["did"]["cover"] == pytest.approx(40, abs=2)
    cover, low = w.board.now("cover"), land & (elev < 100)
    assert (cover[elev > 150] == 0).all() and cover[low].mean() == pytest.approx(0.4, abs=0.03)
    crown = trees._raw_now()[..., RAW.index("ca")].sum((0, 1, 2))
    assert crown[trees.taxa.index("pine")] / crown.sum() == pytest.approx(0.7, abs=0.02)
    before = w.board.now("stems").copy()
    assert w.paint(stroke(mode="fill"))["did"]["cover"] == pytest.approx(40, abs=2)
    assert w.board.now("stems")[low].mean() < 1.1 * before[low].mean() and w.board.now("cover")[land & (elev > 150)].mean() > 0.3
    w.paint(stroke(amount={"stems": 800}))
    assert w.board.now("stems")[land].mean() == pytest.approx(800, rel=0.01)
    assert w.paint(stroke(mode="clear"))["did"]["cover"] == 0 and w.board.now("stems").sum() == 0
    stands = trees._raw_now()[..., RAW.index("stems")].sum((0, 1, 2))
    assert np.allclose(stands, trees.ledger["planted"] + trees.ledger["recruited"] - trees.ledger["died"] - trees.ledger["felled"])


@pytest.mark.parametrize("model", ["light", "full", "height"])
def test_an_age_gives_the_height_weald_grows_to(monkeypatch, model):
    """Thin stands that get no seedlings, set down as saplings and grown 60 years, against stands painted at 60. The height
    classes start at 30: their saplings lag weald's own curve by a fifth."""
    first = 30 if model == "height" else 0
    monkeypatch.setitem(MODELS, model, MODELS[model] | dict(est_cap=0.0))
    kinds = ("pine", "birch", "oak")

    def world(age):
        w = build(ISLAND | {"model": model})
        w.parts[1] = t = Trees(w.parts[0].classes, model, seed={"edges": [], "amount": {"seeds": 0}, "mix": {"oak": 1}})
        t.start(w.grid, 1)
        t.begin({k: w.board.now(k) for k in t.reads})
        w.paint(stroke(amount={"stems": 60}, mix=[dict(what=k, share=1, ages=[age, age]) for k in kinds]))
        return w, t

    def height(t, k):
        r = t._raw_now()[..., t.taxa.index(k), :]
        return r[..., RAW.index("nh")].sum() / r[..., RAW.index("stems")].sum()

    (w, grown), (_, aged) = world(first), world(60)
    grown.run(0, (60 - first) * YEAR, {k: w.board.now(k) for k in grown.reads})
    got = {k: (round(height(aged, k), 1), round(height(grown, k), 1)) for k in kinds}
    assert all(a == pytest.approx(b, rel=0.1) for a, b in got.values()), got


def test_paint_is_logged_replayed_saved_and_undone(tmp_path):
    w = build(ISLAND)
    w.join("ann")
    w.paint(stroke({"shape": "brush", "points": [[3000, 3000], [5000, 4000]], "radius": 500}))
    w.advance(10 * YEAR)
    w.paint(stroke({"shape": "outline", "points": [[2000, 2000], [5000, 2000], [4000, 5000]]}, {"slope": [0, 20]}, mode="fill"))
    d, n = w.digest(), w.seq
    w.paint(stroke(mode="clear"))
    w.paint(stroke())
    assert w.can_undo() == 3 and w.undo()["left"] == 2 and w.undo()["left"] == 1 and w.digest() == d and w.seq == n
    w.submit(Command("ann", w.t, "clear", (3840.0, 3840.0), 300.0))
    assert w.can_undo() == 0
    with pytest.raises(ValueError, match="nothing to undo"):
        w.undo()
    w.advance(20 * YEAR)
    w.save(tmp_path / "run")
    assert replay(tmp_path / "run")[1] and load(tmp_path / "run").digest() == w.digest()


def test_a_starting_forest_is_the_same_trees_under_any_seed(tmp_path):
    q = stroke({"shape": "brush", "points": [[3800, 3800]], "radius": 1500})
    w, start = build(ISLAND | dict(seed=1)), json.loads(json.dumps([{k: q.as_dict()[k] for k in ("area", "where", "how")}]))
    w.paint(q)
    a = build(ISLAND | dict(start=start, scientific=True))
    assert np.array_equal(a.parts[1].trees["n"], w.parts[1].trees["n"]) and not a.experiments
    a.advance(5 * YEAR)
    a.save(tmp_path / "s")
    assert replay(tmp_path / "s")[1] and load(tmp_path / "s").digest() == a.digest()
    assert not a.paint(q)["ok"]


def test_what_cannot_be_painted_is_refused():
    w = build(ISLAND)
    d = w.digest()
    assert "choose from" in w.paint(stroke(mix=[dict(what="triffid", share=1, ages=[1, 2])]))["reason"]
    assert "no ground" in w.paint(stroke(where={"height": [4000, 5000]}))["reason"]
    assert "no habitat" in w.paint(stroke(where={"habitats": ["moon"]}))["reason"]
    assert w.digest() == d
    bad = [dict(area={"shape": "blob"}), dict(area={"shape": "brush", "points": [], "radius": 50}), dict(area={"shape": "brush", "points": [[0, float("nan")]], "radius": 50}),
           dict(area={"shape": "outline", "points": [[0, 0], [1, 1]]}), dict(amount={"cover": 200}), dict(amount={}), dict(mix=[]), dict(mode="burn"),
           dict(mix=[dict(what="oak", share=0, ages=[1, 2])]), dict(mix=[dict(what="oak", share=1, ages=[9, 2])]), dict(where={"slope": [50, 10]})]
    for q in bad:
        with pytest.raises(ValueError):
            stroke(**q)


def test_a_stroke_clears_once_and_free_work_is_in_the_log(tmp_path):
    w = build(ISLAND)
    w.join("ann")
    w.paint(stroke())
    path = [[2000.0, 3840.0], [5600.0, 3840.0]]
    e = w.submit(Command("ann", w.t, "clear", (2000.0, 3840.0), 1000.0, path=path))
    assert not e["ok"] and "needs" in e["reason"]
    w.set_free("ann", True)
    e = w.submit(Command("ann", w.t, "clear", (2000.0, 3840.0), 1000.0, path=path))
    assert e["ok"] and e["area_ha"] == pytest.approx((3600 * 2000 + np.pi * 1000**2) / 1e4, rel=0.02) and w.accounts["ann"].balance(w.t) == 1000
    assert w.board.now("cover")[16, 10:22].max() == 0 and w.board.now("cover")[8, 16] > 0.2
    w.advance(5 * YEAR)
    w.set_free("ann", False)
    assert w.accounts["ann"].balance(w.t) == 1000 and not w.submit(Command("ann", w.t, "clear", (3840.0, 3840.0), 3000.0))["ok"]
    w.save(tmp_path / "f")
    assert replay(tmp_path / "f")[1] and load(tmp_path / "f").digest() == w.digest()
    assert "path" not in w.submit(Command("ann", w.t, "clear", (3840.0, 3840.0), 100.0))


def test_the_list_says_what_stops_a_species():
    """Alder is weald's least drought-tolerant tree: on ground dried by hand it is the first to go, and the reason given is drought."""
    w = build(dict(world="island", size=32))
    trees = w.parts[1]
    assert set(trees.look()["names"]) == set(trees.taxa)
    now = trees.ground.now
    trees.ground.now = now | {"aet_pet_tm": np.full_like(now["aet_pet_tm"], 0.88)}
    g = {t["name"]: t for t in trees.growth()["taxa"]}
    assert g["alder"]["dies"] == 1 and g["alder"]["why"] == "dry" and g["birch"]["dies"] < 0.5


@pytest.mark.parametrize("wet_rule", ["weald", "limits"])
def test_vigour_is_wealds_own_reduction_of_growth(wet_rule):
    """Expect the factor growth is shown by to be the one weald grows a tree in full light by, with its wetness rule and its soils in."""
    from weald.processes.registry import get

    w = build(ISLAND)
    w.advance(5 * YEAR)
    t = w.parts[1]
    m, p = t.runner.model, t.runner.params
    m.cfg = dataclasses.replace(m.cfg, wet_rule=wet_rule)
    f = {k: v[0] for k, v in t.runner.forcing(range(0, 1)).items()}
    live = m.live(p)
    drv = m._rates(t.trees, f, live)[5]
    _, reduced = get("growth", "optimum_times_reduction").fn(1.0, 1.0, drv, live, m.cfg.combine, m.cfg.light_curve)
    assert np.allclose(t.vigour(), reduced, rtol=1e-6)


def test_a_run_saved_before_the_rules_changed_keeps_its_own(tmp_path):
    """Such a run says nothing of its rules. Expect it to go on under the earlier ones, and to say so when saved again."""
    w = build(ISLAND | {"tree_rules": "earlier"})
    del w.settings["tree_rules"]
    w.save(tmp_path / "old")
    back, new = load(tmp_path / "old"), build(ISLAND)
    size, yew = zip(*((c.mortality_size, c.yew_measured) for c in (next(p for p in x.parts if p.name == "trees").runner.model.cfg for x in (back, new))), strict=True)
    assert size == yew == (False, True) and back.settings["tree_rules"] == "earlier"
