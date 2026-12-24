"""The browser engine must give the same answers as the Python package."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from crosscheck.audit import Crosscheck
from crosscheck.data import load_cycles

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_browser_engine_matches_python(tmp_path):
    data = tmp_path / "data.json"
    with open(data, "w", encoding="utf-8") as f:
        subprocess.run([sys.executable, str(ROOT / "scripts/build_dashboard.py"), "--data"], stdout=f, check=True)
    c = load_cycles()
    cases = [dict(cycle=i, reference=r, gain=g, shift=s) for i in (1727, 304, 551, 713, 2000, 211, 5, 1100, 640)
             for r in ("average", "matched") for g, s in ((0, 0), (-3, 0), (4, 0.5))]
    js = f"const {{createEngine}}=require({json.dumps(str(ROOT / 'web/engine.js'))});" \
         f"const e=createEngine(require({json.dumps(str(data))}));console.log(JSON.stringify({json.dumps(cases)}.map(o=>e.audit(o))))"
    theirs = json.loads(subprocess.run(["node", "-e", js], capture_output=True, check=True, text=True).stdout)
    models = {}
    for o, t in zip(cases, theirs, strict=True):
        i = o["cycle"] - 1
        key = int(c.fold[i]), o["reference"]
        models.setdefault(key, Crosscheck(c, *key))
        x = c.X[i].copy()
        x[0] *= 1 + o["gain"] / 100
        p = models[key].audit(x, float(c.pressure[i] + o["shift"]))
        assert (t["reason"], t["verdict"], t["role"]) == (p.reason, p.verdict, p.causal_role), o
        np.testing.assert_allclose([t["score"], t["stability"], t["support"], t["cutoff"], t["pressureScore"], *t["blend"]],
                                   [p.score, p.stability, p.support, p.pressure_cutoff, p.pressure_score, *p.attributions.values()], atol=2e-6)
        np.testing.assert_allclose(np.ravel(t["bounds"]), np.ravel(list(p.bounds.values())), atol=1e-4)  # ties in temperature
