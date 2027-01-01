"""Ground cut on demand: any box in Britain at 100 or 250 m, made by wold from files already on this disk and
kept. Nothing is downloaded here; the 1 km store of ground.py is the one thing that is."""

from __future__ import annotations

import os
import shutil
import threading
import uuid
from pathlib import Path

HOME = Path(os.environ.get("PALIMPSEST_CACHE") or "~/.cache/palimpsest").expanduser()
RAW = [Path(p).expanduser() for p in os.environ.get("WOLD_RAW_PATH", "").split(":") if p] or [HOME / "raw"]  # folders of raw maps, as wold names them
OUT = Path(os.environ.get("WOLD_OUT") or HOME / "wold").expanduser()  # what wold has made on this machine, if anything
SUNSHINE = "chelsa_v21/EPSG27700_0_0_660000_1230000"  # wold's crop for all Britain, where its adapter looks for a file of the source's own name
RECIPE = 2  # raise it when the options of `cut` below change
CONTEXT_M = 20_000  # rivers are followed this far outside the box
MARGIN_M = 5_000  # fine ground read about the box: with less, its floodplain hangs on where the edge lies
_one = threading.Lock()  # a cut takes over a gigabyte


def found(name: str) -> Path | None:
    """A raw file or folder, in the first folder of raw maps that has it."""
    return next((d / name for d in RAW if (d / name).exists()), None)


def weathered() -> bool:
    """Whether a record of past weather lies on this machine, where `engine.nearest` looks for one."""
    return any((RAW[0] / "terraclimate").glob("*_*.csv"))


def where(box, cell_m: int, wold_version: str, home=HOME) -> Path:
    return Path(home) / "ground" / f"{'_'.join(str(int(v)) for v in box)}-{cell_m}m-{wold_version[:7]}-{RECIPE}"


def ground(box, cell_m: int, wold_version: str, home=HOME) -> Path:
    """The store for a box, cut now if it is not kept. About 10 to 30 seconds for a new one."""
    out = where(box, cell_m, wold_version, home)
    with _one:
        if not (out / "open/manifest.json").exists():
            _cut(box, cell_m, out, Path(home))
    return out


def heights(box, cell_m: float, home=HOME):
    """Metres above the sea today on each cell of a box, nan at sea; None where this machine has no 50 m map or the cells do not fit it."""
    if found("os_terrain50") is None:
        return None
    from wold.grid import Grid
    from wold.sources import MissingRaw, Raw
    from wold.sources.terrain import os_terrain50

    mine = Path(home) / "raw"
    mine.mkdir(parents=True, exist_ok=True)
    try:
        return os_terrain50(Raw([mine, *RAW], download=False), Grid("EPSG:27700", cell_m, *box))
    except (MissingRaw, ValueError):
        return None


def _cut(box, cell_m, out: Path, home: Path):
    from wold.cut import cut
    from wold.grid import Grid
    from wold.sources import MissingRaw, Raw

    mine = home / "raw"
    (mine / "chelsa_v21").mkdir(parents=True, exist_ok=True)
    for f in (found(SUNSHINE) or mine / SUNSHINE).glob("*.tif"):
        link = mine / "chelsa_v21" / f.name
        if not link.exists():
            link.unlink(missing_ok=True)
            link.symlink_to(f)
    x0, y0, x1, y1 = box
    c = CONTEXT_M
    wide = (max(0, x0 - c), max(0, y0 - c), min(660_000, x1 + c), min(1_230_000, y1 + c))
    wide = tuple(v // 1000 * 1000 if i < 2 else -(-v // 1000) * 1000 for i, v in enumerate(wide))
    part = out.with_name(f".part-{uuid.uuid4().hex[:8]}")
    try:
        cut(Grid("EPSG:27700", cell_m, *box), "open", part, Raw([mine, *(d for d in RAW if d != mine)], download=False), habitat_preset="mosaic",
            water="wild", context=Grid("EPSG:27700", 50, *wide), margin=MARGIN_M)
        try:
            part.rename(out)
        except OSError:  # another program may have cut the same ground meanwhile
            if not (out / "open/manifest.json").exists():
                raise
    except MissingRaw as e:
        raise ValueError(f"this ground cannot be cut, a source file is not on this disk: {e}") from e
    finally:
        shutil.rmtree(part, ignore_errors=True)
