import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
from national_arm import (
    BOGS,
    arm,
    by_the_year,
    keys_read,
    named_end,
    one_year_deaths,
    with_bogs,
)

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


def test_deaths_by_slow_growth_are_read_on_ten_years():
    model = {"mortality": ["background_max_age", "growth_table"]}
    for form in ({"rep": "individuals"}, {}):
        new = by_the_year(form | {"model": model})
        assert new["model"]["growth_mean"] == 10 and not one_year_deaths(new)
        assert one_year_deaths(by_the_year(form | {"model": model | {"growth_mean": 0}}))
    assert "growth_mean" not in by_the_year({"seed": 1})["model"]


def test_each_word_for_bogs_names_its_own_file_and_a_choices_file_that_disagrees_is_refused():
    assert with_bogs({}, {}, "usual")["run"] != with_bogs({}, {}, "working")["run"]
    assert with_bogs({"run": BOGS["usual"]}, {"N": 25}, "usual") == {"N": 25, "run": BOGS["usual"]}
    for choices, change, word in (({"run": BOGS["working"]}, {}, "usual"), ({}, {"run": BOGS["usual"]}, "working"), ({}, {}, "")):
        with pytest.raises(SystemExit):
            with_bogs(choices, change, word)


def test_the_drought_line_is_refused_without_a_named_end():
    named_end({"model": {"drought_form": "line", "drought_end": "hard"}})
    named_end({"model": {}})
    with pytest.raises(SystemExit):
        named_end({"model": {"drought_form": "line"}})


def test_the_candidates_name_neither_bogs_nor_a_drought_end():
    for f in (Path(__file__).parents[1] / "tools" / "choices").glob("*.json"):
        a = json.loads(f.read_text())
        assert "run" not in a and "drought_end" not in a["model"], f.name


def test_the_drought_end_goes_beside_a_change_of_the_model_not_in_its_place(tmp_path):
    (tmp_path / "d.py").write_text('arm["model"], arm.get("run"), arm.get("label")')
    (tmp_path / "c.json").write_text('{"model": {"drought_form": "line"}}')
    tool = Path(__file__).parents[1] / "tools" / "national_arm.py"
    def say(*more):
        return subprocess.run([sys.executable, tool, tmp_path / "d.py", tmp_path / "c.json", '{"label": "x"}', '{"model": {"k": 1}}', *more], capture_output=True, text=True)
    out = say("--drought=hard", "--bogs=usual")
    assert out.returncode == 0, out.stderr
    m = json.loads(out.stdout)
    assert m["model"]["drought_end"] == "hard" and m["model"]["k"] == 1 and m["run"] == BOGS["usual"]
    assert say("--drought=", "--bogs=usual").returncode and say("--drought=hard", "--bogs=").returncode


def test_the_bogs_follow_the_ground_the_inputs_lie_on():
    from national_arm import with_bogs

    assert with_bogs({"inputs": "peat-nation-68f4a91/in-sea-open.npz"}, {}, "working")["run"] == "bogs-in-parts-68f4a91/sixteenth-warmth.npz"
    assert with_bogs({"inputs": "peat-nation-68f4a91-before/in-sea-open.npz"}, {}, "usual")["run"] == "peat-nation-68f4a91-before/nation-washes-3.0-lakes.npz"
    with pytest.raises(SystemExit):
        with_bogs({"inputs": "peat-nation-68f4a91-before/in-sea-open.npz", "run": "bogs-in-parts-68f4a91/sixteenth-warmth.npz"}, {}, "working")
