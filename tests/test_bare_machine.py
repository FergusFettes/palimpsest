"""What a machine without raw maps or weather records gives: the average year, said openly, and a refusal where only a record would do."""

import json

import pytest

from palimpsest.build import settle
from palimpsest.models import cuts, engine  # noqa: F401  engine copies cuts.RAW when first imported, so before any test replaces it
from palimpsest.server import Hub

SQUARE = dict(world="britain", square="SE82", size=10, water="engine")


@pytest.fixture
def bare(tmp_path, monkeypatch):
    monkeypatch.setattr(cuts, "RAW", [tmp_path])
    return tmp_path


def _record(at):
    (at / "terraclimate").mkdir()
    (at / "terraclimate/53.5_-0.8.csv").touch()


def test_weather_is_the_average_year_without_a_record_and_recorded_with_one(bare):
    assert (settle(SQUARE)["weather"], settle(SQUARE)["rain"]) == ("average", "terraclimate")
    _record(bare)
    assert (settle(SQUARE)["weather"], settle(SQUARE)["rain"]) == ("recorded", "haduk")
    assert settle(SQUARE | {"weather": "average"})["weather"] == "average"


@pytest.mark.parametrize("asked", [{"weather": "recorded"}, {"begins": 1975}, {"lived": [1976]}, {"rain": "haduk"}])
def test_what_only_a_record_can_give_is_never_swapped_for_the_average_year(bare, asked):
    """Expect these to stay recorded, so that building the world refuses them by name."""
    assert settle(SQUARE | asked)["weather"] == "recorded"


def test_the_page_is_told_what_this_machine_lacks(bare, tmp_path):
    def menu():
        got = json.loads(Hub(tmp_path / "runs").handle("/menu", {})[0])
        return got["maps"], got["records"]

    assert menu() == (False, False)
    _record(bare)
    (bare / "os_terrain50").mkdir()
    assert menu() == (True, True)
