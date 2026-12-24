"""What should a reading be compared with?

Every attribution answers "why this prediction, rather than that of a reference?".
The usual reference is the average training row. Here that average mixes leaking and
healthy pumps across all oil temperatures, so a cold, weakly leaking pump looks normal
on flow and unusual on motor power. MatchedReference compares it with healthy cycles
recorded at the closest oil temperature instead.
"""
from __future__ import annotations

import numpy as np

from .data import CONTEXT


class AverageReference:
    """The common default: the mean of every training row."""

    name = "average"

    def fit(self, X, healthy=None):
        self.value = np.asarray(X, float).mean(0)
        return self

    def __call__(self, X):
        return np.broadcast_to(self.value, np.atleast_2d(X).shape)


class HealthyReference(AverageReference):
    """Ablation: healthy rows only, any temperature."""

    name = "healthy"

    def fit(self, X, healthy):
        return super().fit(np.asarray(X, float)[healthy])


class MatchedReference:
    """Mean of the k healthy training rows closest in the context variable."""

    name = "matched"

    def __init__(self, k: int = 25, context: int = CONTEXT):
        self.k, self.context = k, context

    def fit(self, X, healthy):
        rows = np.asarray(X, float)[healthy]
        if len(rows) < self.k:
            raise ValueError(f"need at least {self.k} healthy rows, got {len(rows)}")
        rows = rows[np.argsort(rows[:, self.context], kind="stable")]
        self.keys = rows[:, self.context]
        self.cumulative = np.vstack([np.zeros(rows.shape[1]), np.cumsum(rows, 0)])
        return self

    def __call__(self, X):
        z = np.atleast_2d(X)[:, self.context]
        # Bisect for the window of k rows whose keys are nearest to z.
        lo, hi = np.zeros(len(z), int), np.full(len(z), len(self.keys) - self.k)
        while (lo < hi).any():
            mid = (lo + hi) // 2
            right = np.minimum(mid + self.k, len(self.keys) - 1)
            move = (lo < hi) & (z - self.keys[mid] > self.keys[right] - z)
            lo, hi = np.where(move, mid + 1, lo), np.where(move | (lo >= hi), hi, mid)
        start = lo
        return (self.cumulative[start + self.k] - self.cumulative[start]) / self.k


REFERENCES = {c.name: c for c in (AverageReference, HealthyReference, MatchedReference)}
