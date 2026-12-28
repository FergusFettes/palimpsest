import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from winnow.forest_memory.experiment import branch, grow  # noqa: E402


def test_agenda_protects_two_places():
    agenda = (ROOT / "winnow/README.md").read_text()
    rows = agenda.split("| State |\n")[1].split("\n\n")[0].splitlines()[1:]
    assert rows
    assert sum(row.endswith("| Open |") for row in rows) <= 2
    for row in rows:
        name, decision, stop, state = map(str.strip, row.strip("|").split("|"))
        assert name and decision and date.fromisoformat(stop) and state in {"Open", "Closed"}


def test_reconstructions_keep_crowns_and_leave_reference_untouched():
    original = grow(1)
    crowns = original.crown_m2().copy()
    rows = [branch(original, 1, 101, lift, remove, (0, 1))
            for remove in (False, True) for lift in ("intact", "short")]
    json.dumps(rows, allow_nan=False)
    np.testing.assert_array_equal(crowns, original.crown_m2())
    for intact, short in (rows[:2], rows[2:]):
        assert intact["opening_relative_error"] < 1e-10
        assert short["opening_relative_error"] < 0.03
        assert [v["year"] for v in short["observations"]] == [0, 1]
        assert short["observations"][0]["stems_ha"] != intact["observations"][0]["stems_ha"]
    assert rows[2]["observations"][0]["cover_pct"] < rows[0]["observations"][0]["cover_pct"]
