"""One storm sent by hand."""

import numpy as np
import pytest

from palimpsest.build import build, load, replay
from palimpsest.commands import Blow
from palimpsest.models.ground import FINE
from palimpsest.parts import YEAR
from palimpsest.session import Live

ISLAND = dict(world="island", size=32)


def trees(w):
    return next(p for p in w.parts if p.name == "trees")


def send(w, gust):
    return w.blow(Blow.from_dict(dict(time=w.t, how={"gust": gust})))


def test_a_storm_fells_by_the_gust_and_is_replayed(tmp_path):
    """Expect nothing from still air, more from a harder gust, trees under 5 m to stand, and the same again from the log.
    Not the tallest hit hardest: weald's are stout, and slender ones of 15 to 20 m fall first."""
    w = build(ISLAND)
    w.advance(60 * YEAR)
    w.save(tmp_path / "grown")

    def blow(gust):
        w = load(tmp_path / "grown")
        t = trees(w)
        died, stems = t.ledger["died"].sum(), np.asarray(t.trees["n"]).sum()
        did = send(w, gust)["did"]
        assert np.asarray(t.trees["n"]).sum() == stems - did["stems felled"] == stems - (t.ledger["died"].sum() - died)
        return w, did

    still, mild, hard = blow(0)[1], blow(35)[1], blow(50)[1]
    assert still["stems felled"] == 0 and 0 < mild["basal area felled %"] < hard["basal area felled %"]
    part = {b["above"]: b["fell"] / b["stood"] for b in hard["by height"] if b["stood"]}
    assert part[0] == 0 and max(part.values()) > 0.1

    w, _ = blow(50)
    w.advance(65 * YEAR)
    w.save(tmp_path / "after")
    assert load(tmp_path / "after").digest() == w.digest() and replay(tmp_path / "after")[1]


def test_a_world_without_a_storm_keeps_no_trace_of_one():
    """Runs saved before there were storms must still load to the state they were saved from."""
    w = build(ISLAND)
    w.advance(20 * YEAR)
    assert not any("storm" in k for k in trees(w).state())


def test_a_storm_is_an_experiment():
    r = send(build(ISLAND | {"scientific": True}), 40)
    assert not r["ok"] and "scientific" in r["reason"]
    assert not Live(ISLAND | {"scientific": True}).head()[0]["can_blow"]
    with pytest.raises(ValueError, match="gust must be between"):
        Blow.from_dict(dict(time=0, how={"gust": 99}))


def test_the_page_gets_what_fell():
    s = Live(ISLAND)
    s.packet(1)
    s.world.advance(50 * YEAR)
    assert s.head()[0]["can_blow"] and "blown" in [m["key"] for m in s.head()[0]["layers"]]
    r = s.act("blow", {"how": {"gust": 55}})
    assert r["ok"] and trees(s.world).pixels()["blown"].max() > 0


@pytest.mark.skipif(not FINE.exists(), reason="no fine wold stores on this machine")
def test_a_storm_on_real_ground_gives_numbers():
    """The Lakes have slivers of habitat smaller than a tree, which the island has not."""
    w = build(dict(world="lakes_fine", size=250, precision="float32"))
    w.advance(40 * YEAR)
    assert send(w, 50)["did"]["stems felled"] > 0
    w.advance(45 * YEAR)
    assert all(np.isfinite(np.asarray(v)).all() for v in trees(w).trees.values())
