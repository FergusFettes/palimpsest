"""wights' wolves let loose on our deer."""

import pytest
from have import needs_records

from palimpsest.build import build, load, replay
from palimpsest.commands import Experiment
from palimpsest.parts import YEAR

ISLAND = dict(world="island", size=32, precision="float32", deer=60)


def deer(w):
    return next(p for p in w.parts if p.name == "deer")


def go(w, knob, n):
    return w.experiment(Experiment(w.t, "deer", knob, n))


def test_a_small_island_holds_one_pack_that_lives_on_all_of_it():
    w = build(ISLAND)
    d = deer(w)
    assert d.packs == 1 and "wolves" not in d.counts()
    assert not go(w, "wolves", 2)["ok"] and go(w, "wolves", 1)["ok"]
    assert d.wolves.share == pytest.approx(1) and d.wolves.closed
    assert d.wolves.ways.ground == pytest.approx(d.herd.land.walkable.sum() * w.grid.cell_ha / 100)
    assert d.counts() | {"wolves": 4, "packs": 1, "killed": 0} == d.counts() | {"wolves": 4, "packs": 1}
    go(w, "wolves", 1)
    assert len(d.wolves.packs) == 1  # its ground is taken


def test_wolves_take_deer_are_told_and_die_out_when_there_are_none():
    w, alone = build(ISLAND), build(ISLAND)
    go(w, "wolves", 1)
    d = deer(w)
    d.filming = True
    w.advance(YEAR)
    alone.advance(YEAR)
    seen = d.counts()
    assert seen["killed"] > 0 and seen["deaths"] >= seen["killed"] and d.herd.n < deer(alone).herd.n
    who = next(k for k, v in d.ended.items() if v[1] == -1)
    assert d.why(who, w.t - 1)["ended"]["cause"] == "wolves"
    go(w, "take", 1)
    w.advance(9 * YEAR)
    assert d.herd.n == 0 and d.counts()["wolves"] == 0


def test_a_saved_pack_goes_on_and_a_run_with_wolves_replays(tmp_path):
    a = build(ISLAND | {"wolves": "few"})
    a.advance(YEAR)
    go(a, "wolves", 1)
    a.advance(2 * YEAR + 5)
    a.save(tmp_path / "a")
    b = load(tmp_path / "a")
    assert deer(b).ways == "few" and deer(b).wolves.packs == deer(a).wolves.packs
    for w in (a, b):
        w.advance(4 * YEAR)
    assert b.digest() == a.digest() and deer(a).herd.n
    a.save(tmp_path / "b")
    assert replay(tmp_path / "b")[1]


def test_the_ends_are_named_and_no_others():
    with pytest.raises(ValueError, match="wolves must be"):
        build(ISLAND | {"wolves": "lots"})


@needs_records
def test_the_page_is_told_of_each_pack_and_each_year_of_wolves():
    """Expect where a pack's ground lies and how many are in it, a year a packet while there are wolves, and that year's wolves and kills beside the weather."""
    import json
    import zlib

    from palimpsest.session import Live

    s = Live(dict(world="place", box=[480_000, 418_000, 490_000, 428_000], size=250, precision="float32", deer=200))

    def head():
        b = zlib.decompress(s.packet(len(s.packets) - 1))
        return json.loads(b[4 : 4 + int.from_bytes(b[:4], "little")])

    assert s.act("experiment", dict(part="deer", knob="wolves", value=1))["wolves"] == 4
    (x, y, grown, pups), = head()["deer"]["grounds"]
    assert 0 < x < 10_000 and 0 < y < 10_000 and (grown, pups) == (4, 0)
    s.packet(len(s.packets))
    h = head()
    assert h["times"] == [YEAR] and h["felt"]["wolves"] == [h["deer"]["wolves"]] and h["felt"]["killed"] == [h["deer"]["killed"]] and h["deer"]["killed"] > 0
