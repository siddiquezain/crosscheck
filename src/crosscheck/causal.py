"""Separate what a leak changes from what the operating condition changes.

The rig's experimenters set the leakage grade themselves. Comparing grades while the
cooler, valve and accumulator settings stay fixed is therefore a designed contrast.

Assumptions, stated plainly:
  * settings outside the three recorded ones did not change together with leakage grade
  * run order and residual heat are not controlled, so they can still confound
  * a sensor that responds to a leak is a symptom of the leak, not its cause
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .data import FEATURES, Cycles

SIGNAL, WEAK, CONTEXT_ONLY = "leak signal", "weak signal", "operating condition"


@dataclass(frozen=True)
class CausalFactor:
    feature: str
    role: str
    leak_effect: float        # median change for a weak leak at matched settings
    severe_effect: float
    consistent: int           # settings where the weak-leak change has the majority sign
    settings: int
    condition_effect: float   # spread of healthy means across cooler settings
    ratio: float              # |leak effect| / condition effect

    def as_dict(self):
        return asdict(self)


def causal_factors(cycles: Cycles, mask: np.ndarray | None = None) -> list[CausalFactor]:
    mask = np.ones(len(cycles), bool) if mask is None else mask
    setting, grade, X = cycles.setting[mask], cycles.grade[mask], cycles.X[mask]
    cooler = cycles.cooler[mask]
    out = []
    for j, name in enumerate(FEATURES):
        diff = {1: [], 2: []}
        for s in np.unique(setting):
            here = setting == s
            healthy = X[here & (grade == 0), j]
            for g in diff:
                leaking = X[here & (grade == g), j]
                if len(healthy) and len(leaking):
                    diff[g].append(leaking.mean() - healthy.mean())
        weak, severe = np.array(diff[1]), np.array(diff[2])
        consistent = int(max((weak > 0).sum(), (weak < 0).sum()))
        levels = [X[(cooler == c) & (grade == 0), j].mean() for c in np.unique(cooler)]
        spread = float(max(levels) - min(levels))
        ratio = float(abs(np.median(weak)) / spread)
        steady = consistent / len(weak) >= 0.9
        role = SIGNAL if steady and ratio >= 1 else WEAK if steady else CONTEXT_ONLY
        out.append(CausalFactor(name, role, float(np.median(weak)), float(np.median(severe)),
                                consistent, len(weak), spread, ratio))
    return out
