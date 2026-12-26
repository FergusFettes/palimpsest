import numpy as np
import pytest
from have import needs_wights

from palimpsest.build import build
from palimpsest.profiles.trees import POINTS, TREES, gaps, tree


def trees_of(**settings):
    return next(p for p in build({"size": 32} | settings).parts if p.name == "trees")


@pytest.fixture(scope="module")
def grown():
    return trees_of()


@pytest.fixture(scope="module")
def reads(grown):
    from weald.core.reads import trait_reads
    from weald.processes import rates

    lib = grown.runner.lib
    return trait_reads(grown.runner, lib.arrays(rates.BOUND_TRAITS) | lib.optional(rates.OPTIONAL_TRAITS))


@pytest.mark.parametrize("name", TREES)
def test_every_trait_our_worlds_read_is_told(name, reads):
    assert gaps(name, reads) == []


@pytest.mark.parametrize("name", TREES)
def test_the_page_tells_the_tree_a_world_grows(name, grown):
    m, i = grown.runner.model, grown.taxa.index(name)
    d = tree(name)
    h, wide = grown._curve()
    drawn = {c["title"]: c for p in d["parts"] for c in p["charts"]}
    at = np.asarray(drawn["Its height"]["x"], int)
    assert np.allclose(drawn["Its height"]["lines"][0]["y"], h[at, i], atol=0.051)
    assert np.allclose(next(c for t, c in drawn.items() if t.startswith("Trunk"))["lines"][0]["y"], wide[at, i], atol=0.051)
    for n in (n for p in d["parts"] for n in p["numbers"]):
        if n["name"] in m.params0 and np.shape(m.params0[n["name"]]) == (m.T,):
            assert n["value"] == pytest.approx(float(np.asarray(m.params0[n["name"]])[i])), n["name"]


@pytest.mark.parametrize("name", TREES)
@pytest.mark.parametrize("world", [{}, pytest.param({"ground": "wet", "disturbance": "storm+fire", "browsing": "hainich"}, marks=needs_wights), {"disturbance": "none", "model": "height"}])
def test_the_page_reads_whole_in_every_kind_of_world(name, world):
    d = tree(name, world)
    for p in d["parts"]:
        assert p["real"] and p["ours"] and p["life"] and p["text"], p["key"]
        assert not any(c in p[k] for k in ("ours", "text", "fault", "note") for c in "{}|"), p["key"]
        assert all(n["kind"] in d["kinds"] for n in p["numbers"])
        for c in p["charts"]:
            assert all(np.isfinite(line["y"]).all() and len(line["y"]) == len(c["x"]) for line in c["lines"])
    assert sum(d["kinds"].values()) > 15


def test_a_wet_world_tells_its_own_water_rule():
    wet = lambda s: next(p for p in tree("oak", s)["parts"] if p["key"] == "wet")  # noqa: E731
    assert wet({"ground": "wet"})["fault"] and not wet({})["fault"]
    assert {n["name"] for n in wet({"ground": "wet"})["numbers"]} == {"wl_tol", "flood_lim", "WET_HAZARD"}


def test_only_trees_that_can_be():
    with pytest.raises(ValueError):
        tree("../oak")
    with pytest.raises(ValueError):
        tree("oak", {"model": "odd"})
    assert set(POINTS) <= set(TREES)
