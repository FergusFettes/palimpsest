"""The deer's grass and heather from weald's ground plants: what is eaten is gone, once, and grows back when the deer are gone."""

import numpy as np

from palimpsest.build import build, load, replay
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


def test_ten_years_of_heavy_deer_then_none_the_floor_falls_and_comes_back():
    many = round(25 * KM2)
    alone = run(30, deer=0)[1]
    w, bitten = run(10, deer=many, held=25)
    assert (bitten[9, [0, 2]] < 0.9 * alone[9, [0, 2]]).all()
    w.act("deer", "take", 1.0) if hasattr(w, "act") else part(w, "deer").turn("take", 1.0)
    assert part(w, "deer").herd.n == 0
    for y in range(11, 31):
        w.advance(y * YEAR)
    assert np.allclose(standing(w), alone[29], rtol=0.05)


def test_what_is_eaten_is_gone_from_the_floor_and_only_once():
    """Each month the herd's own books and weald's plants must agree: what stood, and grew, less what was lost and eaten, is what weald is handed next."""
    w = build(ISLAND | dict(deer=round(15 * KM2)))
    w.advance(YEAR)
    d = part(w, "deer")
    h, f = d.herd, d.food
    for _ in range(12):
        was = h.standing[..., :3].copy()
        food = f.food(h.month, h.standing)
        assert np.allclose(d.floor.put(h.standing) or d.floor.held(), was, atol=0.01)
        d.floor.live(h.month, f.much(h.month // 12))
        m = h.step(food)
        grown = was + food.growth[..., :3]
        lost = grown * food.loss[..., :3]
        lost[..., 1] = was[..., 1] * food.loss[..., 1]
        eaten = m.eaten[..., :3] / h.ha
        left = h.standing[..., :3]
        assert eaten.sum() > 0 and (eaten <= grown + 0.01).all() and np.isfinite(left).all()
        live = [0, 2]
        assert (left[..., live] <= (grown - eaten)[..., live] + 0.01).all()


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


def test_trees_do_not_feel_whose_floor_the_deer_eat_when_none_are_there():
    a, b = (build(ISLAND | dict(deer=0, floor=v)) for v in ("", "weald"))
    for w in (a, b):
        w.advance(10 * YEAR)
    A, B = (part(w, "trees").trees for w in (a, b))
    assert all(np.array_equal(A[k], B[k]) for k in A)
