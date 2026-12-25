"""A national run's frames (weald's wold_national) as a history the viewer opens, whatever its square size.
uv run --no-sync python tools/from_national.py FRAMES_DIR OUT.npz TITLE FAULTS [CREDIT]"""
import sys
from pathlib import Path

import numpy as np
from weald.run.events import square_events

from palimpsest.history import History, Writer, add_events, arrivals
from palimpsest.models.trees import COLOURS

STEP = 100.0  # m2 a ha to a unit; crowns in layers pass 12,750


class Frames:
    """Crown cover of each square (y, x, kind), oldest first: (year BP, cover, land)."""

    def __init__(self, folder: Path):
        meta = np.load(folder / "meta.npz")
        self.files = sorted(folder.glob("frame_*.npz"), reverse=True)
        self.years = [int(np.load(f)["bp"]) for f in self.files]
        self.land, self.taxa, self.cell_m = meta["land"], [str(t) for t in meta["taxa"]], float(meta["cell_m"])
        self.west, self.north = float(meta["west"]), float(meta["north"])
        self.per = 1.0 if "ca_unit" in meta.files else (self.cell_m / 1000) ** 2  # older runs wrote km2

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        return self.years[i], np.load(self.files[i])["ca"].astype("f4") / self.per * self.land[..., None], self.land

    def __iter__(self):
        return (self[i] for i in range(len(self)))


def write(folder: Path, out: Path, title: str, faults: str, more: str = ""):
    fr = Frames(folder)
    km, nt, nk = fr.cell_m / 1000, len(fr), len(fr.taxa)
    credit = f"weald on wold ({folder.name})" + (f", one square worked in each {km:.0f} by {km:.0f} km" if km > 1 else "") + (f". {more}" if more else "")
    with Writer(out, years_bp=fr.years, land=np.broadcast_to(fr.land, (nt, *fr.land.shape)), west=fr.west, north=fr.north,
                cell_m=fr.cell_m, elevation=None, title=title, credit=credit, faults=faults) as w:
        lead, cover = np.zeros((nt, len(w.cell)), "u1"), np.zeros((nt, len(w.cell)), "u1")
        crowns = np.zeros((nk, nt, len(w.cell)), "u1")
        for i, (_, ca, _) in enumerate(fr):
            c = ca.reshape(-1, nk)[w.cell] * 1e4  # m2 a ha
            total = c.sum(-1)
            lead[i] = np.where(total < 1000, 0, c.argmax(-1) + 1)
            cover[i] = np.minimum(total / 100, 100).round()
            crowns[:, i] = np.minimum(c / STEP, 255).round().T
        w.layer(lead, key="lead", label="Leading tree", group="Forest", labels=["Few trees", *(t.capitalize() for t in fr.taxa)],
                colours=["#e8e5dd", *(COLOURS.get(t, "#777777") for t in fr.taxa)], text="The tree with most crown, where crowns cover a tenth of the ground or more.")
        w.layer(cover, key="cover", label="Tree cover", group="Forest", lo=0, step=1, unit="%", max=100, ramp="green")
        for k, t in enumerate(fr.taxa):
            w.layer(crowns[k], key=f"crown_{t}", label=t.capitalize(), group="Trees", lo=0, step=STEP, unit="m²/ha", max=25500, ramp="green",
                    text="Crown area a hectare of ground.")
    came = arrivals(History(out), 500, 25, "crown_")
    gone = [e for e in square_events(fr, fr.taxa, fr.west, fr.north, cell_m=fr.cell_m) if e["kind"] != "Tree arrives"]
    add_events(out, came + gone)
    return len(w.cell), len(came), len(gone)


if __name__ == "__main__":
    print("%d squares, %d arrivals, %d losses and returns" % write(Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser(), *sys.argv[3:6]))
