"""Regenerates every number quoted in the README, deck and video.

    python scripts/benchmark.py        writes results/results.json and results/RESULTS.md
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from crosscheck.causal import causal_factors
from crosscheck.data import load_cycles
from crosscheck.explain import explain, signed_leader
from crosscheck.models import LinearModel
from crosscheck.reference import REFERENCES
from crosscheck.stress import STEP, stress
from crosscheck.uncertainty import Refits

c = load_cycles()
n, folds = len(c), np.unique(c.fold)
out = {"cycles": n, "leaking": int(c.leaking.sum()), "healthy": int((~c.leaking).sum())}


def split(groups):
    for g in np.unique(groups):
        yield np.flatnonzero(groups == g), np.flatnonzero(groups != g)


# 1. models on held-out settings
flow, press, models = np.zeros(n), np.zeros(n), {}
Z = np.column_stack([c.pressure, c.X[:, 1:]])
for f, (te, tr) in enumerate(split(c.fold)):
    models[f] = LinearModel.fit(c.X[tr], c.leaking[tr]), LinearModel.fit(Z[tr], c.leaking[tr])
    flow[te], press[te] = models[f][0](c.X[te]), models[f][1](Z[te])
alert = flow >= 0.5
out["flow_model_errors"] = int((alert != c.leaking).sum())
out["alerts"] = int(alert.sum())

# 2. does the reason survive? by reference and challenge size
out["stability"] = {}
for name, make in REFERENCES.items():
    row = {}
    for size in (1, 5):
        flips = np.zeros(n, bool)
        for f, (te, tr) in enumerate(split(c.fold)):
            ref = make().fit(c.X[tr], ~c.leaking[tr])
            flips[te] = stress(models[f][0], c.X[te], ref, size=size).flipped
        row[f"alert_flips_x{size}"], row[f"no_leak_flips_x{size}"] = int(flips[alert].sum()), int(flips[~alert].sum())
    top, support = np.zeros(n, int), np.zeros(n)
    for f, (te, tr) in enumerate(split(c.fold)):
        ref = make().fit(c.X[tr], ~c.leaking[tr])
        top[te] = explain(models[f][0], c.X[te], ref(c.X[te])).leader
        boot = Refits(LinearModel.fit, make, c.X[tr], c.leaking[tr], ~c.leaking[tr], (c.valve * 1000 + c.accumulator)[tr])
        support[te] = boot.support(c.X[te], top[te]).support
    row["flow_leads_share_of_alerts"] = float(np.mean(top[alert] == 1))
    row["alerts_under_90pct_support"] = int((support[alert] < 0.9).sum())
    row["cycle_1727_support"] = float(support[1726])
    out["stability"][name] = row

# 3. attribution methods: fidelity (predicting held-out partial removals) and robustness, alerts only
rng = np.random.default_rng(7)
removal = rng.uniform(0, 1, (48, 3))
out["methods"] = {}
for name in ("average", "matched"):
    acc = {}
    for f, (te, tr) in enumerate(split(c.fold)):
        te = te[alert[te]]
        ref, model = REFERENCES[name]().fit(c.X[tr], ~c.leaking[tr]), models[f][0]

        def methods(X, model=model, ref=ref):
            e = explain(model, X, ref(X))
            drop = np.stack([e.score - model(np.where(np.arange(3) == j, e.reference, X)) for j in range(3)], 1)
            return {"SHAP": e.shap, "LIME": e.lime, "Occlusion": drop, "Adaptive SHAP+LIME": e.blend}, e

        base, e = methods(c.X[te])
        true = np.stack([e.score - model(c.X[te] - r * (c.X[te] - e.reference)) for r in removal], 1)
        for k, v in base.items():
            acc.setdefault(k, {"err": [], "flip": []})["err"].append(np.abs(true - v @ removal.T).mean(1))
        flips = {k: np.zeros(len(te), bool) for k in base}
        for edit in np.array(np.meshgrid(*[[-1, 0, 1]] * 3)).reshape(3, -1).T:
            moved, em = methods(c.X[te] + edit * STEP)
            for k in base:
                flips[k] |= (em.score >= 0.5) & (signed_leader(moved[k]) != signed_leader(base[k]))
        for k in base:
            acc[k]["flip"].append(flips[k])
    out["methods"][name] = {k: {"fidelity_error": float(np.concatenate(v["err"]).mean()),
                                "alert_flips": int(np.concatenate(v["flip"]).sum())} for k, v in acc.items()}

# 4. five standard models, seen and unseen cooler regimes
zoo = {
    "Logistic regression": lambda: None,
    "Neural network": lambda: make_pipeline(StandardScaler(), MLPClassifier((32, 16), max_iter=800, random_state=0)),
    "SVM (RBF)": lambda: make_pipeline(StandardScaler(), SVC(probability=True, C=10, random_state=0)),
    "Gradient boosting": lambda: GradientBoostingClassifier(random_state=0),
    "Random forest": lambda: RandomForestClassifier(200, min_samples_leaf=5, random_state=0, n_jobs=-1),
}
out["models"] = {}
for name, make_model in zoo.items():
    row = {}
    for label, groups in (("grouped", c.fold), ("unseen_cooler", c.cooler)):
        score, fl = np.zeros(n), {"average": np.zeros(n, bool), "matched": np.zeros(n, bool)}
        for te, tr in split(groups):
            m = make_model()
            if m is None:
                predict = LinearModel.fit(c.X[tr], c.leaking[tr])
            else:
                m.fit(c.X[tr], c.leaking[tr].astype(int))
                predict = lambda x, m=m: m.predict_proba(x)[:, 1]
            score[te] = predict(c.X[te])
            if label == "grouped":
                for r in fl:
                    fl[r][te] = stress(predict, c.X[te], REFERENCES[r]().fit(c.X[tr], ~c.leaking[tr])).flipped
        a = score >= 0.5
        row[f"{label}_errors"] = int((a != c.leaking).sum())
        if label == "grouped":
            row["alerts"] = int(a.sum())
            row["flips_average"], row["flips_matched"] = int(fl["average"][a].sum()), int(fl["matched"][a].sum())
    out["models"][name] = row

# 5. what leakage does to each sensor
out["causal"] = [f.as_dict() for f in causal_factors(c)]

# 6. sending the engineer to the right place when a meter lies
out["meter_errors"] = {}
for label, gain, shift in (("no error", 0, 0), ("flow meter reads 1% low", -1, 0), ("flow meter reads 2% low", -2, 0),
                           ("flow meter reads 3% low", -3, 0), ("flow 4% low and pressure 0.5 bar low", -4, -0.5),
                           ("flow 4% high and pressure 0.5 bar high", 4, 0.5)):
    q, p = np.zeros(n, bool), np.zeros(n, bool)
    for f, (te, _) in enumerate(split(c.fold)):
        x, z = c.X[te].copy(), Z[te].copy()
        x[:, 0] *= 1 + gain / 100
        z[:, 0] += shift
        q[te], p[te] = models[f][0](x) >= 0.5, models[f][1](z) >= 0.5
    h, k = ~c.leaking, c.leaking
    out["meter_errors"][label] = {
        "healthy_false_alarms_flow_only": int((q & h).sum()), "healthy_sent_to_pump": int((q & p & h).sum()),
        "healthy_sent_to_instruments": int(((q != p) & h).sum()), "leaking_sent_to_pump": int((q & p & k).sum()),
        "leaking_sent_to_instruments": int(((q != p) & k).sum()), "leaking_cleared": int((~q & ~p & k).sum())}

(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results/results.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

s, L = out["stability"], []
L += ["# Results", "", "Generated by `python scripts/benchmark.py`. All predictions are for rig settings held out of training.", "",
      f"## Does the reason survive? ({out['alerts']} leakage alerts)", "",
      "| Reference | Flips, standard challenge | Flips, 5x challenge | Under 90% retraining support | Flow leads |", "|---|---|---|---|---|"]
L += [f"| {k} | {v['alert_flips_x1']} | {v['alert_flips_x5']} | {v['alerts_under_90pct_support']} | {v['flow_leads_share_of_alerts']:.1%} |" for k, v in s.items()]
L += ["", "On no-leak calls the matched reference flips more often "
      f"({s['matched']['no_leak_flips_x1']} against {s['average']['no_leak_flips_x1']}): a healthy pump compared with healthy pumps has nothing to explain. "
      "Crosscheck therefore reports a leading reason only for alerts.", "",
      "## Attribution methods, alerts only", "", "| Method | Fidelity error, average ref. | Flips | Fidelity error, matched ref. | Flips |", "|---|---|---|---|---|"]
L += [f"| {k} | {out['methods']['average'][k]['fidelity_error']:.4f} | {out['methods']['average'][k]['alert_flips']} | {v['fidelity_error']:.4f} | {v['alert_flips']} |"
      for k, v in out["methods"]["matched"].items()]
L += ["", "Fidelity error is the mean absolute error when predicting 48 random partial removals. Lower is better. "
      "The matched reference is far more stable but scores worse here: it explains a much larger score change, "
      "and the curve in between is harder to approximate with one number per sensor.", "",
      "## Five standard models", "", "| Model | Errors | Errors, unseen cooler setting | Alert flips, average | Alert flips, matched |", "|---|---|---|---|---|"]
L += [f"| {k} | {v['grouped_errors']} | {v['unseen_cooler_errors']} | {v['flips_average']} | {v['flips_matched']} |" for k, v in out["models"].items()]
L += ["", "## What leakage does to each sensor, at matched settings", "", "| Sensor | Weak leak | Severe leak | Same direction | Shift from cooler setting | Role |", "|---|---|---|---|---|---|"]
L += [f"| {f['feature']} | {f['leak_effect']:+.3f} | {f['severe_effect']:+.3f} | {f['consistent']}/{f['settings']} | {f['condition_effect']:.3f} | {f['role']} |" for f in out["causal"]]
L += ["", "## When a meter is wrong (simulated)", "", "| Scenario | Healthy: false alarms, flow model alone | Healthy: sent to pump | Healthy: sent to instruments | Leaking: pump | Leaking: instruments | Leaking: cleared |", "|---|---|---|---|---|---|---|"]
L += [f"| {k} | " + " | ".join(str(x) for x in v.values()) + " |" for k, v in out["meter_errors"].items()]
(ROOT / "results/RESULTS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
