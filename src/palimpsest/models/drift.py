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
