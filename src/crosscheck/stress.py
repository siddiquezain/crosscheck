"""Adversarial check: can small input changes keep the alarm but change its reason?"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import product

import numpy as np

from .explain import explain

STEP = np.array([0.02, 0.5, 5.0])  # L/min, deg C, W


def grid(d: int = 3) -> np.ndarray:
    return np.array(list(product((-1.0, 0.0, 1.0), repeat=d)))


@dataclass(frozen=True)
class StressResult:
    flipped: np.ndarray      # same call, different leading reason, for at least one edit
    stability: np.ndarray    # share of edits that keep the leading reason
    witness: np.ndarray      # first such edit (nan when none exists)
    low: np.ndarray          # smallest attribution seen on the grid
    high: np.ndarray         # largest


def stress(predict, X, reference: Callable, step=STEP, size: float = 1.0, edits: np.ndarray | None = None) -> StressResult:
    X = np.atleast_2d(np.asarray(X, float))
    edits = grid(X.shape[1]) if edits is None else edits
    base = explain(predict, X, reference(X))
    n, d = X.shape
    keep, flipped = np.zeros(n), np.zeros(n, bool)
    witness = np.full((n, d), np.nan)
    low, high = base.blend.copy(), base.blend.copy()
    for e in edits:
        delta = e * np.asarray(step) * size
        moved = explain(predict, X + delta, reference(X + delta))
        same_reason = moved.leader == base.leader
        same_call = (moved.score >= 0.5) == (base.score >= 0.5)
        hit = same_call & ~same_reason
        witness[hit & ~flipped] = delta
        flipped |= hit
        keep += same_reason
        low, high = np.minimum(low, moved.blend), np.maximum(high, moved.blend)
    return StressResult(flipped, keep / len(edits), witness, low, high)
