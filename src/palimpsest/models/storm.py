"""Storms: the strongest gust of each year. The gusts are wold's (`wold.engine.storm`), which trees fall is weald's.

One storm a year strikes the whole map. How hard depends on the region and on how far each habitat of a cell stands into the wind
(wold's hill lift, a mean over the storm winds): no wind direction, and no place is calmer than flat land. The gust of a year is published as it begins, and weald fells trees with it before they grow."""

from __future__ import annotations

import numpy as np
from wold.engine import storm

from ..parts import YEAR, Process


class Storm(Process):
    """Publishes `gust`, the strongest 3-second gust of the year to come in each habitat of each cell, and `gust_50`, the one
    passed once in 50 years there. Both m/s, 10 m over open ground."""

    name = "storm"
    step = exchange = YEAR
    writes = ("gust", "gust_50")

    def __init__(self, x, y, lift, share):
        """x, y: the middle of each cell on the British National Grid, m. lift: how far
        each habitat stands into the wind, (ny, nx, habitat). share: the part of the cell each habitat covers, for the pictures."""
        self.fifty = np.array(storm.fifty_year_gust(np.asarray(x)[..., None], np.asarray(y)[..., None], np.nan_to_num(np.asarray(lift, float))))
        self.share = share / np.maximum(share.sum(-1, keepdims=True), 1e-9)
        self.filming, self._film = False, []

    def start(self, grid, seed):
        self.seed = seed
        self.coming, self.gone = self._gust(0), np.zeros_like(self.fifty)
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
        return [dict(what="Storms", status="prior", text="One storm a year, the same one over the whole map. Gusts follow the UK wind map and three weather stations (wold). Ridges and summits get more, by the shape of the land; that rule passed on German hills and is untried on British ones. "
                     "Which trees fall follows weald: the wind's load on the crown, less what taller neighbours shelter, against the roots' hold. Since weald mended a load counted twice (29 December 2026) its storms fell very little: on our test island none at 35 m/s, 1 tree in 100 of the tallest kinds at 55. Which species fall first is not to be trusted yet.")]

    def look(self) -> list:
        return [dict(key="gust", group="Storms", label="Strongest gust of the year", type="ramp", ramp="wind", status="modelled", unit="m/s", per=0.25, max=60, text="Over open ground. The harder it blows and the more slender the tree, the likelier it falls; short trees stand."),
                dict(key="gust50", group="Storms", label="Gust once in 50 years", type="ramp", ramp="wind", status="modelled", unit="m/s", per=0.25, max=60, text="From the region and how far the ground stands into the wind; the average over the cell's habitats. Untried on British hills.")]

    def pixels(self) -> dict:
        return {k: np.clip(np.round(4 * (v * self.share).sum(-1)), 0, 255).astype("u1") for k, v in (("gust", self.gone), ("gust50", self.fifty))}

    def film(self) -> dict:
        out, self._film = dict(self._film), []
        return out
