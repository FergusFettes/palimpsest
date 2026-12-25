import pytest

from palimpsest.profiles import gaps, idle, profile
from palimpsest.profiles import world as deer_of


def numbers(d):
    return {n["name"]: n for p in d["parts"] for r in p["rules"] for n in r["numbers"]}


def test_every_rule_and_number_of_the_deer_is_told():
    assert gaps() == []


@pytest.mark.parametrize("body", ["working", "default"])
def test_what_the_page_calls_switched_off_is_off(body):
    assert idle({"body": body}) == []


def test_the_numbers_are_those_a_world_gives_its_deer():
    from palimpsest.build import build

    deer = build({"size": 32, "deer": 10, "browsing": "scottish", "twig_mix": 0.9}).parts[-1]
    said = numbers(profile("deer", {"browsing": "scottish", "twig_mix": 0.9}))
    for k, v in deer.herd.s._asdict().items():
        if k in said:
            assert said[k]["value"] == v, k
    assert said["twig_mix"]["value"] == 0.9 and said["round_m"]["value"] == deer.food.land.water.round_m and said["grassland"]["value"] == deer.food.p.grassland


def test_a_world_shows_its_own_rules_and_no_others():
    plain, full = profile(), profile("deer", {"browsing": "hainich", "held": 6, "floor": "weald", "body": "default"})
    names = lambda d: [r["title"] for p in d["parts"] for r in p["rules"]]  # noqa: E731
    off = lambda d: [p["key"] for p in d["parts"] if p["off"]]  # noqa: E731
    assert off(plain) == ["trees"] and off(full) == []
    assert "The autumn cull" in names(full) and "The autumn cull" not in names(plain)
    assert "What grows, stood in for" in names(plain) and "What grows, from weald" in names(full)
    assert "yeld_at" in numbers(plain) and "conceive_kg" in numbers(full) and "yeld_at" not in numbers(full)
    for d in (plain, full):
        assert not any(c in r["text"] + r["note"] for p in d["parts"] for r in p["rules"] for c in "{}|")
        assert {c for n in numbers(d).values() for c in n["cite"]} <= d["sources"].keys()


def test_only_deer_that_can_be(tmp_path):
    with pytest.raises(ValueError):
        profile("../deer")
    with pytest.raises(ValueError):
        deer_of({"body": "odd"})


def test_every_box_of_the_drawing_leads_somewhere():
    from palimpsest.profiles import profile

    for s in ({}, {"browsing": "scottish"}):
        p = profile("deer", s)
        there = {x["key"] for x in p["parts"]} | {r["title"] for x in p["parts"] for r in x["rules"]}
        for b in p["boxes"]:
            assert b["to"] in there and b["real"] and b["ours"] and "{" not in b["ours"] + b["fault"], b["key"]
        assert ("leave trees alone" in next(b["ours"] for b in p["boxes"] if b["key"] == "trees")) == (not s)
