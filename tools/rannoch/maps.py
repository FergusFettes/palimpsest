"""Still maps and a short film of Rannoch's futures: crown cover by hectare. uv run --with matplotlib tools/rannoch/maps.py OUT FILE=LABEL ... [film]"""
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

INK, GREEN = "#2b2b28", LinearSegmentedColormap.from_list("cover", ["#e9f0df", "#a9cb8f", "#5c9a55", "#24663a", "#0b3a22"])


def ground(r):
    """Hill shading, bog in brown."""
    dy, dx = np.gradient(r["height"], 100.0)
    lit = np.clip(0.88 + 0.9 * (dx - dy), 0.6, 1.0)[..., None]
    return np.where(r["bog"].astype(bool)[..., None], np.array([0.86, 0.79, 0.68]), np.array([0.95, 0.94, 0.90])) * lit


def draw(ax, r, i):
    ax.imshow(ground(r), interpolation="nearest")
    c = r["cover"][i]
    im = ax.imshow(np.where(c >= 0.05, c, np.nan), cmap=GREEN, vmin=0, vmax=1, interpolation="nearest")
    ax.contour(r["was"] >= 0, levels=[0.5], colors="#1b4f9c", linewidths=0.5)
    ax.set_xticks([]), ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    return im


def sheet(runs, years, path):
    fig, axes = plt.subplots(len(runs), len(years), figsize=(3.1 * len(years) + 0.9, 3.3 * len(runs) + 0.9), squeeze=False, constrained_layout=True)
    for row, (label, r) in zip(axes, runs, strict=True):
        for ax, y in zip(row, years, strict=True):
            i = int(np.flatnonzero(r["years"] == y)[0])
            im = draw(ax, r, i)
            ax.set_title(f"year {y}: {100 * float((r['cover'][i][r['open']] >= 0.2).mean()):.1f} % of open hill wooded", fontsize=8, color=INK)
        row[0].set_ylabel(label, fontsize=9, color=INK)
    fig.colorbar(im, ax=axes, shrink=0.5, label="share of the hectare under crowns")
    fig.suptitle("Rannoch, 11 by 11 km, no deer. Brown: mapped bog. Blue line: today's woods", fontsize=10, color=INK)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def film(label, r, path):
    frames = path.with_suffix("")
    frames.mkdir()
    for i, y in enumerate(r["years"]):
        fig, ax = plt.subplots(figsize=(7.2, 7.6), constrained_layout=True)
        draw(ax, r, i)
        ax.set_title(f"{label}\nyear {y}", fontsize=11, color=INK)
        fig.savefig(frames / f"{i:03d}.png", dpi=100)
        plt.close(fig)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-n", "-framerate", "3", "-i", frames / "%03d.png", "-vf", "tpad=stop_mode=clone:stop_duration=2,pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p", path], check=True)


if __name__ == "__main__":
    out, *rest = sys.argv[1:]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    runs = [(a.split("=")[1], np.load(a.split("=")[0], allow_pickle=True)) for a in rest if a != "film"]
    sheet(runs, (0, 25, 50, 100), out / "cover.png")
    if "film" in rest:
        film(*runs[-1], out / "cover.mp4")
