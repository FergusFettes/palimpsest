"""Seven trees in England's pollen through time: counted, joined history, landsim. Run: uv run --with matplotlib python tools/pollen_picture.py <file.png>"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "checks"))
from woods import TREES, counted, kept_back, shed  # noqa: E402

INK, SOFT, GRID = "#0b0b0b", "#52514e", "#e1e0d9"


class Files:
    files = {}


def main(out):
    file = Path(__file__).parents[1] / "checks/data/pollen_england.csv"
    rows, seen = counted(file)
    print(kept_back(file))
    lines = {"counted": (seen, INK, 2.4), "joined history": (shed("weald-on-wold", rows, Files()), "#2a78d6", 2), "landsim": (shed("landsim-forest", rows, Files()), "#eb6834", 1.4)}
    spans = sorted({r["bp"] for r in rows}, reverse=True)
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.6), sharex=True, sharey=True)
    for ax, t in zip(axes.flat, ("hazel", "pine", "birch", "oak", "elm", "alder", "lime"), strict=False):
        for name, (mix, colour, width) in lines.items():
            y = []
            for bp in spans:
                by = {}
                for i, r in enumerate(rows):
                    if r["bp"] == bp:
                        by.setdefault(r["block"], []).append(mix[i, TREES.index(t)])
                y.append(100 * np.mean([np.mean(v) for v in by.values()]))
            ax.plot([(bp - 250) / 1000 for bp in spans], y, color=colour, lw=width, label=name)
        ax.set_title(t.capitalize(), loc="left", color=INK, fontsize=12)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(colors=SOFT, length=0, labelsize=9, labelbottom=True)
    axes[0, 0].set(xlim=(11.4, 5.6), ylim=(0, 80))
    for ax in axes[:, 0]:
        ax.set_ylabel("% of tree pollen", color=SOFT)
    last = axes[1, 3]
    last.axis("off")
    last.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper left", frameon=False, fontsize=11)
    last.text(0.04, 0.42, "Thousands of years ago, left to right.\n37 sites, 17 blocks of 50 km,\neach block once.", transform=last.transAxes, color=SOFT, fontsize=9, va="top")
    fig.suptitle("England's tree pollen: the joined history has almost no hazel, too much pine and lime; alder and oak come right after 7,500", x=0.01, ha="left", color=INK, fontsize=14)
    fig.tight_layout()
    fig.savefig(out, dpi=130, facecolor="white")


if __name__ == "__main__":
    main(sys.argv[1])
