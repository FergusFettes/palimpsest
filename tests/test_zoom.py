"""A box opened from a filed history holds what its coarse cells held."""

import numpy as np
import pytest

from palimpsest.build import build
from palimpsest.history import History, Writer
from palimpsest.models import zoom

TAXA = ["birch", "oak", "pine"]


@pytest.fixture
def filed(tmp_path):
    rng = np.random.default_rng(2)
    with Writer(tmp_path / "h.npz", years_bp=[200, 100], land=np.ones((2, 9, 8), bool), west=1000, north=20_000, cell_m=1000, title="t", credit="c", faults="f") as w:
        for t in ("birch", "oak"):
            w.layer(rng.integers(1, 60, (2, 9, 8)).astype("u1"), key=f"crown_{t}", label=t, lo=0, step=100.0, unit="m²/ha", max=25500, ramp="green")
    return History(tmp_path / "h.npz")


def test_crowns_are_read_where_the_box_lies(filed):
    """Expect the cells of the box in species order, none for one the history lacks, and nothing beyond the map."""
    a = filed.layer("crown_oak")[1].reshape(9, 8) * 100.0
    got = zoom.crowns(filed, 100, (3000, 13_000, 6000, 16_000), TAXA)
    assert np.array_equal(got[..., 1], a[4:7, 2:5]) and not got[..., 2].any()
    wide = zoom.crowns(filed, 100, (1000, 17_000, 4000, 20_000), TAXA, rim=2)
    assert np.array_equal(wide[2:, 2:, 1], a[:5, :5]) and not wide[:2].any() and not wide[:, :2].any()
    for box, bp in (((3500, 13_000, 6000, 16_000), 100), ((3000, 13_000, 6000, 16_000), 150)):
        with pytest.raises(ValueError):
            zoom.crowns(filed, bp, box, TAXA)


def test_crowns_are_shared_out_without_loss():
    """Expect each coarse cell's sum back, nothing where a species cannot live, and what has no ground told."""
    rng = np.random.default_rng(3)
    coarse, area, pull = rng.random((3, 3, 2)) * 1e5, rng.random((12, 12, 4)), rng.random((12, 12, 4, 2))
    pull[:4, :4, :, 1] = 0
    out, lost = zoom.share_out(coarse, area, pull)
    back = out.sum(2).reshape(3, 4, 3, 4, 2).sum((1, 3))
    assert np.allclose(back + lost, coarse) and lost[0, 0, 1] == coarse[0, 0, 1] and np.count_nonzero(lost) == 1 and not out[:4, :4, :, 1].any()
    have = out.sum(2) * 0.5
    assert np.allclose((have * zoom.back_to(coarse, have)).reshape(3, 4, 3, 4, 2).sum((1, 3)), coarse - lost)


def test_a_world_opens_with_what_it_was_given():
    """On the island, 4 by 4 cells to a coarse one. Expect crowns within 3 % at opening, and again after growth and scaling."""
    w = build(dict(world="island", size=32, disturbance="none"))
    trees = w.parts[1]
    taxa, area = trees.taxa, np.asarray(trees.trees["frac"], float) * w.grid.cell_m**2
    area = area * [not c.treeless for c in trees.classes]
    v = trees.vigour()
    want = np.zeros((8, 8, len(taxa)))
    room = area.sum(-1).reshape(8, 4, 8, 4).sum((1, 3))
    want[..., taxa.index("birch")], want[..., taxa.index("oak")] = 0.2 * room, 0.3 * room
    crown, lost = zoom.share_out(want, area, np.where(v >= 0.1, v, 0))
    trees.open(crown, zoom.INTERVAL)
    total = lambda: trees.crown_m2().sum((0, 1))  # noqa: E731
    assert total() == pytest.approx((want - lost).sum((0, 1)), rel=0.03) and lost.sum() < 0.2 * want.sum()
    w.advance(20 * 12)
    for _ in range(3):
        trees.scale(zoom.back_to(want, trees.crown_m2()))
    assert total() == pytest.approx((want - lost).sum((0, 1)), rel=0.03)


def test_a_world_of_the_past_has_that_dates_weather():
    """Expect cooler springs at 6,000 BP than today's average year, the same ground, a note that says so, and no recorded years."""
    from palimpsest.models.cuts import HOME
    from palimpsest.models.past import FILES

    if not all((HOME / "past" / f).exists() for f in FILES):
        pytest.skip("no weather of the past on this disk")
    s = dict(world="britain", square="SE82", size=10, weather="average", deer=-1)
    now, then = build(s), build(s | {"past": 6000})
    a, b = (np.asarray(w.board.now("tas")).mean((0, 1)) for w in (now, then))
    assert (b - a)[2:5].max() < 0 and np.abs(b - a).max() < 4
    assert np.array_equal(now.board.now("site_fraction"), then.board.now("site_fraction"))
    assert any("6,000 years before 1950" in n["text"] for n in then.parts[0].notes())
    for bad in ({"past": 6000, "weather": "recorded"}, {"past": 20_000}, {"past": 6000, "world": "island", "square": "", "size": 32}):
        with pytest.raises(ValueError):
            build(s | bad)
