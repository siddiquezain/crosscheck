"""python -m crosscheck 1727 [--reference average] [--flow-gain -3] [--pressure-shift 0]"""
import argparse
import json

from .audit import audit_cycle

p = argparse.ArgumentParser(prog="crosscheck", description="Audit one recorded cycle")
p.add_argument("cycle", type=int)
p.add_argument("--reference", choices=["average", "healthy", "matched"], default="matched")
p.add_argument("--flow-gain", type=float, default=0.0, help="simulated flow-meter error, percent")
p.add_argument("--pressure-shift", type=float, default=0.0, help="simulated pressure-gauge error, bar")
a = p.parse_args()
print(json.dumps(audit_cycle(a.cycle, a.reference, a.flow_gain, a.pressure_shift).as_dict(), indent=2))
