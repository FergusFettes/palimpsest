import dataclasses

import pytest

from palimpsest.profiles.wolf import told, wolf, year


def test_every_number_and_part_of_the_wolves_is_told():
    page, out = told(), wolf()
    assert sorted(n["name"] for p in out["parts"] for n in p["numbers"]) == sorted(page["rule"])
    assert sum(out["kinds"].values()) == len(page["rule"])
    for p in out["parts"]:
        assert p["real"] and p["ours"] and p["life"] and p["text"]
        assert not set("{}|") & set("".join(p[k] for k in ("real", "ours", "fault", "life", "text", "faults", "math")))
        for c in p["charts"]:
            assert all(len(line["y"]) == len(c["x"]) for line in c["lines"])
    assert "switched off" in out["flag"]


def test_a_fed_pack_is_the_same_from_year_to_year():
    from types import SimpleNamespace

    w = SimpleNamespace(**{k: r["value"] for k, r in told()["rule"].items()})
    y = year(w, told()["pup_eats"])
    assert y["all"][0] - y["old"][0] == pytest.approx(w.litter)
    assert (y["all"][7] - y["old"][7]) == pytest.approx(w.litter * w.lives ** (1 / 12) * w.pups_live)  # the first of December


def test_the_copied_numbers_are_those_of_wights():
    wolves = pytest.importorskip("wights.wolves", reason="the wights we run has no wolves yet")
    page = told()
    has = {f.name: f.default for f in dataclasses.fields(wolves.Ways)} | {k: getattr(wolves, k) for k in ("OLD_AT", "FAT", "WORST", "FOUND")}
    assert {k: r["value"] for k, r in page["rule"].items()} == has
    assert (page["few"], page["most"], page["pup_eats"]) == (wolves.FEW, wolves.MANY, wolves.PUP_EATS.tolist())
