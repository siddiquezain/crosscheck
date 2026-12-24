# Data

`cycles.csv` has one row per 60-second cycle, 2,205 in total, derived from:

> N. Helwig, E. Pignanelli, A. Schütze (2015). *Condition monitoring of hydraulic systems.* UCI Machine Learning Repository. https://doi.org/10.24432/C5CW21. Licensed CC BY 4.0.

| Column | Meaning |
|---|---|
| `flow_load`, `flow_idle` | Mean of FS1 over seconds 12 to 19 and 2 to 8, L/min |
| `temperature`, `motor_power`, `pressure` | Mean of TS1 (°C), EPS1 (W) and PS1 (bar) over seconds 12 to 19 |
| `leak_grade` | Internal pump leakage: 0 none, 1 weak, 2 severe |
| `settling` | 1 when the rig had not yet reached stable conditions |
| `cooler`, `valve`, `accumulator` | Component condition set for that cycle |

The averaging is our adaptation. The raw archive is not redistributed here.
