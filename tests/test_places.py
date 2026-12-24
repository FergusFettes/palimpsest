"""Places anyone picks: cut on demand, and found by name."""

import numpy as np
import pytest

from palimpsest.build import build, replay, settle, title
from palimpsest.commands import Paint
from palimpsest.models import cuts, places
from palimpsest.models.ground import STORE
from palimpsest.parts import YEAR

have_raw = pytest.mark.skipif(not STORE.exists() or not (cuts.RAW[1] / "os_terrain50").exists(), reason="no wold data on this machine")
AFFRIC = dict(world="place", size=250, box=[218000, 820000, 222000, 824000], name="Glen Affric")


@have_raw
def test_a_box_is_cut_once_kept_painted_and_replayed(tmp_path, monkeypatch):
    monkeypatch.setattr(cuts.ground, "__defaults__", (tmp_path / "cache",))
    w = build(AFFRIC)
    assert w.grid.shape == (16, 16) and w.board.now("elevation").max() > 500 and title(w.settings) == "Glen Affric, 4 × 4 km, 250 m cells"
    monkeypatch.setattr(cuts, "_cut", lambda *a: pytest.fail("cut twice"))
    how = dict(mode="replace", amount={"cover": 50}, mix=[dict(what="pine", share=1, ages=[60, 200]), dict(what="oak", share=1, ages=[60, 60])])
    e = w.paint(Paint.from_dict(dict(time=0, area={"shape": "all"}, where={"habitats": ["lower_slope", "mid_slope", "upper_slope"]}, how=how)))
    assert e["ok"] and e["did"]["planted"]["pine"] > 0 and e["did"]["cannot live on %"]["oak"] > 0
    w.advance(5 * YEAR)
    w.save(tmp_path / "r")
    assert replay(tmp_path / "r")[1]
    kept = cuts.where(AFFRIC["box"], 250, w.settings["versions"]["wold"]).name
    assert [q.name for q in (tmp_path / "cache/ground").iterdir()] == [kept]


@have_raw
def test_a_box_at_1_km_reads_the_british_store():
    w = build(AFFRIC | dict(size=1000, box=[210000, 815000, 230000, 830000]))
    assert w.grid.shape == (15, 20) and np.isfinite(w.board.now("tas")).all()


def test_boxes_that_cannot_be_built():
    for box in ([0, 0, 100_000, 100_000], [0, 0, 500, 5000], [0, 0, 1050, 2000], [0, 0, 1000], "x", [5000, 5000, 0, 0]):
        with pytest.raises(ValueError):
            settle(dict(world="place", size=100, box=box))
    with pytest.raises(ValueError):
        settle(dict(world="place", size=100))
    with pytest.raises(ValueError):
        settle(dict(world="island", box=[0, 0, 5000, 5000]))
    if STORE.exists():
        with pytest.raises(ValueError, match="no land"):
            build(dict(world="place", size=100, box=[10000, 10000, 12000, 12000]))


def test_names_and_grid_references():
    named = [("Loch Affric", "", "Inland Water", 1, 5000), ("Glen Affric", "Gleann Afraig", "Valley", 2, 0), ("Affric Hills", "", "Hill Or Mountain Ranges", 3, 0), ("Càrn Eige", "", "Hill Or Mountain", 4, 0)]
    rows = [(places.fold(n), places.fold(alt), n, alt, k, "Highland", x, 5, s) for n, alt, k, x, s in named]
    assert [r["n"] for r in places.find("affric", rows=rows)] == ["Affric Hills", "Loch Affric", "Glen Affric"]
    assert places.find("carn eige", rows=rows)[0]["x"] == 4 and places.find("gleann", rows=rows)[0]["n"] == "Glen Affric"
    assert places.find("zzz", rows=rows) == [] and places.find("", rows=rows) == []
    assert places.grid_ref("NH22") == (225000, 825000, 10000) and places.grid_ref("nh 215 228") == (221550, 822850, 100)
    assert places.grid_ref("221500 822800")[:2] == (221500, 822800) and places.grid_ref("NH 2") is None and places.grid_ref("Ayr") is None


def test_two_programs_may_cut_the_same_ground_at_once(tmp_path, monkeypatch):
    import importlib

    def make(out):
        (out / "open").mkdir(parents=True)
        (out / "open/manifest.json").write_text("{}")

    out = cuts.where((0, 0, 1000, 1000), 100, "abc", tmp_path)

    def cut(grid, split, part, *a, **k):
        make(part), make(out)  # the other one is done first

    monkeypatch.setattr(importlib.import_module("wold.cut"), "cut", cut)
    assert cuts.ground((0, 0, 1000, 1000), 100, "abc", tmp_path) == out
    assert [p.name for p in out.parent.iterdir()] == [out.name]
