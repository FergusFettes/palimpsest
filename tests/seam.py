"""What we take from weald, wold and wights: names, units, shapes, and one small world of all three. Not part of the suite:
`tools/seam.sh` runs it against the three as they stand beside this repo, before a pin moves."""

import inspect

import numpy as np
import pytest

from palimpsest.build import build, load, replay
from palimpsest.models.cuts import RAW as FILES
from palimpsest.models.ground import STORE
from palimpsest.parts import YEAR

have = pytest.mark.skipif(not (STORE.exists() and (FILES[0] / "terraclimate").exists()), reason="no wold store or weather records on this machine")

SENT = {  # what we hand weald: its unit, and its axes beyond year, row and column
    "tas": ("degC", "month"), "pr": ("mm", "month"), "pet": ("mm", "month"), "gdd55": ("degC d", ""), "aet_pet_tm": ("0-1", "class"),
    "wetness[class]": ("0-1", "class"), "moisture": ("0-1", ""), "water_depth": ("m", "class, month"), "site_fraction": ("0-1", "class"),
    "gust": ("m/s", "class"), "gust_50": ("m/s", "class"), "seed_in": ("seeds/m2/yr", "taxon"),
}  # fmt: skip


def test_weald_reads_our_fields_in_the_units_we_send():
    from weald.ground.contract import FIELDS

    assert {k: (FIELDS[k][0], FIELDS[k][2]) for k in SENT} == SENT


def test_weald_keeps_the_calls_we_make():
    from weald.core.model import RAW, Model
    from weald.processes import rates, water
    from weald.run.runner import Runner

    assert {"stems", "ba", "hmax", "ca", "recruits", "deaths", "felled"} <= set(RAW)
    takes = {"run": ("years", "seed", "state"), "burn": ("state", "burned", "intensity", "seed"), "blow": ("state", "gust", "seed"), "clear": ("state", "area", "seed", "year"),
             "plant": ("state",), "export": (), "forcing": ("years",), "init_state": ()}  # fmt: skip
    for name, args in takes.items():
        assert set(args) <= set(inspect.signature(getattr(Runner, name)).parameters), name
    # inside weald, until it offers these in the open
    assert all(hasattr(Model, k) for k in ("_elements", "_env", "_slope", "live", "observe")) and hasattr(rates, "_grow_np") and hasattr(water, "TM_DTT")


def test_wold_and_wights_keep_their_names():
    """Ours come from the store that was cut; wold's engine refuses it at the start if they differ from its own."""
    from wights.standin import GROUNDS, KINDS
    from wold import habitat

    assert KINDS == ("green", "dead", "heather", "browse") and GROUNDS == ("grassland", "heath", "wet", "wood")
    assert habitat.NAMES == ["water", "riverbank", "floodplain", "valley_floor", "lower_slope", "mid_slope", "upper_slope", "steep"]


def test_wights_takes_land_and_food_as_we_give_them():
    from wights import Herd
    from wights.herd import Food, Land

    assert {"size", "shelter", "walkable", "wet", "water"} <= set(inspect.signature(Land).parameters)
    assert "air" in inspect.signature(Food).parameters and {"land", "stock", "seed"} <= set(inspect.signature(Herd).parameters)


@have
def test_a_small_world_of_all_three(tmp_path):
    """Storms, fires and deer on real ground. Expect sane numbers, whole books, and the same bits after a save and in a replay."""
    w = build(dict(world="britain", square="SE82", size=10, precision="float32", water="engine", weather="recorded", disturbance="storm+fire", starts=50.0))
    parts = {p.name: p for p in w.parts}
    t = parts["trees"]
    w.advance(6 * YEAR)
    f = {k: v[0] for k, v in t.ground.forcing(range(0, 1)).items()}
    land = w.grid.land
    assert -15 < f["tas"][land].min() and f["tas"][land].max() < 30 and 200 < f["pr"][land].sum(-1).mean() < 4000
    assert f["aet_pet_tm"].min() >= 0 and f["aet_pet_tm"].max() <= 1.0001 and f["water_depth"].shape[-1] == 12 and f["water_depth"].max() <= 10
    book = t.ledger
    stand = np.asarray(t.trees["n"]).sum((0, 1, 2, 4))
    assert stand.sum() > 0 and np.allclose(stand, book["recruited"] + book["planted"] - book["died"] - book["felled"] - book["burned"])
    if "deer" in parts:
        parts["deer"].turn("release", 40)
    w.save(tmp_path / "three")
    again = load(tmp_path / "three")
    for x in (w, again):
        x.advance(9 * YEAR)
    assert again.digest() == w.digest()
