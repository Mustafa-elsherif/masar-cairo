"""Who gains: riders grouped by what the 2017 census says their homes lack."""

from __future__ import annotations

import numpy as np

from .network import Census


def _rank(v: np.ndarray, people: np.ndarray) -> np.ndarray:
    """Share of people living where the value is lower, ties sharing the middle."""
    order = np.argsort(v, kind="stable")
    done = np.cumsum(people[order])
    _, at = np.unique(v[order], return_inverse=True)
    high = np.zeros(at.max() + 1)
    np.maximum.at(high, at, done)
    low = np.r_[0, high[:-1]]
    rank = np.empty(len(v))
    rank[order] = ((low + high) / 2)[at] / max(done[-1], 1)
    return rank


def lacking(c: Census) -> np.ndarray:
    """From 0 to 1: the average rank on three things: sewer, tap at home, natural gas."""
    return np.mean([_rank(v, c.people) for v in (c.no_sewer, c.no_tap, c.no_gas)], axis=0)


def fifths(score: np.ndarray, people: np.ndarray) -> np.ndarray:
    """0 for the fifth of people whose areas lack least, 4 for those whose areas lack most."""
    return np.minimum((_rank(score, people) * 5).astype(int), 4)
