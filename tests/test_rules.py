"""Which of weald's rules grow the trees."""

import pytest

from palimpsest.build import build, load, saved

ISLAND = dict(world="island", size=32, precision="float32")


def grown(w):
    c = w.parts[1].runner.model.cfg
    return dict(crowns=c.crowns, elm=c.crown_elm, hazel=(c.crown_hazel_cm2, dict(c.leaf_crown).get("hazel"), c.young_hazel_l0, c.young_hazel_seed), drought=(c.drought_form, c.drought_end), light=c.growth_budget)


ARRAN = dict(crowns="crowded", elm="own", hazel=(19.0, 16.6, 0.026, 0.05), drought=("line", "hard"), light="light")


def test_a_world_with_no_settings_grows_by_the_rules_arran_does():
    w = build({})
    assert w.settings["rules"] == "today" and grown(w) == ARRAN
    assert "by size class" in (told := w.parts[1].notes()[0]["text"]) and "today's rules" in told
    assert w.parts[1].runner.model.cfg.drought_slopes == "thornthwaite"  # the island's own evaporation


def test_the_old_rules_go_by_one_name_and_a_run_saved_before_keeps_them(tmp_path):
    w = build(ISLAND | {"rules": "before"})
    assert grown(w)["crowns"] == "today" and grown(w)["drought"][0] == "gate" and grown(w)["light"] == "off"
    w.save(tmp_path / "s")
    assert grown(load(tmp_path / "s")) == grown(w)
    assert saved({"settings": {}})["rules"] == "before"
    with pytest.raises(ValueError, match="rules must be"):
        build(ISLAND | {"rules": "older"})
