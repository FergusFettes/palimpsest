"""The same promises with weald and wold underneath, at the smallest sizes."""

import json
from importlib.metadata import version

import numpy as np
import pytest

from palimpsest import Command, Experiment
from palimpsest.build import build, load, replay, settle
from palimpsest.models.ground import FINE, STORE, corner
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, model="light")
MIDDLE = (3840.0, 3840.0)
have_store = pytest.mark.skipif(not STORE.exists(), reason="no wold store on this machine")


@pytest.fixture(scope="module")
def lived(tmp_path_factory):
    """An island run with a policy, a player's commands and a climate change, saved at year 58 and month 4."""
    w = build(ISLAND)
    w.join("bot", MIDDLE, policy="clearer", sight=1500.0)
    w.join("ann")
    w.advance(45 * YEAR)
    w.submit(Command("ann", w.t, "plant", MIDDLE, 400.0, "oak"))
    w.advance(52 * YEAR + 5)
    w.submit(Command("ann", w.t, "clear", (3000.0, 3000.0), 500.0))
    w.experiment(Experiment(w.t, "ground", "t_sea", 8.0))
    w.advance(58 * YEAR + 4)
    path = w.save(tmp_path_factory.mktemp("run"))
    return w, path


def test_weald_grows_through_the_loop_as_it_does_alone():
    from weald.core.model import RAW
    from weald.run import recipe
    from weald.run.runner import make

    from palimpsest.models.trees import REACH, BoardGround, grown_by

    w = build(ISLAND)
    w.advance(20 * YEAR)
    ground, trees = w.parts[:2]
    alone = make(recipe.load("forclim-like"), BoardGround(w.grid, ground.classes, {k: w.board.now(k) for k in trees.reads}, pet_form="thornthwaite"),
                 chunk=10, observe="stand", seed_rain=0.02, dispersal="two_dt", support_m=REACH, wet_rule="weald", **grown_by("light", "today", "thornthwaite"))
    state, raw, _ = alone.run(range(20), seed=1)
    assert all(np.array_equal(state[k], trees.trees[k]) for k in state)
    assert raw[-1][..., RAW.index("stems")].sum() > 0


def test_clearing_and_planting_do_what_the_log_says(lived):
    w, _ = lived
    mine = [e for e in w.log if e.get("actor") == "ann"]
    assert [e["ok"] for e in mine] == [True, True]
    assert mine[0]["did"]["stems planted"] > 0 and 0 < mine[0]["cost"] <= 2 * mine[0]["area_ha"] and mine[1]["did"]["stems felled"] > 0
    assert any(e.get("actor") == "bot" and e["kind"] == "clear" and e["ok"] for e in w.log)


def test_every_stem_is_in_the_ledger(lived):
    trees = lived[0].parts[1]
    book = trees.ledger
    assert all(v.sum() > 0 for v in book.values())
    standing = np.asarray(trees.trees["n"]).sum((0, 1, 2, 4))
    assert np.array_equal(standing, book["recruited"] + book["planted"] - book["died"] - book["felled"])


