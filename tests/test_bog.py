"""Bog as a kind of ground of its own (models/bog.py)."""

import numpy as np
import pytest

from palimpsest.build import build, load
from palimpsest.models import bog

BOX = [256000, 754000, 259000, 757000]
SMALL = dict(world="place", box=BOX, size=100, seed=1, deer=-1, precision="float32")
pytestmark = pytest.mark.skipif(not (bog.OUT / bog.BOUNDS["dry"] / "rannoch-today.npz").exists(), reason="wold's bogs are not on this disk")


def share(w):
    return np.asarray(w.board.now("site_fraction"))


def test_a_cell_is_bog_by_its_own_peat_and_nothing_else_moves(tmp_path):
    none, dry, wet = (build(SMALL | {"bog": b}) for b in ("", "dry", "wet"))
    a, b, c = (share(w) for w in (none, dry, wet))
    assert [k.name for k in dry.parts[0].classes][-1] == "bog" and b.shape[-1] == a.shape[-1] + 1
    assert np.allclose(a.sum(-1), b.sum(-1), atol=1e-5) and np.array_equal(a[..., :3], b[..., :3])  # water, banks and floodplain as they were
    on = b[..., -1] > 0
    assert 0 < on.mean() < (c[..., -1] > 0).mean() and not b[on][:, 3:-1].any() and np.array_equal(a[~on], b[~on][:, :-1])
    assert np.allclose(np.asarray(dry.board.now("base_status"))[on][:, -1], dry.parts[0].bog.base)
    dry.advance(24)
    deep = np.asarray(dry.board.now("year_water_depth"))
    assert deep[on][:, -1].mean() < 0.6 < deep[~on][:, 3:-1][a[~on][:, 3:] > 0].mean()  # water near the top all year, as on open bog
    dry.save(tmp_path / "s")
    again = load(tmp_path / "s")
    dry.advance(36), again.advance(36)
    assert again.digest() == dry.digest()


def test_mapped_peat_is_laid_where_the_map_has_it(tmp_path):
    box = [253000, 752000, 256000, 755000]
    dry, w = (build(SMALL | {"box": box, "bog": b}) for b in ("dry", "mapped"))
    want = bog.mapped(box, (30, 30))[0] >= 0.5
    on = share(w)[..., -1] > 0
    assert 0.1 < on.mean() and np.array_equal(on, want & (share(dry)[..., 3:].sum(-1) > 0))
    assert (np.asarray(w.board.now("soil_depth"))[on][:, -1] >= bog.DEPTH).all() and "guess" in w.parts[0].bog.label
    w.advance(24)
    w.save(tmp_path / "s")
    again = load(tmp_path / "s")
    w.advance(36), again.advance(36)
    assert again.digest() == w.digest()
    with pytest.raises(ValueError, match="no map of peat there"):
        bog.mapped([500000, 200000, 503000, 203000], (30, 30))


def test_bog_is_refused_where_it_was_not_grown():
    with pytest.raises(ValueError, match="no bog on cells there"):
        bog.file("dry", [500000, 200000, 503000, 203000])
    with pytest.raises(ValueError, match="whole square kilometres"):
        bog.file("dry", [256100, 754000, 259100, 757000])
    with pytest.raises(ValueError, match="bog is mapped, or dry or wet"):
        build(SMALL | {"bog": "dry", "size": 250, "box": [256000, 754000, 259000, 757000]})
