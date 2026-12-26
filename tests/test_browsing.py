"""Deer and trees both ways: wights' own conditions for the two to meet rightly (its docs/loop.md), on the made-up island."""

import jax
import numpy as np
import pytest

from palimpsest.build import build, load, replay
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, precision="float32", browsing="scottish")
KM2 = (32 * 0.24) ** 2


def part(w, name):
    return next(p for p in w.parts if p.name == name)


def grown(years=12, **more):
    w = build(ISLAND | more)
    w.advance(years * YEAR)
    return w


def test_with_no_deer_the_trees_are_the_same():
    """Every stem the same; sizes to rounding, as a program with browsing in it adds up in another order."""
    a, b = grown(deer=0, precision="float64"), grown(deer=-1, browsing="", exchange_years=1, precision="float64")
    A, B = (part(w, "trees").trees for w in (a, b))
    assert float(np.asarray(A["n"]).sum()) > 0 and all(np.array_equal(A[k], B[k]) for k in ("n", "frac", "slow"))
    assert all(np.allclose(A[k], B[k], rtol=1e-12, atol=1e-12) for k in A)


def test_nothing_is_bitten_that_was_not_eaten():
    """Share times offer, over the trees, is the kg eaten in each cell, but where all there was is gone."""
    w = grown(8, deer=400)
    d = part(w, "deer")
    share = d.took["browse_lost"]
    whole = share.min(-1) < 0.999
    assert d.eaten.sum() > 0 and whole.any() and np.allclose((share * d.offer).sum(-1)[whole], d.eaten[whole], rtol=1e-6, atol=1e-6)


def test_more_deer_fewer_young_trees_come_through():
    past = []
    for n in (0, 4, 16):
        w = grown(20, deer=round(1.5 * n * KM2), held=n)
        s = w.board.now("young_stems")[w.grid.land]
        past.append((s * (w.board.now("young_height")[w.grid.land] > 2)).sum((0, 2)))
    past = np.array(past)
    many = past[0] > 0.02 * past[0].sum()
    assert many.sum() >= 2 and (past[0] > past[1])[many].all() and (past[1] > past[2])[many].all()


def test_a_bare_year_does_not_empty_a_browsed_wood():
    """Where hardly a seedling comes through, whole recruits are nought in most years; the seedlings that feed the deer are still there."""
    w = build(ISLAND | dict(deer=0))
    w.advance(4 * YEAR)
    d, f = part(w, "deer"), {k: w.board.now(k) for k in ("young_stems", "young_dbh", "young_height", "recruits")}
    d._greet(f)
    before = d.offer.sum()
    d.under = np.full_like(d.under, 1e-6)
    d._greet(f | {"recruits": np.zeros_like(f["recruits"])})
    assert before > 0 and d.offer.sum() > 0.9 * before


@pytest.mark.parametrize("meets", [1, 5])
def test_recruits_are_read_beside_the_share_they_came_through_under(meets):
    """However seldom the two meet, each January sees the recruits of the year before, and divides them by what that year let through."""
    w = build(ISLAND | dict(deer=300, held=5, meets=meets))
    t, d = part(w, "trees"), part(w, "deer")
    live, greet, made, seen = t.run, d._greet, {}, []

    def run(t0, t1, fields):
        live(t0, t1, fields)
        made[t.recruits.tobytes()] = t1 // YEAR - 1, fields["est_scale"].copy()

    def look(fields):
        seen.append((made.get(np.asarray(fields["recruits"]).tobytes()), d.under.copy()))
        greet(fields)

    t.run, d._greet = run, look
    w.advance(20 * YEAR)
    assert [m[0] for m, _ in seen[1:]] == list(range(19)) and all(np.array_equal(m[1], under) for m, under in seen[1:])
    assert d.took["est_scale"].min() < 0.9


def test_a_run_saved_before_the_working_body_keeps_its_own(tmp_path):
    from palimpsest.build import saved

    assert saved({"settings": {"world": "island"}})["body"] == "default" and build(ISLAND).settings["body"] == "working"
    old = part(build(ISLAND | dict(deer=300, body="default")), "deer")
    assert (old.body["newborn"], old.body["frail"]) == (0.004, 0.0015)  # whatever wights takes as its own later


def test_a_held_herd_is_brought_down_in_autumn():
    w = build(ISLAND | dict(deer=300, held=2))
    w.advance(10)
    assert part(w, "deer").herd.n > 2 * KM2 * 1.5
    w.advance(11 + YEAR)
    d = part(w, "deer")
    assert d.culled > 0 and d.herd.n <= round(2 * d.herd.land.walkable.sum() * d.herd.ha / 100)


@pytest.mark.parametrize("meets, at", [(1, 5 * YEAR), (1, 5 * YEAR + 7), (5, 7 * YEAR)])
def test_saved_in_any_month_and_gone_on_with_the_same_to_the_bit(tmp_path, meets, at):
    w = build(ISLAND | dict(deer=200, held=5, meets=meets))
    w.advance(at)
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    for x in (w, again):
        x.advance(12 * YEAR)
    assert again.digest() == w.digest() and part(w, "deer").took["browse_lost"].any()
    w.save(tmp_path / "t")
    assert replay(tmp_path / "t")[1]


def test_what_deer_that_browse_may_be_told():
    for bad in (dict(browsing="welsh"), dict(held=-1), dict(meets=0), dict(browsing="", meets=5), dict(deer=-1), dict(body="lean")):
        with pytest.raises(ValueError):
            build(ISLAND | bad)


def test_weald_bites_nothing_of_its_own_where_our_deer_browse():
    """weald can browse for itself and would multiply its bite on seedlings into ours."""
    w = build(ISLAND | dict(deer=4))
    assert part(w, "trees").runner.model.cfg.browse == "off"


def test_what_a_browser_sees_is_the_same_compiled():
    w = build(dict(world="island", size=32, disturbance="none", browsing="scottish", floor="weald", precision="float64"))
    w.advance(10 * YEAR)
    t = w.parts[1]
    with jax.enable_x64(True):
        slow = t._stand(t.trees, t.runner.params)
        quick = t._told(t.trees, t.runner.params)
    assert t.lit and t.eaten and np.asarray(slow[3]).size
    for a, b in zip(slow, quick, strict=True):
        assert np.allclose(np.asarray(a), np.asarray(b), rtol=1e-12, atol=1e-12)
