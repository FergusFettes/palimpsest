"""A box opened from a filed history holds what its coarse cells held."""

import numpy as np
import pytest
from have import needs_past

from palimpsest import history
from palimpsest.build import build, load
from palimpsest.commands import Drift
from palimpsest.history import FOLDER, History, Writer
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
    told = lambda w: "ranges, on a world of the past" in str(next(p for p in w.parts if p.name == "trees").notes())  # noqa: E731
    assert told(then) and not told(now)
    for bad in ({"past": 6000, "weather": "recorded"}, {"past": 20_000}, {"past": 6000, "world": "island", "square": "", "size": 32}):
        with pytest.raises(ValueError):
            build(s | bad)


@pytest.fixture
def made(tmp_path, monkeypatch):
    """A made-up history around the Humber square: oak in the west, alder alone in one square."""
    land = np.ones((1, 30, 30), bool)
    oak, alder = np.zeros((2, 1, 30, 30), "u2")
    oak[..., :15], alder[..., 12, 12] = 4000, 6000
    oak[..., 12, 12] = 0
    about = dict(lo=0, step=1, unit="m2/ha", max=10000, ramp="green")
    with Writer(tmp_path / FOLDER / "made.npz", years_bp=[6000], land=land, west=470_000, north=438_000, cell_m=1000, title="Made up", credit="", faults="", ground={"given": {"grown": {"label": "too late, and wetter than it was"}}}) as w:
        w.layer(oak, key="crown_oak", label="Oak", **about)
        w.layer(alder, key="crown_alder", label="Alder", **about)
        w.head["void"] = {"crown": "alder", "from": 0.9, "text": "made up."}
    monkeypatch.setattr(history, "ROOT", tmp_path)
    monkeypatch.setattr(zoom, "SETTLE", 5)
    return dict(world="place", box=[480_000, 418_000, 490_000, 428_000], size=1000, precision="float32", deer=-1, opened={"history": "made", "bp": 6000})


@needs_past
def test_a_box_opens_as_a_world(made, tmp_path):
    """Expect year 0 to hold what is filed, seed from the squares around, the void square told of, and a saved one to come back alike without growing again."""
    w = build(made)
    t = next(p for p in w.parts if p.name == "trees")
    have, oak = t.crown_m2() / 100, t.taxa.index("oak")
    assert w.t == 0 and have[:, :5, oak].mean() == pytest.approx(4000, rel=0.05) and have[:, 5:, oak].sum() == 0
    assert t.void.sum() == 1 == t.opened["void"] and t.void[2, 2]
    assert t.arriving[5, 0, oak] > 0 and t.arriving[..., t.taxa.index("pine")].sum() == 0
    assert w.settings["past"] == 6000 and "made up." in t.notes()[0]["text"]
    said = "too late, and wetter than it was"
    assert w.settings["opened"]["label"] == said and said in t.notes()[0]["text"] and history.History(tmp_path / FOLDER / "made.npz").head["faults"] == f"Bogs: {said}."
    assert w.board.now("cover")[:, :5].mean() > 0.2  # the others hear of the trees at once
    usual = t.usual
    w.drift(Drift.from_dict({"time": 0, "how": {"edges": [], "amount": {"seeds": 1}, "mix": {"pine": 1}}}))
    assert t.arriving[..., t.taxa.index("pine")].sum() > 0
    w.drift(Drift.from_dict({"time": 0, "how": usual}))
    assert t.arriving[..., t.taxa.index("pine")].sum() == 0
    w.advance(12)
    w.save(tmp_path / "kept")
    was, zoom.SETTLE = zoom.SETTLE, 10**6  # growing again would never end
    try:
        again = load(tmp_path / "kept")
        assert again.digest() == w.digest() and again.settings["opened"]["label"] == said
    finally:
        zoom.SETTLE = was


@needs_past
@pytest.mark.parametrize("wrong", [{"opened": {"history": "none", "bp": 6000}}, {"opened": {"history": "made", "bp": 5900}}, {"disturbance": "storm"}, {"past": 100}, {"weather": "recorded"}, {"box": [480_000, 438_000, 490_000, 448_000]}])
def test_a_box_that_cannot_be_opened_says_so(made, wrong):
    with pytest.raises(ValueError):
        build(made | wrong)


def test_a_box_is_read_from_squares_it_does_not_follow(tmp_path):
    """Expect a 10 km box on 4 km squares to come in cells of 1 km, each as the square its middle falls in."""
    oak = np.arange(30, dtype="u1").reshape(1, 5, 6)
    with Writer(tmp_path / "h.npz", years_bp=[100], land=np.ones((1, 5, 6), bool), west=0, north=20_000, cell_m=4000.0, title="t", credit="c", faults="f") as w:
        w.layer(oak, key="crown_oak", label="Oak", lo=0, step=100.0, unit="m²/ha", max=25500, ramp="green")
    h, box = History(tmp_path / "h.npz"), (10_000, 10_000, 20_000, 20_000)
    fine = oak[0].repeat(4, 0).repeat(4, 1) * 100.0
    assert zoom.step(h, box) == 1000 and zoom.step(h, (8000, 8000, 20_000, 20_000)) == 4000
    assert np.array_equal(zoom.crowns(h, 100, box, TAXA)[..., 1], fine[:10, 10:20])
    wide = zoom.crowns(h, 100, box, TAXA, rim=3)[..., 1]
    assert np.array_equal(wide[3:, :], fine[:13, 7:23]) and not wide[:3].any()


@needs_past
def test_a_world_opens_from_coarse_squares(tmp_path, monkeypatch):
    oak = np.full((1, 8, 8), 40, "u1")
    with Writer(tmp_path / FOLDER / "coarse.npz", years_bp=[6000], land=np.ones((1, 8, 8), bool), west=468_000, north=440_000, cell_m=4000.0, title="Made up", credit="", faults="f") as w:
        w.layer(oak, key="crown_oak", label="Oak", lo=0, step=100.0, unit="m²/ha", max=25500, ramp="green")
        w.head["void"] = {"crown": "oak", "from": 0.9, "text": "made up."}
    monkeypatch.setattr(history, "ROOT", tmp_path)
    monkeypatch.setattr(zoom, "SETTLE", 5)
    t = next(p for p in build(dict(world="place", box=[480_000, 418_000, 490_000, 428_000], size=1000, precision="float32", deer=-1, opened={"history": "coarse", "bp": 6000})).parts if p.name == "trees")
    assert t.crown_m2()[..., t.taxa.index("oak")].mean() / 100 == pytest.approx(4000, rel=0.05) and t.void.all() and t.arriving[0, 0, t.taxa.index("oak")] > 0
