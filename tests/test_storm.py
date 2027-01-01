"""Storms: wold's gusts, weald's falling trees, and both beside fire."""

import numpy as np
import pytest
from wold.engine import storm

from palimpsest.build import build, load, replay
from palimpsest.models.ground import FINE
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, disturbance="storm")


def parts(w):
    return {p.name: p for p in w.parts}


def test_each_year_gets_its_own_gust_before_its_growth():
    """Trees cover five years in one go. Expect weald to be handed, for year y, the gust wold draws for year y."""
    w = build(ISLAND)
    trees, seen = parts(w)["trees"], {}
    run = trees.run

    def spy(t0, t1, fields):
        for y in range(t0 // YEAR, t1 // YEAR):
            seen[y] = fields["gust"].max()
        run(t0, t1, fields)

    trees.run = spy
    w.advance(20 * YEAR)
    fifty = parts(w)["storm"].fifty.max()
    assert [seen[y] for y in range(20)] == pytest.approx(list(storm.gust(fifty, storm.rarity(1, 20))))
    assert parts(w)["storm"].gone.max() == pytest.approx(seen[19])


def test_storms_fell_tall_trees_and_calm_years_hardly_any():
    """The same forest under one gust. Expect 28 m/s to cost under 1 % of basal area, and 80 m/s over 5 % and far more stems (55 did, before weald 8539890 halved a load counted twice)."""
    from palimpsest.models.trees import I

    def dead(gust):
        w = build(ISLAND | {"disturbance": "none"})
        w.advance(60 * YEAR)
        calm = parts(w)["trees"]
        s = build(ISLAND)
        t = parts(s)["trees"]
        s.advance(YEAR)
        t.trees = calm.trees
        f = {k: s.board.now(k) for k in t.reads}
        before = t.ledger["died"].sum()
        t.run(60 * YEAR, 61 * YEAR, f | {"gust": np.full(s.grid.shape, gust)})
        return t.ledger["died"].sum() - before, t._raw_now()[..., I["ba"]].sum()

    still, breeze, gale = dead(0.0), dead(28.0), dead(80.0)
    assert breeze[1] > 0.99 * still[1] and gale[1] < 0.95 * still[1]
    assert breeze[0] - still[0] < 0.05 * (gale[0] - still[0])


def test_storm_and_fire_save_and_replay(tmp_path):
    w = build(ISLAND | {"disturbance": "storm+fire", "starts": 100.0})
    w.advance(23 * YEAR + 5)
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    assert again.digest() == w.digest() and replay(tmp_path / "s")[1]
    w.advance(41 * YEAR)
    again.advance(41 * YEAR)
    assert again.digest() == w.digest()


def test_only_storms_make_wind_and_the_reset_stays_apart():
    assert "gust" not in build(dict(world="island", size=32)).board.past
    with pytest.raises(ValueError, match="cannot run beside"):
        build(ISLAND | {"disturbance": "reset+storm"})
    assert "burned" not in build(ISLAND).board.past


def test_the_page_gets_the_gust_of_the_year_shown():
    from palimpsest.session import Live

    s = Live(ISLAND)
    s.packet(1)
    film = parts(s.world)["storm"]
    keys = [m["key"] for m in s.head()[0]["layers"]]
    assert "gust" in keys and film.pixels()["gust"].max() == np.round(4 * film.gone.max())


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_storms_on_real_ground_give_numbers():
    """The Lakes have slivers of habitat smaller than a tree, which the island has not."""
    w = build(dict(world="lakes_fine", size=250, precision="float32", disturbance="storm"))
    w.advance(10 * YEAR)
    assert all(np.isfinite(np.asarray(v)).all() for v in parts(w)["trees"].trees.values())


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_hills_catch_the_wind():
    """Expect flat land to share one gust, and in the Lakes the upper slopes to get more than the valley floor, none less than flat land."""
    assert np.ptp(parts(build(ISLAND))["storm"].fifty) == 0
    w = build(dict(world="lakes_fine", size=250, precision="float32", disturbance="storm"))
    s, t, share = parts(w)["storm"], parts(w)["trees"], w.board.now("site_fraction")
    names = [c.name for c in t.classes]
    gust = {n: np.average(s.fifty[..., i], weights=share[..., i]) for i, n in enumerate(names) if share[..., i].any()}
    assert gust["upper_slope"] > 1.05 * gust["valley_floor"] and s.fifty.min() > 0.97 * gust["valley_floor"]


def test_yearly_storms_leave_a_map_of_what_they_felled(tmp_path):
    """Expect some trees felled, no more than died in all, none in a world without storms, and the same map after a save. They are too few to show on the map, so it is tried with more."""
    w = build(ISLAND)
    w.advance(120 * YEAR)
    t = parts(w)["trees"]
    assert 0 < t.fallen.sum() < t.ledger["died"].sum()
    w.save(tmp_path / "run")
    again = parts(load(tmp_path / "run"))["trees"]
    assert np.array_equal(again.fallen, t.fallen) and again.years == t.years == 120
    again.fallen = 100 * again.fallen
    assert again.pixels()["fallen"].max() > 0
    calm = parts(build(ISLAND | {"disturbance": "none"}))["trees"]
    assert "fallen" not in calm.pixels()


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_storms_fire_and_wolds_water_run_together(tmp_path):
    """All of them on real ground. Expect trees felled, no water lost, and the same bits after a save."""
    w = build(dict(world="lakes_fine", size=250, precision="float32", disturbance="storm+fire"))
    w.advance(70 * YEAR)
    t = parts(w)["trees"]
    assert t.fallen.sum() > 0 and np.abs(parts(w)["water"].engine.residual()).max() < 1e-6
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    w.advance(77 * YEAR)
    again.advance(77 * YEAR)
    assert again.digest() == w.digest()
