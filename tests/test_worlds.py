"""The same promises with weald and wold underneath, at the smallest sizes."""

import json

import numpy as np
import pytest

from palimpsest import Command, Experiment
from palimpsest.build import build, load, replay, settle
from palimpsest.models.ground import STORE, WINDOWS
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, model="light")
MIDDLE = (3840.0, 3840.0)
have_store = pytest.mark.skipif(not (STORE / WINDOWS[10][0]).exists(), reason="no wold store on this machine")


@pytest.fixture(scope="module")
def lived(tmp_path_factory):
    """An island run with a policy, a player's commands and a climate change, saved at year 33 and month 4."""
    w = build(ISLAND)
    w.join("bot", MIDDLE, policy="clearer", sight=1500.0)
    w.join("ann")
    w.advance(20 * YEAR)
    w.submit(Command("ann", w.t, "plant", MIDDLE, 400.0, "oak"))
    w.advance(27 * YEAR + 5)
    w.submit(Command("ann", w.t, "clear", (3000.0, 3000.0), 500.0))
    w.experiment(Experiment(w.t, "ground", "t_sea", 8.0))
    w.advance(33 * YEAR + 4)
    path = w.save(tmp_path_factory.mktemp("run"))
    return w, path


def test_weald_grows_through_the_loop_as_it_does_alone():
    from weald.core.model import RAW
    from weald.run import recipe
    from weald.run.runner import make

    from palimpsest.models.trees import BoardGround

    w = build(ISLAND)
    w.advance(20 * YEAR)
    ground, trees = w.parts
    alone = make(recipe.load("forclim-like"), BoardGround(w.grid, ground.classes, {k: w.board.now(k) for k in trees.reads}),
                 chunk=10, observe="stand", seed_rain=0.02, dispersal="two_dt", support_m=360.0, n_bins=20)
    state, raw, _ = alone.run(range(20), seed=1)
    assert all(np.array_equal(state[k], trees.trees[k]) for k in state)
    assert raw[-1][..., RAW.index("stems")].sum() > 0


def test_clearing_and_planting_do_what_the_log_says(lived):
    w, _ = lived
    mine = [e for e in w.log if e.get("actor") == "ann"]
    assert [e["ok"] for e in mine] == [True, True]
    assert mine[0]["did"]["saplings planted"] > 0 and mine[1]["did"]["stems felled"] > 0
    assert any(e.get("actor") == "bot" and e["kind"] == "clear" and e["ok"] for e in w.log)


def test_replay_ends_in_the_same_bits(lived):
    w, path = lived
    again, same = replay(path)
    assert same and again.log == w.log


def test_load_and_go_on(lived):
    w, path = lived
    back = load(path)
    for x in (w, back):
        x.advance(40 * YEAR)
    assert back.digest() == w.digest()


def test_settings_carry_the_model_commits(lived):
    v = json.loads((lived[1] / "run.json").read_text())["settings"]["versions"]
    assert len(v["weald"]) == len(v["wold"]) == 40
    with pytest.raises(ValueError):
        settle({"size": 33})


@have_store
def test_humber_square_grows_and_names_what_it_filled_in():
    w = build(dict(world="humber", size=10))
    w.advance(40 * YEAR)
    assert w.board.now("cover")[w.grid.land].mean() > 0.05
    text = " ".join(n["text"] for n in w.parts[0].notes())
    for k in ("soil_maturity", "gdd55", "flood_days", "wetness[class]", "Environment Agency"):
        assert k in text
    assert w.experiment(Experiment(w.t, "ground", "warmer", 2.0))["ok"]
