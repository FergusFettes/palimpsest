import os
from importlib.util import find_spec
from pathlib import Path

import pytest

os.environ.setdefault("JAX_COMPILATION_CACHE_DIR", str(Path(__file__).parents[1] / ".jaxcache"))
os.environ.setdefault("JAX_PERSISTENT_CACHE_MIN_COMPILE_TIME_SECS", "0.2")


if not find_spec("wights"):  # an extra: what is all about deer is left out without it, single tests elsewhere are marked needs_wights
    collect_ignore = [f"test_{t}.py" for t in ("browsing", "curves", "deer", "profiles", "shelter", "wolf_profile", "wolves")]


@pytest.fixture(autouse=True)
def nothing_is_fetched(monkeypatch):
    """A test sees this machine's own data or none: the published ones are hundreds of megabytes."""
    from palimpsest.models import ground, scenery

    def none(*a, **k):
        raise FileNotFoundError("tests fetch nothing")

    monkeypatch.setattr(ground, "_published", none)
    monkeypatch.setattr(scenery, "published", none)
