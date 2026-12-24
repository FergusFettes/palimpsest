"""Mark the peatland the sea took in a finished run: uv run python tools/add_drowned.py <history.npz>"""
import sys

from palimpsest.history import History, add_events, drowned

rows = drowned(History(sys.argv[1]))
add_events(sys.argv[1], rows)
print(len(rows), "events")
