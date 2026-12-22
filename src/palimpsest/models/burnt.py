"""TEMPORARY, until weald decides this itself: which trees a fire kills, by species and height. Nothing else in palimpsest
says what a tree survives.

Asked of weald: `clear(state, share)` with a share per stand, species and height class, or better a `burn(state, burned,
intensity)` that holds this table.

  Scorch height, crown, bark   SPITFIRE eqs. 16, 17, 21 and Table 1 (Thonicke et al. 2010): boreal needles, temperate broadleaves
  Chance to die                Ryan and Reinhardt's curve on bark and crown scorched, as iLand's documentation gives it"""

from __future__ import annotations

import jax
import jax.numpy as jnp
import numpy as np
from weald.core import rng
from weald.core.model import P_EDIT
from weald.processes import rates

NEEDLES = ("pine", "juniper", "yew")
#        scorch F, bark per cm of trunk, bark at 0
NEEDLE, BROAD = (0.11, 0.0292, 0.2632), (0.094, 0.0347, 0.1086)
CROWN = 1 / 3  # crown length as a share of height


def death(height, dbh, needle, kw):
    """Chance that a tree dies of a fire that reaches it. height in m, dbh in cm, kw the intensity in kW/m."""
    f, per, least = (np.where(needle, a, b) for a, b in zip(NEEDLE, BROAD, strict=True))
    crown = CROWN * height
    scorched = np.clip((f * kw**0.667 - height + crown) / crown, 0, 1)
    bark = np.minimum(per * dbh + least, 1.91 / (2 * 0.1775))  # the curve turns up again beyond this
    return 1 / (1 + np.exp(-1.466 + 1.91 * bark - 0.1775 * bark**2 - 5.41 * scorched**2))


def kill(runner, state, burned, kw, seed):
    """Take away the trees a fire killed. burned: share of each stand (ny, nx, class); kw: (ny, nx).
    Returns (state, stems killed by species). Whole stems, by weald's own draw, as its `clear` does."""
    m = runner.model
    at = np.argwhere((burned > 0).any(-1))
    size = 1 << int(np.ceil(np.log2(max(len(at), 1))))  # a few sizes, so little is compiled
    pad = np.concatenate([at, np.repeat(at[:1], size - len(at), 0)])
    j, i = pad.T
    height = np.asarray(m.h_bins, float)
    dbh = np.asarray(rates.dbh(jnp.asarray(height)[None], jnp.asarray(m.params0["h_max"])[:, None]), float)
    needle = np.isin(runner.lib.names, NEEDLES)[:, None]
    p = burned[j, i][:, :, None, None] * death(height[None], dbh, needle, kw[j, i][:, None, None])[:, None]
    with jax.enable_x64(m.cfg.dtype != "float32"):
        n = state["n"][j, i]
        h = rng.element_hash(rng.cell_hash(runner.gcell[j, i], seed, 0, P_EDIT), n.shape[1:])
        gone = m._take(n, jnp.asarray(p, n.dtype), h)
        k = slice(len(at))
        left = (n - gone)[k]
        new = state | {"n": state["n"].at[j[k], i[k]].set(left), "slow": state["slow"].at[j[k], i[k]].set(jnp.where(left > 0, state["slow"][j[k], i[k]], 0.0))}
    return new, np.asarray(gone[k], float).sum((0, 1, 3))
