"""The average weather of a date long past, for a box: wold's, from two files kept on this disk. Nothing is downloaded."""

from __future__ import annotations

from .cuts import HOME, RAW

FILES = ("modern-step.npz", "snapshots-britain-zenodo-7062281.npz")  # made by wold from HadUK-Grid and Beyer et al. 2020


def air(root, box, bp: int, home=HOME) -> dict:
    """tas, pr and pet by cell and month."""
    from wold.history import climate
    from wold.sources import Raw

    step, snapshots = (home / "past" / f for f in FILES)
    if missing := [p.name for p in (step, snapshots) if not p.exists()]:
        raise ValueError(f"no weather of the past on this disk: {', '.join(missing)} should be in {home / 'past'}")
    climate.STEP, climate.SNAPSHOTS = step, snapshots  # wold looks for them under the folder it is started in
    return climate.box(root, box, Raw(list(RAW), download=False))(bp)
