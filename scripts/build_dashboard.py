"""Builds the offline dashboard: web/ + fitted models + recorded cycles -> docs/index.html"""
import base64
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from crosscheck.audit import Crosscheck
from crosscheck.data import load_cycles
from crosscheck.explain import lime_weights, shap_weights


def payload() -> dict:
    c = load_cycles()
    pair = c.valve * 1000 + c.accumulator
    names = {int(p): i for i, p in enumerate(np.unique(pair))}
    model = lambda m: {"w": m.coef.tolist(), "b": m.intercept}
    folds = []
    for f in range(4):
        a = Crosscheck(c, f, "average")
        refits = [{**model(m), "mean": ref.value.tolist(), "times": np.bincount([names[int(g)] for g in drawn], minlength=16).tolist()}
                  for (m, ref), drawn in zip(a.refits.members, a.refits.draws, strict=True)]
        folds.append({"flow": model(a.flow_model), "pressure": model(a.pressure_model), "mean": a.reference.value.tolist(),
                      "roles": a.roles, "refits": refits})
    contrasts = []
    for s in np.unique(c.setting):
        here = c.setting == s
        d = c.X[here & (c.grade == 1)].mean(0) - c.X[here & (c.grade == 0)].mean(0)
        contrasts.append([round(float(v), 4) for v in d])
    rows = [[int(c.ids[i]), int(c.fold[i]), round(float(c.X[i, 0]), 9), float(c.X[i, 1]), float(c.X[i, 2]), float(c.pressure[i]),
             int(c.grade[i]), names[int(pair[i])], int(c.cooler[i])] for i in range(len(c))]
    return {"shap": shap_weights(3).tolist(), "lime": lime_weights(3).tolist(), "folds": folds, "rows": rows, "contrasts": contrasts,
            "results": json.loads((ROOT / "results/results.json").read_text(encoding="utf-8"))}


def build() -> Path:
    html = (ROOT / "web/index.html").read_text(encoding="utf-8")
    font = base64.b64encode((ROOT / "web/archivo.woff2").read_bytes()).decode()
    parts = {"/*FONT*/": font, "/*ENGINE*/": (ROOT / "web/engine.js").read_text(encoding="utf-8"),
             "/*APP*/": (ROOT / "web/app.js").read_text(encoding="utf-8"), "/*TOUR*/": (ROOT / "web/tour.js").read_text(encoding="utf-8"), "/*DATA*/null": json.dumps(payload(), separators=(",", ":"))}
    for key, value in parts.items():
        assert html.count(key) == 1, key
        html = html.replace(key, value)
    out = ROOT / "docs/index.html"
    out.write_text(html, encoding="utf-8")
    (ROOT / "docs/.nojekyll").touch()
    return out


if __name__ == "__main__":
    if "--data" in sys.argv:
        json.dump(payload(), sys.stdout)
    else:
        path = build()
        print(f"{path} {path.stat().st_size / 1024:.0f} KB")
