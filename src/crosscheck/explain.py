"""Exact SHAP, LIME on the same masks, and an adaptive blend of the two.

With d inputs there are 2**d on/off masks. For small d we evaluate all of them, so
nothing is sampled and results are repeatable. The model is only ever called as a
function, so any classifier can be explained.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from math import factorial

import numpy as np

Predict = Callable[[np.ndarray], np.ndarray]
MAX_FEATURES = 12


@cache
def mask_table(d: int) -> np.ndarray:
    if not 1 <= d <= MAX_FEATURES:
        raise ValueError(f"exact masks support 1 to {MAX_FEATURES} inputs, got {d}")
    return ((np.arange(2**d)[:, None] >> np.arange(d)) & 1).astype(bool)


@cache
def shap_weights(d: int) -> np.ndarray:
    masks = mask_table(d)
    size = masks.sum(1)
    W = np.zeros((d, 2**d))
    for j in range(d):
        for k, s in enumerate(size):
            W[j, k] = (factorial(s - 1) * factorial(d - s) if masks[k, j] else -factorial(s) * factorial(d - s - 1)) / factorial(d)
    return W


@cache
def lime_weights(d: int, decay: float = 1.5) -> np.ndarray:
    """Weighted least squares on the masks. Closer masks (fewer removals) count more."""
    masks = mask_table(d).astype(float)
    Z = np.column_stack([np.ones(len(masks)), masks])
    w = np.exp(-decay * (d - masks.sum(1)))
    return np.linalg.solve(Z.T @ (w[:, None] * Z), Z.T * w)[1:]


@dataclass(frozen=True)
class Explanation:
    score: np.ndarray        # model output, n
    shap: np.ndarray         # n x d
    lime: np.ndarray         # n x d
    blend: np.ndarray        # n x d
    shap_share: np.ndarray   # n, weight of SHAP in the blend
    reference: np.ndarray    # n x d

    @property
    def leader(self) -> np.ndarray:
        return signed_leader(self.blend)


def signed_leader(values: np.ndarray) -> np.ndarray:
    """Encodes which input leads and in which direction."""
    i = np.argmax(np.abs(values), axis=1)
    return 2 * i + (values[np.arange(len(values)), i] > 0)


def explain(predict: Predict, X: np.ndarray, reference: np.ndarray) -> Explanation:
    X = np.atleast_2d(np.asarray(X, float))
    n, d = X.shape
    ref = np.broadcast_to(np.asarray(reference, float), X.shape)
    masks = mask_table(d)
    rows = np.where(masks[:, None, :], X[None], ref[None]).reshape(-1, d)
    halves = np.repeat(X[None], d, axis=0)
    for j in range(d):
        halves[j, :, j] = (X[:, j] + ref[:, j]) / 2
    out = np.asarray(predict(np.vstack([rows, halves.reshape(-1, d)])), float)
    V = out[: len(rows)].reshape(2**d, n).T
    H = out[len(rows):].reshape(d, n).T
    shap, lime = V @ shap_weights(d).T, V @ lime_weights(d).T
    # Pick the mix that best predicts what happens when each input moves half-way.
    u, y = (shap - lime) / 2, (V[:, -1:] - H) - lime / 2
    share = np.clip((u * y).sum(1) / ((u * u).sum(1) + 1e-12), 0, 1)
    return Explanation(V[:, -1], shap, lime, lime + share[:, None] * (shap - lime), share, ref)
