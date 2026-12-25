"""The page of a run: what it says follows from what the run was given."""

import json

import numpy as np
import pytest

from palimpsest.history import FOLDER, History, Writer
from palimpsest.making import WHAT, beside, main, shores, told

EDGES = {"taxa": ["birch", "beech", "holly"], "south_east_bp": [[12700.0, 12700.0], [3567.0, 4228.0], [8750.0, -1e9]], "said": {"birch south": "before 12,700", "beech south": "18 cores", "beech east": "2 cores, under 4: today's date kept"}}
ARM = {"start": 11700, "years": 11700, "seed": 3, "every": 6, "split": 4, "N": 25, "water_steps": 1, "seed_rain": 0.0, "mapground": {"held": 2}, "model": {"mortality": ["background_max_age"]}}


@pytest.fixture
def run(tmp_path):
    land = np.ones((2, 30, 60), bool)
    land[:, :, 55:] = land[:, 25:] = False  # sea to the east and the south
    with Writer(tmp_path / FOLDER / "a.npz", years_bp=[11600, 100], land=land, west=0, north=250_000, cell_m=10_000, title="A run, still running", credit="made up", faults="One fault. Another, 0.73 of it.") as w:
        for k, t in enumerate(EDGES["taxa"]):
            w.layer(np.full((2, 25 * 55), k, "u1"), key=f"crown_{t}", label=t.capitalize(), lo=0, step=100.0, unit="m²/ha", max=25500, ramp="green")
    return History(tmp_path / FOLDER / "a.npz")


def test_seed_falls_on_the_marked_shores_alone(run):
    s = np.array(shores(run)).reshape(25, 55)  # rows of 10 km from 250 km north, columns from 0 east
    assert (s[24] % 2 == 1).all() and (s[:4] % 2 == 0).all()  # the south coast, none north of 200 km
    assert (s[:, 54] >= 2).all() and (s[:24, :54] == 0).all()
    assert s[24, 54] == 3


def test_the_trees_are_told_in_the_order_they_are_let_in(run):
    d = told(run, dict(arm=ARM, edges=EDGES, far=None, weald="abc"))
    assert [r["name"] for r in d["seed"]["rows"]] == ["birch", "holly", "beech"]
    holly, beech = d["seed"]["rows"][1:]
    assert holly["dates"] == [8750, None] and beech["cover"] == [1.0, 1.0]
    assert beech["cores"] == ["18 lake and bog cores", "Older date kept: too few cores facing this shore"]
    assert d["running"] and d["faults"] == ["One fault.", "Another, 0.73 of it."] and (d["draw"], d["end"]) == (3, 0)


def test_what_is_said_follows_the_settings(run):
    say = lambda **m: told(run, dict(arm=ARM | m, edges=EDGES))  # noqa: E731
    by = lambda rows: {r["title"]: r["text"] for r in rows}  # noqa: E731
    plain, full = say(), say(far="logsech", far_q="middle", rep="individuals", mapground={"storms": 1}, model={"disturbance": "storm+reset", "reset_besides_wind": 1200, "ground_layer": "simple"})
    assert by(plain["spread"])["Beyond 12 km"].startswith("Nothing") and "middle" in by(full["spread"])["Beyond 12 km"]
    assert by(plain["ground"])["Storms"] == "None." and "300 years" in by(plain["trees"])["Clearings"] and "1,200" in by(full["trees"])["Clearings"]
    assert "Undergrowth" in plain["without"] and "Undergrowth" not in full["without"]
    assert "Single trees" in by(full["trees"]) and "Trees in classes" in by(plain["trees"])


def test_a_run_whose_settings_were_not_kept_is_told_from_its_file(run, tmp_path):
    assert beside(tmp_path, "a") is None
    d = told(run, None)
    assert not d["made"] and "settings" not in d and d["pictures"] == 2


def test_settings_are_kept_beside_the_run(run, tmp_path, monkeypatch):
    for n, v in (("arm", ARM), ("edges", EDGES)):
        (tmp_path / f"{n}.json").write_text(json.dumps(v))
    monkeypatch.setattr("sys.argv", ["making", "a", "--arm", str(tmp_path / "arm.json"), "--edges", str(tmp_path / "edges.json"), "--took", "60", "--to", str(tmp_path / FOLDER)])
    main()
    made = beside(tmp_path, "a")
    assert made["arm"] == ARM and made["took_s"] == 60
    rows = told(run, made)["settings"]
    assert len(rows) == len(ARM) and all(r["what"] for r in rows) and all(WHAT.values())


def test_what_went_wrong_is_told_in_place_of_what_was_asked(run):
    d = told(run, dict(arm=ARM, edges=EDGES, but={"Bogs": "None, by mistake."}))
    assert [(r["title"], r["text"], r["guess"]) for r in d["ground"] if r["wrong"]] == [("Bogs", "None, by mistake.", False)]
    with pytest.raises(ValueError, match="Bog"):
        told(run, dict(arm=ARM, edges=EDGES, but={"Bog": "a heading that is not there"}))
