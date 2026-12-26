"""The deer's grass and heather from weald's ground plants: what is eaten is gone, once, and grows back when the deer are gone."""

import numpy as np
import pytest
from have import needs_wights

from palimpsest.build import build, load, replay
from palimpsest.models.ground import STORE
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, precision="float32", floor="weald")
KM2 = (32 * 0.24) ** 2


def part(w, name):
    return next(p for p in w.parts if p.name == name)


def standing(w):
    return part(w, "deer").floor.held()[w.grid.land].mean(0)  # grass live, grass dead, heather, kg a ha of land


def run(years, **more):
    w = build(ISLAND | more)
    out = []
    for y in range(1, years + 1):
        w.advance(y * YEAR)
        out.append(standing(w))
    return w, np.array(out)


@needs_wights
def test_ten_years_of_heavy_deer_then_none_the_grass_falls_and_comes_back():
    alone = run(20, deer=0)[1]
    w, bitten = run(10, deer=1400, held=40)
    assert (bitten[1:, :2] < 0.9 * alone[1:10, :2]).all()  # heather gains a little, as deer take the grass beside it
    part(w, "deer").turn("take", 1.0)
    back = []
    for y in range(11, 21):
        w.advance(y * YEAR)
        back.append(standing(w))
    share = np.array(back) / alone[10:]
    assert (np.diff(share[:, 0]) > -1e-3).all() and np.allclose(share[-1], 1, atol=0.01)


@needs_wights
def test_what_is_eaten_is_gone_from_the_floor_and_only_once():
    """Month by month: what stood, and grew, less what was lost and eaten, is what weald's plants hold next, and what the herd says stands."""
    w = build(ISLAND | dict(deer=round(15 * KM2)))
    w.advance(YEAR)
    d = part(w, "deer")
    h, f = d.herd, d.food
    for _ in range(12):
        was = d.floor.held()
        assert np.allclose(was, h.standing[..., :3], atol=0.01)
        food = f.food(h.month, h.standing)
        m = h.step(food)
        d.floor.put(h.standing)
        eaten = m.eaten[..., :3] / h.ha
        left, live, most = d.floor.held(), [0, 2], was + food.growth[..., :3]
        least = most * (1 - food.loss[..., :3]) - eaten
        most[..., 1] += most[..., 0]  # live grass that withers is dead grass
        assert eaten.sum() > 0 and (left <= most - eaten + 0.02).all()  # gone
        assert (left[..., live] >= least[..., live] - 0.02).all()  # and once


@needs_wights
def test_a_world_with_weald_s_floor_is_kept_and_goes_on_the_same(tmp_path):
    a = build(ISLAND | dict(deer=200, browsing="scottish"))
    a.advance(30)
    a.save(tmp_path / "w.npz")
    b = load(tmp_path / "w.npz")
    for w in (a, b):
        w.advance(5 * YEAR)
    assert a.digest() == b.digest()
    a.save(tmp_path / "x.npz")
    assert replay(tmp_path / "x.npz")[1]


@needs_wights
def test_trees_do_not_feel_whose_floor_the_deer_eat_when_none_are_there():
    a, b = (build(ISLAND | dict(deer=0, floor=v)) for v in ("", "weald"))
    for w in (a, b):
        w.advance(10 * YEAR)
    A, B = (part(w, "trees").trees for w in (a, b))
    assert all(np.array_equal(A[k], B[k]) for k in A)


@needs_wights
def test_the_first_deer_find_the_floor_of_the_wood_that_was_set_down():
    wood = {"time": 0, "area": {"shape": "all"}, "how": {"mode": "replace", "amount": {"cover": 60}, "mix": [{"what": "oak", "share": 1, "ages": [80, 120]}]}}
    bare, w = build(ISLAND | dict(deer=0)), build(ISLAND | dict(deer=0, start=[wood]))
    first = standing(w)
    assert first[0] < 0.6 * standing(bare)[0]
    np.testing.assert_allclose(part(w, "deer").herd.standing[w.grid.land].mean(0)[:3], first, rtol=1e-3, atol=1e-3)
    w.advance(3 * YEAR)
    assert abs(standing(w)[:2] / first[:2] - 1).max() < 0.35


@pytest.mark.skipif(not STORE.exists(), reason="needs wold's national cut")
@pytest.mark.parametrize("own", (True, False))
def test_a_good_year_is_counted_once(own):
    """Ground with its own years has told the plants of this one's warmth and water; only ground whose years are all alike is told besides."""
    w = build(dict(world="place", box=[480_000, 418_000, 483_000, 421_000], size=250, precision="float32", floor="weald", deer=0) if own else ISLAND | dict(deer=0))
    w.advance(YEAR)
    floor = part(w, "deer").floor
    kept = dict(floor.state)
    grown = []
    for much in (1.0, 2.0):
        floor.state = dict(kept)
        grown.append(floor.live(YEAR + 5, much)[0].sum())
    assert floor.ground.yearly == own and grown[0] > 0
    assert grown[1] == grown[0] if own else grown[1] > 1.5 * grown[0]
