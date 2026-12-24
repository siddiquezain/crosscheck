"""Small, inspectable leakage models. Any object with predict_proba also works."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -700, 700)))


@dataclass(frozen=True)
class LinearModel:
    """Logistic regression stored in the original sensor units."""

    coef: np.ndarray
    intercept: float

    @classmethod
    def fit(cls, X: np.ndarray, y: np.ndarray) -> LinearModel:
        scaler = StandardScaler().fit(X)
        fitted = LogisticRegression(C=1.0, max_iter=5000, tol=1e-8).fit(scaler.transform(X), y)
        coef = fitted.coef_[0] / scaler.scale_
        return cls(coef=coef, intercept=float(fitted.intercept_[0] - coef @ scaler.mean_))

    def logit(self, X: np.ndarray) -> np.ndarray:
        return self.intercept + np.atleast_2d(X) @ self.coef

    def __call__(self, X: np.ndarray) -> np.ndarray:
        return sigmoid(self.logit(X))

    def cutoff(self, X: np.ndarray, column: int = 0) -> np.ndarray:
        """Value of one input at which the vote changes, with the others held fixed."""
        X = np.atleast_2d(X).astype(float).copy()
        X[:, column] = 0.0
        return -self.logit(X) / self.coef[column]
