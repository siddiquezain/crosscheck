"""Recorded hydraulic test-rig cycles and the grouped split used everywhere."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FEATURES = ("flow", "temperature", "motor_power")
LABELS = {"flow": "Flow", "temperature": "Oil temperature", "motor_power": "Motor power"}
UNITS = {"flow": "L/min", "temperature": "°C", "motor_power": "W"}
CONTEXT = 1  # index of oil temperature: the operating condition used for matching
DEFAULT_CSV = Path(__file__).resolve().parents[2] / "data" / "cycles.csv"


@dataclass(frozen=True)
class Cycles:
    """One row per 60-second rig cycle.

    X         flow (load window minus idle window), oil temperature, motor power
    pressure  the withheld gauge. The flow model never receives it.
    grade     0 none, 1 weak, 2 severe internal pump leakage (set by the experimenters)
    """

    ids: np.ndarray
    X: np.ndarray
    pressure: np.ndarray
    grade: np.ndarray
    cooler: np.ndarray
    valve: np.ndarray
    accumulator: np.ndarray
    fold: np.ndarray

    def __len__(self) -> int:
        return len(self.ids)

    @property
    def leaking(self) -> np.ndarray:
        return self.grade > 0

    @property
    def setting(self) -> np.ndarray:
        return self.cooler * 1_000_000 + self.valve * 1_000 + self.accumulator


def grouped_folds(valve: np.ndarray, accumulator: np.ndarray, k: int = 4) -> np.ndarray:
    """Hold out whole valve and accumulator settings, never individual cycles."""
    v = np.searchsorted(np.unique(valve), valve)
    a = np.searchsorted(np.unique(accumulator), accumulator)
    return (v + a) % k


def load_cycles(path: str | Path = DEFAULT_CSV) -> Cycles:
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    col = lambda name, kind=float: np.array([kind(r[name]) for r in rows])
    valve, accumulator = col("valve", int), col("accumulator", int)
    X = np.stack([col("flow_load") - col("flow_idle"), col("temperature"), col("motor_power")], axis=1)
    return Cycles(
        ids=col("cycle", int), X=X, pressure=col("pressure"), grade=col("leak_grade", int),
        cooler=col("cooler", int), valve=valve, accumulator=accumulator,
        fold=grouped_folds(valve, accumulator),
    )
