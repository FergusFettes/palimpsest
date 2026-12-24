"""Seed from outside the map."""

import numpy as np
import pytest

from palimpsest.build import build, load, replay
from palimpsest.commands import Drift
from palimpsest.models.drift import arriving, beyond, ring, usual
from palimpsest.parts import YEAR, Grid

ISLAND = dict(world="island", size=32)
OAK_WEST = {"edges": ["west"], "amount": {"cover": 80}, "mix": {"oak": 1}}


def set_drift(w, how):
    return w.drift(Drift.from_dict({"time": w.t, "how": how}))


def test_a_wood_beyond_the_edge_sends_what_its_seed_curve_says():
    """Added up numerically from weald's own curve over a wide wood, and not a matter of cell size."""
    u, d = np.array([30.0, 127.0]), 250.0
    g = np.arange(2.5, 60_000, 5.0)
    got = beyond(100, 5.0, u)
    for k in range(2):
        x = d + g  # distance inland plus depth into the wood; the curve added up sideways is (1 + x²/u²)^-1.5 / 2u
        want = (1 / (2 * u[k]) * (1 + x**2 / u[k] ** 2) ** -1.5).sum() * 5
        assert got[49:51, k].mean() == pytest.approx(want, rel=0.02)
    assert np.allclose(beyond(20, 50.0, u).reshape(2, 10, 2).mean(1), beyond(2, 500.0, u)) and (np.diff(got, axis=0) < 0).all()


def test_a_ring_of_large_cells_sends_what_each_holds():
    u, seeds = np.array([30.0, 127.0]), np.array([10.0, 20.0])
    crown = np.zeros((7, 7, 2))
    crown[3, 2] = [4000, 2000]  # the kilometre west of a 1 km box
    got = ring((20, 20), 50.0, crown, 1000.0, u, seeds)
    g = np.arange(2.5, 1000, 5.0)  # the same added up point by point from weald's curve
    for k in range(2):
        for row, col in ((10, 0), (2, 1), (10, 6)):
            sub = np.arange(2.5, 50, 5.0)
            x, y = np.meshgrid(col * 50 + sub, row * 50 + sub)
            r2 = (x[..., None, None] + 1000 - g[None, None, None]) ** 2 + (y[..., None, None] - g[None, None, :, None]) ** 2
            want = (1 / (np.pi * u[k] ** 2) * (1 + r2 / u[k] ** 2) ** -2).sum((2, 3)).mean() * 25 * crown[3, 2, k] / 1e4 * seeds[k]
            assert got[row, col, k] == pytest.approx(want, rel=0.01)
    assert (ring((20, 20), 50.0, np.where(np.arange(49).reshape(7, 7, 1) == 24, 5000.0, 0), 1000.0, u, seeds) == 0).all()


def test_a_ring_agrees_with_an_endless_wood_beyond_one_edge():
    """Far from the corners, and with a rim wide enough for the wood to seem endless."""
    u, seeds, crown = np.array([44.0]), np.array([1.0]), np.zeros((21, 21, 1))
    crown[:, :10] = 1e4
    got = ring((20, 20), 50.0, crown, 1000.0, u, seeds)
    assert np.allclose(got[10, :, 0], beyond(20, 50.0, u)[:, 0], rtol=0.02)
    with pytest.raises(ValueError, match="rim"):
        ring((20, 20), 50.0, np.zeros((7, 6, 1)), 1000.0, u, seeds)


def test_sides_mix_and_amount():
    grid, taxa = Grid(6, 8, 100.0, np.ones((6, 8), bool)), ["oak", "birch"]
    u, seeds = np.array([44.0, 30.0]), np.array([275.0, 392500.0])
    at = lambda edges, mix={"oak": 1, "birch": 3}: arriving(grid, taxa, u, seeds, {"edges": edges, "amount": {"cover": 50} if edges else {"seeds": 2.0}, "mix": mix})  # noqa: E731
    assert np.allclose(at([]), [0.5, 1.5]) and (arriving(grid, taxa, u, seeds, usual(taxa)) == 0.02).all()
    n, e, s, w = (at([k]) for k in ("north", "east", "south", "west"))
    assert np.allclose(n, s[::-1]) and np.allclose(e, w[:, ::-1]) and w[0, 0, 0] > 5 * w[0, 1, 0] and n[0, 0, 0] == n[0, 7, 0]
    both = at(["north", "west"])
    assert (both >= np.maximum(n, w)).all() and (both <= n + w).all() and (at(["west"], {"oak": 1})[..., 1] == 0).all()


