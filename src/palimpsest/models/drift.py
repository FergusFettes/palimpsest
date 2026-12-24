"""Seed that blows in from outside the map: which species, how much, and from which side.

weald takes one number for every species and cell, fixed when it compiles. Until it takes a field from the ground, `attach`
adds one where establishment reads the density of seed."""

from __future__ import annotations

import numpy as np

from ..commands import Refused

USUAL = 0.02  # seeds per m² a year of every species, everywhere; assumed


def usual(taxa, native: str = "") -> dict:
    """native: "today" for only what is native there today, as `native.py` has it; "" for every species. Off where a world is nowhere in Britain."""
    return {"native": native, "edges": [], "amount": {"seeds": round(USUAL * len(taxa), 6)}, "mix": dict.fromkeys(taxa, 1.0)}


def beyond(n: int, cell: float, u: np.ndarray) -> np.ndarray:
    """Share of a uniform wood's seed that lands in each of n cells in from its edge, (n, species). The wood is endless on its
    side of a straight line. This is weald's own dispersal curve, 1/(πu²) (1 + r²/u²)^-2, added up over that half of the plane:
    ½ (1 - d / √(u² + d²)) at a distance d, averaged over the cell."""
    d = np.arange(n + 1)[:, None] * cell
    return np.diff(0.5 * (d - np.sqrt(u**2 + d**2)), axis=0) / cell


def _corner(x, y, u):
    """weald's dispersal curve added up over the quarter plane west and north of (x, y), but for a constant that drops out
    when the four corners of a rectangle are taken from each other."""
    a, b = np.sqrt(u**2 + x**2), np.sqrt(u**2 + y**2)
    return (x / a * np.arctan(y / a) + y / b * np.arctan(x / b)) / (2 * np.pi)


def ring(shape, cell_m: float, crown, source_m: float, disp, seed_m2) -> np.ndarray:
    """Seeds per m² a year, (ny, nx, species), that reach a box from the larger cells around it.

    crown: m² of crown a hectare, (rows, columns, species), of the box's own large cells with a rim of the same width on
    every side. The cells of the box itself send nothing here: its own trees do that. Seed from beyond the rim is left
    out: with a rim of 3 km that is at most u² / (u² + 3 km²) of it, under 1 part in 500 for every species."""
    ny, nx = shape
    crown, u = np.asarray(crown, float), np.asarray(disp, float)
    per_y, per_x = ny * cell_m / source_m, nx * cell_m / source_m
    rim = (crown.shape[0] - per_y) / 2
    if rim < 1 or rim != int(rim) or crown.shape[1] - per_x != 2 * rim:
        raise ValueError("the rim must be whole cells, as wide on every side")
    rim, two = int(rim), 0.5 + np.array([-0.5, 0.5]) / 3**0.5  # Gauss's two points a side of a cell, for the mean over it
    crown = np.pad(crown, ((1, 1), (1, 1), (0, 0)))
    crown[1 + rim:-1 - rim, 1 + rim:-1 - rim] = 0
    # Neighbours share corners, so each corner is worked out once, times what the four cells around it add up to there.
    corners = crown[:-1, :-1] - crown[1:, :-1] - crown[:-1, 1:] + crown[1:, 1:]
    at = lambda n: (np.arange(n)[:, None] + two).ravel() * cell_m  # noqa: E731
    X, Y, out = at(nx)[None, :], at(ny)[:, None], np.zeros((len(u), ny, nx))
    for r, c, k in zip(*np.nonzero(corners), strict=True):
        out[k] += corners[r, c, k] * _corner((c - rim) * source_m - X, (r - rim) * source_m - Y, u[k]).reshape(ny, 2, nx, 2).mean((1, 3))
    return np.moveaxis(out, 0, -1).clip(0) / 1e4 * np.asarray(seed_m2)


def arriving(grid, taxa, disp, seed_m2, how, native=None) -> np.ndarray:
    """Seeds per m² a year, (ny, nx, species). native: how native each species is in each cell, 0 to 1."""
    if how.get("native"):
        if native is None:
            raise Refused("this world is nowhere in Britain, so no species is native to it")
        return arriving(grid, taxa, disp, seed_m2, how | {"native": ""}) * native
    if bad := set(how["mix"]) - set(taxa):
        raise Refused(f"no species called {', '.join(sorted(bad))}")
    out = np.zeros((*grid.shape, len(taxa)))
    if how == usual(taxa):
        return out + USUAL
    mix = np.array([how["mix"].get(t, 0.0) for t in taxa])
    mix = mix / mix.sum()
    if not how["edges"]:
        return out + how["amount"]["seeds"] * mix
    x, y = beyond(grid.nx, grid.cell_m, disp), beyond(grid.ny, grid.cell_m, disp)
    side = {"west": x[None], "east": x[None, ::-1], "north": y[:, None], "south": y[::-1, None]}
    missed = np.ones_like(out)
    for e in how["edges"]:
        missed = missed * (1 - side[e])
    return (1 - missed) * mix * seed_m2 * how["amount"]["cover"] / 100


def attach(runner, field):
    """Make a runner made with seed_rain=0 read `field()`, (ny, nx, species), each time it runs. Nothing is compiled again."""
    forcing, establish = runner.forcing, runner.model.phase_b

    def with_seed(years):
        import jax.numpy as jnp

        f = forcing(years)
        now = field()
        return f | {"seed_in": jnp.broadcast_to(jnp.asarray(now, f["gdd5"].dtype), (len(years), *now.shape))}

    def with_density(state, dens, floor, drv, f, *a, **k):
        return establish(state, dens + f["seed_in"][..., None, :], floor, drv, f, *a, **k)

    runner.forcing, runner.model.phase_b = with_seed, with_density
