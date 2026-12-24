"""How far a fire gets on ground of which only a share can burn. Patches lie by chance on a square lattice; fire goes from patch to patch, also over a
corner if one of the two beside it burns. A row is a fire that would reach R patches in its time if all could burn; a number is the pace that gives the
same burned area on even ground: sqrt(burned / share). Prints THROUGH of models/fire.py. Run: uv run python tools/joined.py"""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

SHARES = np.round(np.arange(0.05, 1.001, 0.05), 2)
FIRES = {2: 4000, 5: 1500, 10: 600, 20: 240, 40: 60, 80: 16}


def burned(p, reach, seed):
    """Patches burned, from a start on ground that burns."""
    n = 2 * int(reach * 1.1) + 3
    on = np.random.default_rng([seed, reach, 7]).random((n, n)) < p
    on[n // 2, n // 2] = True
    k = np.arange(n * n).reshape(n, n)
    a, b, d = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        y, x = slice(0, n - dy), slice(max(0, -dx), n - max(0, dx))
        yy, xx = slice(dy, n), slice(max(0, dx), n + min(0, dx))
        go = on[y, x] & on[yy, xx]
        if dy and dx:
            go &= on[y, xx] | on[yy, x]
        a.append(k[y, x][go]), b.append(k[yy, xx][go]), d.append(np.full(go.sum(), np.hypot(dx, dy)))
    g = coo_matrix((np.concatenate(d), (np.concatenate(a), np.concatenate(b))), (n * n, n * n)).tocsr()
    return int((dijkstra(g, directed=False, indices=n // 2 * n + n // 2, limit=reach) <= reach).sum())


def row(reach, shares=SHARES, first=0):
    full = burned(1.0, reach, 0)
    return np.array([np.sqrt(np.mean([burned(p, reach, first + s) for s in range(FIRES[reach])]) / full / p) for p in shares])


def main():
    for reach in FIRES:
        print(f"    ({', '.join(f'{v:.2f}' for v in row(reach))}),  # {reach}", flush=True)


if __name__ == "__main__":
    main()
