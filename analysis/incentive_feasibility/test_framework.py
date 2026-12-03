"""Checks of the sweep's metrics:  python -m pytest -q test_framework.py"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_sweep as rs  # noqa: E402


def test_weighted_prank_equal_areas():
    pr = rs.weighted_prank(np.array([1.0, 2.0, 3.0, 4.0]), np.ones(4))
    assert np.allclose(pr, [0.125, 0.375, 0.625, 0.875])


def test_weighted_prank_ties_and_areas():
    pr = rs.weighted_prank(np.array([0.0, 0.0, 5.0]), np.array([1.0, 1.0, 2.0]))
    assert np.allclose(pr, [0.25, 0.25, 0.75])


def test_top_decile_area_and_zero_scores():
    s = np.arange(100, dtype=float); a = np.ones(100)
    m = rs.top_decile(s, a)
    assert m.sum() == 10 and m[-10:].all()
    assert not rs.top_decile(np.zeros(100), a).any()


def test_boyce_sign():
    rng = np.random.default_rng(0)
    assert rs.boyce(rng.beta(5, 1, 500)) > 0.9          # presences concentrated at high percentiles
    assert rs.boyce(rng.beta(1, 5, 500)) < -0.9         # presences at low percentiles
    assert np.isnan(rs.boyce([0.5, 0.6]))
