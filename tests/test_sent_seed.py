import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location("sent_seed", Path(__file__).parents[1] / "tools" / "sent_seed.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def send(x, y, seeds=1e9, cell=4000.0, box=(100e3, 100e3, 120e3, 120e3), inner=1000.0, share=0.5):
    return s.landed(np.array([[[seeds]]]), np.array([x]), np.array([y]), cell, ["pine"], [64.0], [share], box, inner)[0, ..., 0]


def test_far_seed_falls_as_the_kernel_says_and_grows_with_the_share():
    a, b = send(60e3, 110e3), send(60e3, 110e3, share=1.0)
    assert np.allclose(b, 2 * a)
    d = np.hypot(100.5e3 - 60e3, 500.0)
    assert np.isclose(a[9, 0], 1e9 * 0.5 * s.logsech(d, *s.FAR_GROUPS["logsech"]["wind"]), rtol=0.02)


def test_a_square_beside_the_window_seeds_its_near_edge_and_one_inside_sends_nothing():
    a = send(98e3, 110e3)
    assert a[:, 0].max() > 100 * a[:, -1].max() > 0
    assert send(110e3, 110e3).max() == 0


def test_the_cell_of_the_window_does_not_change_how_much_lands():
    box = (100e3, 100e3, 104e3, 104e3)  # all within the near kernel's support: no step in it at 12 km
    a, b = send(94e3, 102e3, box=box), send(94e3, 102e3, box=box, inner=500.0)
    assert np.isclose(a.sum() * 1e6, b.sum() * 0.25e6, rtol=0.03)


def test_the_near_kernel_sends_all_its_seed_within_its_support():
    r = np.geomspace(1e-2, 12_000.0, 20000)
    assert np.isclose(np.trapezoid(s.near(64.0, 12_000.0)(r) * 2 * np.pi * r, r), 1, rtol=1e-3)
