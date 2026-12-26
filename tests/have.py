"""What of wold's data lies on this machine: a test that needs some of it is skipped where there is none. Nothing is fetched for a test."""

from importlib.util import find_spec

import pytest

from palimpsest.models.cuts import HOME, found
from palimpsest.models.ground import STORE
from palimpsest.models.past import FILES

store = (STORE / "open/manifest.json").exists()
maps = store and found("os_terrain50") is not None
records = store and found("terraclimate") is not None
past = store and all((HOME / "past" / f).exists() for f in FILES)

needs_store = pytest.mark.skipif(not store, reason="no wold store on this machine")
needs_maps = pytest.mark.skipif(not maps, reason="no raw maps on this machine")
needs_records = pytest.mark.skipif(not records, reason="no weather records on this machine")
needs_past = pytest.mark.skipif(not past, reason="no weather of the past on this machine")
needs_wights = pytest.mark.skipif(not find_spec("wights"), reason="wights is not installed: uv sync --extra deer")
