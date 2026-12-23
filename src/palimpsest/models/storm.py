"""Storms: the strongest gust of each year. The gusts are wold's (`wold.engine.storm`), which trees fall is weald's.

One storm a year strikes the whole map, and how hard depends only on region and height above the sea: no shelter by hills, no wind
direction. The gust of a year is published as it begins, and weald fells trees with it before they grow."""

from __future__ import annotations

import numpy as np
from wold.engine import storm

from ..parts import YEAR, Process


class Storm(Process):
    """Publishes `gust`, the strongest 3-second gust of the year to come in each cell, and `gust_50`, the one passed once in
    50 years there. Both m/s, 10 m over open ground."""

    name = "storm"
    step = exchange = YEAR
    writes = ("gust", "gust_50")

    def __init__(self, x, y, elevation):
        """x, y: the middle of each cell on the British National Grid, m. elevation: m above the sea."""
        self.fifty = np.broadcast_to(storm.fifty_year_gust(x, y, np.nan_to_num(np.asarray(elevation, float))), np.shape(elevation)).copy()
        self.filming, self._film = False, []

    def start(self, grid, seed):
        self.seed = seed
        self.coming, self.gone = self._gust(0), np.zeros(grid.shape)
        return self.publish()

    def _gust(self, year):
        return storm.gust(self.fifty, storm.rarity(self.seed, year + 1)[year])

    def run(self, t0, t1, fields):
        for y in range(t0 // YEAR, t1 // YEAR):
            self.gone, self.coming = self._gust(y), self._gust(y + 1)
            if self.filming:
                self._film.append(((y + 1) * YEAR, self.pixels()))

    def publish(self):
        return {"gust": self.coming, "gust_50": self.fifty}

    def state(self):
        return {"coming": self.coming, "gone": self.gone}

    def load(self, s):
        self.coming, self.gone = np.array(s["coming"]), np.array(s["gone"])

    def notes(self):
        return [dict(what="Storms", status="prior", text="One storm a year, the same one over the whole map. Gusts follow the UK wind map and three weather stations (wold). Hills give no shelter. "
                     "Which trees fall follows weald: the wind's load on the crown, less what taller neighbours shelter, against the roots' hold. Which species fall first is not to be trusted yet.")]

    def look(self) -> list:
        return [dict(key="gust", group="Storms", label="Strongest gust of the year", type="ramp", ramp="wind", status="modelled", unit="m/s", per=0.25, max=60, text="Over open ground. The harder it blows and the more slender the tree, the likelier it falls; short trees stand."),
                dict(key="gust50", group="Storms", label="Gust once in 50 years", type="ramp", ramp="wind", status="modelled", unit="m/s", per=0.25, max=60, text="From region and height above the sea alone. A sheltered glen comes out too windy.")]

    def pixels(self) -> dict:
        return {k: np.clip(np.round(4 * v), 0, 255).astype("u1") for k, v in (("gust", self.gone), ("gust50", self.fifty))}

    def film(self) -> dict:
        out, self._film = dict(self._film), []
        return out