def test_only_what_is_sent_comes_up_and_from_that_side():
    w = build(ISLAND)
    assert set_drift(w, OAK_WEST)["ok"]
    w.advance(12 * YEAR)
    t = w.parts[1]
    n = np.asarray(t.trees["n"]).sum((2, 4))
    land = np.flatnonzero(w.grid.land.any(0))
    west, east = (n[:, c].sum() / w.grid.land[:, c].sum() for c in (land[:6], land[-6:]))
    j = t.taxa.index("oak")
    assert n[..., j].sum() > 0 and np.delete(n, j, -1).sum() == 0
    assert west > 3 * east
    off = build(ISLAND | {"drift": {"edges": [], "amount": {"seeds": 0}, "mix": {"oak": 1}}})
    off.advance(20 * YEAR)
    assert not np.asarray(off.parts[1].trees["n"]).any()


def test_it_is_logged_replayed_saved_and_carried_on(tmp_path):
    w = build(ISLAND)
    w.advance(6 * YEAR + 3)
    set_drift(w, OAK_WEST | {"edges": ["south", "west"]})
    w.advance(20 * YEAR)
    w.save(tmp_path / "d")
    again = load(tmp_path / "d")
    assert replay(tmp_path / "d")[1] and again.parts[1].outside["edges"] == ["south", "west"]
    for x in (w, again):
        x.advance(30 * YEAR)
    assert again.digest() == w.digest()


def test_what_makes_no_sense_is_refused():
    for bad in ({"edges": ["up"]}, {"amount": {"seeds": 1}}, {"mix": {"oak": 0}}, {"amount": {"cover": 101}}, {"mix": {}}):
        with pytest.raises(ValueError):
            Drift.from_dict({"time": 0, "how": OAK_WEST | bad})
    w = build(ISLAND)
    assert "triffid" in set_drift(w, OAK_WEST | {"mix": {"triffid": 1}})["reason"]
    assert "scientific" in set_drift(build(ISLAND | {"scientific": True}), OAK_WEST)["reason"]


def test_a_painting_cannot_be_undone_past_a_change_of_seed():
    from palimpsest.commands import Paint

    w = build(ISLAND)
    w.paint(Paint.from_dict(dict(time=0, area={"shape": "all"}, where={}, how=dict(mode="replace", amount={"cover": 50}, mix=[dict(what="oak", share=1, ages=[50, 60])]))))
    assert w.can_undo() == 1
    set_drift(w, OAK_WEST)
    assert w.can_undo() == 0


def test_the_seed_that_lands_is_the_seed_that_is_sent(monkeypatch):
    """What weald's establishment reads on bare ground, against what the map was told. Expect one times it: not none, not twice."""
    from weald.core.model import Model

    got, establish = [], Model.phase_b
    monkeypatch.setattr(Model, "phase_b", lambda self, state, dens, *a, **k: got.append(dens) or establish(self, state, dens, *a, **k))
    w = build(ISLAND | {"drift": {"edges": [], "amount": {"seeds": 3.0}, "mix": {"oak": 1, "birch": 2}}})
    t, land = w.parts[1], w.grid.land
    f = {k: v[0] for k, v in t.runner.forcing(range(0, 1)).items()}
    got.clear()
    t.runner.model.step(t.trees, f, 0, t.runner.params, 1, t.runner.gcell)
    sent = t.arriving[land][:, None, :]
    assert len(got) == 1 and sent.sum() > 0 and np.allclose(np.asarray(got[0], float).reshape(*land.shape, -1, len(t.taxa))[land], sent, rtol=1e-5)
