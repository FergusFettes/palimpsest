import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
from national_arm import arm, by_the_year, keys_read, one_year_deaths  # noqa: E402

DRIVER = 'years = arm.get("years", 20)\nx = arm["far"]\nif "deer" in arm and "sweet" not in arm: pass\nn = arm.get(\'label\')\n'


def test_the_driver_tells_its_own_keys():
    assert keys_read(DRIVER) == {"years", "far", "deer", "sweet", "label"}


def test_choices_and_a_runs_own_keys_join():
    assert arm(DRIVER, {"far": "logsech"}, {"label": "a", "years": 5}, {"deer": 4}) == {"far": "logsech", "label": "a", "years": 5, "deer": 4}


@pytest.mark.parametrize("choices, own, change, said", [
    ({"fra": 1}, {}, {}, "does not read"),
    ({"far": 1}, {}, {"dear": 2}, "does not read"),
    ({"far": 1}, {"far": 2}, {}, "are choices"),
    ({"years": 9}, {}, {}, "says for itself"),
])
def test_a_wrong_key_is_refused(choices, own, change, said):
    with pytest.raises(SystemExit, match=said):
        arm(DRIVER, choices, own, change)


def test_one_key_of_the_model_block_changes_alone():
    got = arm(DRIVER + 'arm.get("model")', {"model": {"a": 1, "b": 2}}, {}, {"model": {"b": 3}})
    assert got["model"] == {"a": 1, "b": 3}


def test_a_run_reads_frost_on_twenty_years_unless_it_names_its_climate():
    assert by_the_year({"seed": 1})["model"] == {"climate": "yearly"}
    kept = by_the_year({"model": {"climate": "average", "slots": 8}})["model"]
    assert kept == {"climate": "average", "slots": 8}


def test_single_trees_die_by_ten_years_growth_and_classes_are_flagged():
    model = {"mortality": ["background_max_age", "growth_table"]}
    single = by_the_year({"rep": "individuals", "model": model})
    assert single["model"]["growth_mean"] == 10 and not one_year_deaths(single)
    classes = by_the_year({"model": model})
    assert "growth_mean" not in classes["model"] and one_year_deaths(classes)
    assert not one_year_deaths(by_the_year({"seed": 1}))
    assert one_year_deaths(by_the_year({"rep": "individuals", "model": model | {"growth_mean": 0}}))
