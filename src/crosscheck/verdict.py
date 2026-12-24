"""Turn two votes and a tested reason into one instruction for an engineer."""
from __future__ import annotations

from .causal import CONTEXT_ONLY, WEAK

PUMP = "Inspect the pump"
INSTRUMENTS = "Check the instruments first"
REVIEW = "Send for manual review"
CLEAR = "No leak action"
MIN_SUPPORT, MIN_STABILITY = 0.90, 0.95


def decide(flow_vote: bool, pressure_vote: bool, role: str, support: float, stability: float) -> tuple[str, str]:
    if flow_vote != pressure_vote:
        return INSTRUMENTS, "The withheld pressure gauge disagrees with the alarm. One of the two readings is wrong."
    if not flow_vote:
        return CLEAR, "Both models vote no leak."
    if role in (WEAK, CONTEXT_ONLY):
        return REVIEW, "Both models vote leak, but the stated reason mostly tracks the operating condition."
    if support < MIN_SUPPORT or stability < MIN_STABILITY:
        return REVIEW, "Both models vote leak, but the stated reason does not survive testing."
    return PUMP, "Both models vote leak and the reason survives testing."
