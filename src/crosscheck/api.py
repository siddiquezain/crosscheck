"""HTTP API. Run: uvicorn crosscheck.api:app"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .audit import Crosscheck
from .causal import causal_factors
from .data import load_cycles

app = FastAPI(title="Crosscheck", version=__version__, description="Audits the reason behind a hydraulic leakage alarm.")
Reference = Literal["average", "healthy", "matched"]


class Readings(BaseModel):
    flow: float = Field(description="Load minus idle flow, L/min", ge=0, le=20)
    temperature: float = Field(description="Oil temperature, deg C", ge=0, le=120)
    motor_power: float = Field(description="Motor power, W", ge=0, le=10000)
    pressure: float | None = Field(default=None, description="Withheld gauge, bar", ge=0, le=400)
    reference: Reference = "matched"


@lru_cache(maxsize=1)
def cycles():
    return load_cycles()


@lru_cache(maxsize=12)
def auditor(fold: int, reference: str) -> Crosscheck:
    return Crosscheck(cycles(), fold, reference)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__, "cycles": len(cycles())}


@app.get("/api/causal-factors")
def factors():
    return [f.as_dict() for f in causal_factors(cycles())]


@app.get("/api/cycles/{cycle_id}/audit")
def audit_recorded(cycle_id: int, reference: Reference = "matched",
                   flow_gain: float = Query(0, ge=-10, le=10), pressure_shift: float = Query(0, ge=-5, le=5)):
    c = cycles()
    if not 1 <= cycle_id <= len(c):
        raise HTTPException(404, f"cycle must be 1 to {len(c)}")
    i = cycle_id - 1
    x = c.X[i].copy()
    x[0] *= 1 + flow_gain / 100
    return auditor(int(c.fold[i]), reference).audit(x, float(c.pressure[i] + pressure_shift)).as_dict()


@app.post("/api/audit")
def audit_readings(r: Readings):
    return auditor(0, r.reference).audit([r.flow, r.temperature, r.motor_power], r.pressure).as_dict()


_site = Path(__file__).resolve().parents[2] / "docs"
if _site.is_dir():
    app.mount("/", StaticFiles(directory=_site, html=True), name="dashboard")
