"""The full audit: explain, separate, stress, cross-check, decide."""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from .causal import causal_factors
from .data import CONTEXT, FEATURES, Cycles, load_cycles
from .explain import explain
from .models import LinearModel
from .reference import REFERENCES
from .stress import stress
from .uncertainty import Refits
from .verdict import decide


@dataclass(frozen=True)
class AuditReport:
    reference: str
    alert: bool
    score: float
    reason: str
    direction: str
    attributions: dict
    shap: dict
    lime: dict
    shap_share: float
    bounds: dict
    stability: float
    reason_flips: bool
    flip_edit: list | None
    support: float
    causal_role: str
    pressure_cutoff: float
    pressure: float | None
    pressure_score: float | None
    verdict: str
    why: str

    def as_dict(self) -> dict:
        return asdict(self)


class Crosscheck:
    """One fold: every model and reference is fitted without the held-out settings."""

    def __init__(self, cycles: Cycles | None = None, holdout: int = 0, reference: str = "matched", refits: int = 128):
        if reference not in REFERENCES:
            raise ValueError(f"reference must be one of {sorted(REFERENCES)}")
        self.cycles = cycles if cycles is not None else load_cycles()
        self.reference_name, self.holdout = reference, holdout
        c, train = self.cycles, self.cycles.fold != holdout
        X, y = c.X[train], c.leaking[train]
        make = REFERENCES[reference]
        self.flow_model = LinearModel.fit(X, y)
        self.pressure_model = LinearModel.fit(np.column_stack([c.pressure[train], X[:, 1:]]), y)
        self.reference = make().fit(X, ~y)
        self.roles = {f.feature: f.role for f in causal_factors(c, train)}
        self.refits = Refits(LinearModel.fit, make, X, y, ~y, (c.valve * 1000 + c.accumulator)[train], n=refits)

    def audit(self, readings, pressure: float | None = None) -> AuditReport:
        x = np.asarray(readings, float).reshape(1, -1)
        if x.shape[1] != len(FEATURES) or not np.isfinite(x).all():
            raise ValueError(f"readings must be {len(FEATURES)} finite numbers: {', '.join(FEATURES)}")
        e = explain(self.flow_model, x, self.reference(x))
        s = stress(self.flow_model, x, self.reference)
        u = self.refits.support(x, e.leader)
        i, up = divmod(int(e.leader[0]), 2)
        alert, name = bool(e.score[0] >= 0.5), FEATURES[i]
        cutoff = float(self.pressure_model.cutoff(np.column_stack([[0.0], x[:, CONTEXT:]]))[0])
        p_score = None
        verdict, why = "Awaiting pressure", "Write down the cutoff, then read the gauge the model never saw."
        if pressure is not None:
            if not np.isfinite(pressure):
                raise ValueError("pressure must be finite")
            p_score = float(self.pressure_model(np.column_stack([[pressure], x[:, 1:]]))[0])
            verdict, why = decide(alert, p_score >= 0.5, self.roles[name], float(u.support[0]), float(s.stability[0]))
        pack = lambda v: dict(zip(FEATURES, map(float, v[0]), strict=True))
        flips = bool(s.flipped[0])
        return AuditReport(
            reference=self.reference_name, alert=alert, score=float(e.score[0]), reason=name,
            direction="towards leak" if up else "away from leak", attributions=pack(e.blend), shap=pack(e.shap),
            lime=pack(e.lime), shap_share=float(e.shap_share[0]),
            bounds={f: [float(u.low[0, j]), float(u.high[0, j])] for j, f in enumerate(FEATURES)},
            stability=float(s.stability[0]), reason_flips=flips,
            flip_edit=[float(v) for v in s.witness[0]] if flips else None, support=float(u.support[0]),
            causal_role=self.roles[name], pressure_cutoff=cutoff,
            pressure=None if pressure is None else float(pressure), pressure_score=p_score, verdict=verdict, why=why,
        )


def audit_cycle(cycle_id: int, reference: str = "matched", flow_gain: float = 0.0, pressure_shift: float = 0.0,
                cycles: Cycles | None = None, refits: int = 128) -> AuditReport:
    """Audit one recorded cycle with models that never saw its rig settings."""
    c = cycles if cycles is not None else load_cycles()
    hit = np.flatnonzero(c.ids == cycle_id)
    if not len(hit):
        raise KeyError(f"cycle {cycle_id} does not exist (1 to {len(c)})")
    i = int(hit[0])
    x = c.X[i].copy()
    x[0] *= 1 + flow_gain / 100
    return Crosscheck(c, int(c.fold[i]), reference, refits).audit(x, float(c.pressure[i] + pressure_shift))
