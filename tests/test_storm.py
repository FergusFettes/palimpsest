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
    """The same forest under one gust. Expect 28 m/s to cost under 1 % of basal area, and 55 m/s over 5 % and far more stems."""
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

    still, breeze, gale = dead(0.0), dead(28.0), dead(55.0)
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


def test_a_storm_sent_by_hand(tmp_path):
    """Expect nothing from still air, more from a harder gust, trees under 10 m to stand, and the same again from the log.
    Not the tallest hit hardest: weald's are stout, and slender ones of 15 to 20 m fall first."""
    from palimpsest.commands import Blow
    from palimpsest.session import Live

    w = build(ISLAND)
    w.advance(60 * YEAR)
    w.save(tmp_path / "grown")

    def blow(gust):
        w = load(tmp_path / "grown")
        t = parts(w)["trees"]
        died, stems = t.ledger["died"].sum(), np.asarray(t.trees["n"]).sum()
        did = w.blow(Blow.from_dict(dict(time=w.t, how={"gust": gust})))["did"]
        assert np.asarray(t.trees["n"]).sum() == stems - did["stems felled"] == stems - (t.ledger["died"].sum() - died)
        assert all(np.isfinite(np.asarray(v)).all() for v in t.trees.values())
        return w, did

    still, mild, hard = blow(0)[1], blow(35)[1], blow(50)[1]
    assert still["stems felled"] == 0 and 0 < mild["basal area felled %"] < hard["basal area felled %"]
    part = {b["above"]: b["fell"] / b["stood"] for b in hard["by height"] if b["stood"]}
    assert part[0] == part[5] == 0 and max(part.values()) > 0.1

    w, _ = blow(50)
    w.advance(65 * YEAR)
    w.save(tmp_path / "after")
    assert load(tmp_path / "after").digest() == w.digest() and replay(tmp_path / "after")[1]
    assert Live(ISLAND).head()[0]["can_blow"] and not Live(dict(world="island", size=32)).head()[0]["can_blow"]
    with pytest.raises(ValueError, match="gust must be between"):
        Blow.from_dict(dict(time=0, how={"gust": 99}))


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_storms_on_real_ground_give_numbers():
    """The Lakes have slivers of habitat smaller than a tree, which the island has not."""
    w = build(dict(world="lakes_fine", size=250, precision="float32", disturbance="storm"))
    w.advance(10 * YEAR)
    assert all(np.isfinite(np.asarray(v)).all() for v in parts(w)["trees"].trees.values())