def test_a_full_clear_also_resets_slow_growth_and_a_partial_one_takes_its_share():
    w = build(ISLAND)
    w.join("ann")
    w.advance(25 * YEAR)
    trees = w.parts[1]
    cell = tuple(int(v // w.grid.cell_m) for v in MIDDLE)
    trees.trees = trees.trees | {"slow": trees.trees["slow"] + 2.0}
    assert np.asarray(trees.trees["n"])[cell].any()
    before = np.asarray(trees.trees["n"]).sum((2, 3, 4))
    r = w.submit(Command("ann", w.t, "clear", MIDDLE, 700.0))
    share = w.grid.share(MIDDLE, 700.0) * w.grid.land
    left = np.asarray(trees.trees["n"]).sum((2, 3, 4))
    assert not np.asarray(trees.trees["slow"])[cell].any() and left[cell] == 0
    assert np.array_equal(left[share == 0], before[share == 0])
    assert r["did"]["stems felled"] == pytest.approx((before * share).sum(), rel=0.02)
    assert r["area_ha"] == pytest.approx(share.sum() * w.grid.cell_ha)


def test_replay_ends_in_the_same_bits(lived):
    w, path = lived
    again, same = replay(path)
    assert same and again.log == w.log


def test_light_trees_saved_before_the_mean_classes_are_the_shared_ones(tmp_path):
    w = build(ISLAND | {"model": "shared"})
    w.advance(10 * YEAR)
    meta = json.loads((w.save(tmp_path) / "run.json").read_text())
    del meta["settings"]["model"]
    for model in ({"model": "light"}, {}):
        (tmp_path / "run.json").write_text(json.dumps(meta | {"format": 2, "settings": meta["settings"] | model}))
        again = load(tmp_path)
        assert again.settings["model"] == "shared" and again.digest() == w.digest() and replay(tmp_path)[1]
    again.advance(12 * YEAR)


def test_load_and_go_on(lived):
    w, path = lived
    back = load(path)
    for x in (w, back):
        x.advance(75 * YEAR)
    assert back.digest() == w.digest()


def test_settings_carry_the_model_commits(lived):
    v = json.loads((lived[1] / "run.json").read_text())["settings"]["versions"]
    assert len(v["weald"]) == 40 and v["wold"] == version("wold-ground")  # git by its commit, PyPI by its version
    with pytest.raises(ValueError):
        settle({"size": 33})


def test_a_failed_git_call_is_recorded_as_unknown(monkeypatch):
    from palimpsest import build as b

    assert b.VERSIONS["palimpsest"] != b.UNKNOWN and len(b.VERSIONS["palimpsest_source"]) == 64
    assert b.differences(b.VERSIONS) == []
    monkeypatch.setattr(b.shutil, "which", lambda _: None)
    lost = b._versions()
    assert lost["palimpsest"] == b.UNKNOWN and lost["palimpsest_source"] == b.VERSIONS["palimpsest_source"]
    assert any(d.startswith("palimpsest:") for d in b.differences(lost))


def test_git_never_forks(monkeypatch):
    import subprocess

    from palimpsest import build as b

    def no(*a, **k):
        raise AssertionError("forked")

    monkeypatch.setattr(subprocess, "_fork_exec", no)
    assert b._git("rev-parse", "HEAD")


def test_grid_squares():
    assert corner("SE82") == (480000, 420000) and corner("tq 38") == (530000, 180000) and corner("SV91") == (90000, 10000)
    assert corner("HP61") == (460000, 1210000) and corner("NN17") == (210000, 770000)
    for bad in ("SE8", "S182", "IE82", "SE8263", "", "SE\u0668\u0662"):
        with pytest.raises(ValueError):
            corner(bad)


@have_store
def test_a_square_of_britain_grows_and_names_what_it_filled_in():
    w = build(dict(world="britain", size=10))
    assert w.settings["square"] == "SE82" and len(w.settings["versions"]["ground_store"]) == 64
    w.advance(40 * YEAR)
    assert w.board.now("cover")[w.grid.land].mean() > 0.05
    text = " ".join(n["text"] for n in w.parts[0].notes())
    for k in ("soil_maturity", "gdd55", "flood_days", "wetness[class]", "Met Office"):
        assert k in text
    assert w.experiment(Experiment(w.t, "ground", "wetter", 1.2))["ok"]


@have_store
def test_a_warmer_run_is_refused_while_drought_is_worked_on_the_maps_own_evaporation():
    w = build(dict(world="britain", size=10))
    said = w.experiment(Experiment(w.t, "ground", "warmer", 2.0))
    assert not said["ok"] and "evaporation" in said["reason"] and w.parts[0].values["warmer"] == 0
    assert w.experiment(Experiment(w.t, "ground", "warmer", 0.0))["ok"]
    with pytest.raises(ValueError, match="evaporation"):
        build(dict(world="britain", size=10, climate={"warmer": 1.0}))
    assert build(dict(world="britain", size=10, rules="before", climate={"warmer": 1.0})).parts[0].values["warmer"] == 1


@have_store
def test_squares_that_cannot_be_opened_say_why():
    for s, why in (({"square": "TA99"}, "sea"), ({"square": "HP61", "size": 40}, "edge"), ({"square": "ZZ99"}, "edge")):
        with pytest.raises(ValueError, match=why):
            build(dict(world="britain", size=10) | s)
    with pytest.raises(ValueError, match="SE82"):
        settle({"world": "humber", "size": 10})


@have_store
def test_a_gap_on_land_is_filled_and_reported():
    from palimpsest.models.ground import WoldGround

    g = WoldGround.square("TF33")
    assert g.gaps == {"base_status[class]": 1} and "was missing and filled in 1." in " ".join(n["text"] for n in g.notes())
    assert all(np.isfinite(v).all() for v in g.fields().values())


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_fine_square_opens_clears_a_gap_and_says_what_it_lacks():
    w = build(dict(world="humber_fine", size=250))
    assert w.grid.shape == (40, 40) and w.grid.cell_m == 250
    text = " ".join(n["text"] for n in w.parts[0].notes())
    assert "59 of 1,452 land cells have no geology" in text and "filled in 48" in text and "no detail below 1 km" in text
    w.join("ann")
    w.advance(15 * YEAR)
    cover = w.board.now("cover")
    y, x = np.unravel_index(np.argmax(cover), cover.shape)
    r = w.submit(Command("ann", w.t, "clear", ((x + 0.5) * 250.0, (y + 0.5) * 250.0), 300.0))
    assert r["ok"] and cover[y, x] > 0 and w.board.now("cover")[y, x] == 0


def test_32_bit_is_for_viewing_and_still_replays(tmp_path):
    with pytest.raises(ValueError, match="scientific"):
        settle({"scientific": True, "precision": "float32"})
    w = build(ISLAND | {"precision": "float32"})
    w.join("ann")
    w.advance(17 * YEAR)
    w.submit(Command("ann", w.t, "clear", MIDDLE, 500.0))
    w.submit(Command("ann", w.t, "plant", MIDDLE, 500.0, "oak"))
    w.advance(22 * YEAR)
    trees = w.parts[1]
    assert trees.trees["n"].dtype == np.float32
    standing = np.asarray(trees.trees["n"]).sum((0, 1, 2, 4), dtype=float)
    book = trees.ledger
    assert np.array_equal(standing, book["recruited"] + book["planted"] - book["died"] - book["felled"])
    w.save(tmp_path / "a")
    assert "for trying things" in str(trees.notes()) and replay(tmp_path / "a")[1]
    back = load(tmp_path / "a")
    for x in (w, back):
        x.submit(Command("ann", x.t, "clear", MIDDLE, 900.0))
        x.advance(27 * YEAR)
    assert back.digest() == w.digest() and back.log == w.log


@pytest.mark.parametrize("precision", ["float64", "float32"])
def test_many_edits_in_one_year_all_go_through(precision):
    """Each edit has its own 32-bit draw seed, half of them above 2**31."""
    w = build(ISLAND | {"precision": precision})
    w.join("ann")
    w.advance(5 * YEAR)
    for i in range(12):
        assert w.submit(Command("ann", w.t, "clear", (2500.0 + 200 * i, 3840.0), 150.0))["ok"]


@pytest.mark.parametrize("world, size, model", [
    ("island", 32, "light"), ("island", 32, "full"),
    *(pytest.param(w, n, "light", marks=have_store) for w, n in (("britain", 10), ("britain", 40))),
    *(pytest.param(w, n, "light", marks=pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine"))
      for w in ("humber_fine", "lakes_fine") for n in (250, 100)),
])
def test_every_world_can_be_cleared_and_planted_in_32_bit(world, size, model):
    w = build(dict(world=world, size=size, model=model, precision="float32"))
    w.join("ann")
    w.advance(5 * YEAR)
    trees = w.parts[1]
    y, x = np.unravel_index(np.argmax(w.board.now("stems")), w.grid.shape)
    at = ((x + 0.5) * w.grid.cell_m, (y + 0.5) * w.grid.cell_m)
    for _ in range(3):
        cut = w.submit(Command("ann", w.t, "clear", at, 150.0))
        put = w.submit(Command("ann", w.t, "plant", at, 150.0, "birch"))
        assert cut["ok"] and put["ok"] and cut["did"]["stems felled"] > 0 and put["did"]["stems planted"] > 0
    w.advance(10 * YEAR)
    book = trees.ledger
    standing = np.asarray(trees.trees["n"]).sum((0, 1, 2, 4), dtype=float)
    assert np.array_equal(standing, book["recruited"] + book["planted"] - book["died"] - book["felled"])
