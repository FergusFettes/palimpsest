"""How fast a fire crosses ground of which only a share can burn, and how much of that share it reaches. Patches lie by chance on a fine square
map; fire goes from patch to patch, also over a corner if one of the two beside it burns, as in models/fire.py. Prints the table held there.
Run: uv run python tools/joined.py"""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

N, SEEDS = 401, 12
SHARES = (0.593, 0.61, 0.63, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0)


def once(p, seed):
    """(speed, share of the burnable reached) with the time to a ring at 0.4 N, from a start in the middle that joins up with the rest."""
    on = np.random.default_rng([seed, 5]).random((N, N)) < p
    k = np.arange(N * N).reshape(N, N)
    a, b, d = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        y, x = slice(0, N - dy), slice(max(0, -dx), N - max(0, dx))
        yy, xx = slice(dy, N), slice(max(0, dx), N + min(0, dx))
        go = on[y, x] & on[yy, xx]
        if dy and dx:
            go &= on[y, xx] | on[yy, x]
        a.append(k[y, x][go]), b.append(k[yy, xx][go]), d.append(np.full(go.sum(), np.hypot(dx, dy)))
    g = coo_matrix((np.concatenate(d), (np.concatenate(a), np.concatenate(b))), (N * N, N * N)).tocsr()
    j, i = np.mgrid[:N, :N] - N // 2
    r = np.hypot(i, j)
    for start in np.argsort(r.ravel(), kind="stable")[:400]:
        t = dijkstra(g, directed=False, indices=start).reshape(N, N)
        ring = (np.abs(r - 0.4 * N) < 2) & np.isfinite(t)
        if on.ravel()[start] and ring.sum() > 20:
            inside = on & (r < 0.35 * N)
            return 0.4 * N / t[ring].mean(), np.isfinite(t)[inside].mean()
    return 0.0, 0.0


def main():
    full = once(1.0, 0)[0]
    for p in SHARES:
        v = np.array([once(p, s) for s in range(SEEDS)])
        print(f"{p:.3f}  speed {v[:, 0].mean() / full:.3f} ± {v[:, 0].std() / full:.3f}   reached {v[:, 1].mean():.3f} ± {v[:, 1].std():.3f}", flush=True)


if __name__ == "__main__":
    main()
