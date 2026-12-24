"""Would a retrained model give the same reason? Group bootstrap over rig settings."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .explain import explain


@dataclass(frozen=True)
class Support:
    support: np.ndarray   # share of retrained models with the same leading reason
    low: np.ndarray       # 5th percentile of each attribution
    high: np.ndarray      # 95th percentile


class Refits:
    """Retrain on resampled groups, keeping every cycle of a drawn setting together."""

    def __init__(self, fit, make_reference, X, y, healthy, groups, n: int = 128, seed: int = 241226):
        rng = np.random.default_rng(seed)
        names = np.unique(groups)
        index = {g: np.flatnonzero(groups == g) for g in names}
        self.members, self.draws = [], []
        while len(self.members) < n:
            drawn = rng.choice(names, len(names))
            take = np.concatenate([index[g] for g in drawn])
            if len(np.unique(y[take])) < 2:
                continue
            self.draws.append(drawn)
            self.members.append((fit(X[take], y[take]), make_reference().fit(X[take], healthy[take])))

    def support(self, X, leader) -> Support:
        X = np.atleast_2d(X)
        runs = [explain(model, X, ref(X)) for model, ref in self.members]
        values = np.stack([r.blend for r in runs])
        agree = np.mean([r.leader == leader for r in runs], axis=0)
        low, high = np.percentile(values, [5, 95], axis=0)
        return Support(agree, low, high)
