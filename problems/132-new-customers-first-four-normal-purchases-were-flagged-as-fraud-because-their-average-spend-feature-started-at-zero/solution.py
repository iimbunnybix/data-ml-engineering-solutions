"""Bias-correct an exponential moving average so new customers' "typical spend" is not near zero.

A fraud rule flags a card payment that is more than 3x the customer's typical
spend, where typical spend is an exponential moving average (EMA) of past
payments. The EMA started at 0, and with a smoothing factor of 0.1 it takes many
payments to climb up to the real level, so a brand-new customer paying the same
amount every time was flagged on each of their first four payments. The fix
divides the EMA by (1 - decay^n), which removes the pull towards the zero start,
and treats "no history yet" as unknown instead of as 0.
"""
from __future__ import annotations

from dataclasses import dataclass

SMOOTHING = 0.1             # weight of the newest payment in the average
DECAY = 1.0 - SMOOTHING     # weight kept by the old average on each update
FLAG_MULTIPLE = 3.0         # flag payments above 3x the typical spend


@dataclass
class SpendState:
    """What the feature store keeps per customer."""

    ema: float = 0.0        # the raw moving average, started at zero
    payments_seen: int = 0


def update(state: SpendState, amount: float) -> None:
    """Fold one payment into the moving average."""
    state.ema = DECAY * state.ema + SMOOTHING * amount
    state.payments_seen += 1


def naive_typical_spend(state: SpendState) -> float:
    """Original feature: the raw EMA, which is biased towards its starting value 0."""
    return state.ema


def typical_spend(state: SpendState) -> float | None:
    """Bias-corrected EMA, or None when the customer has no payments yet.

    After n updates from a zero start, the weights on real payments add up to
    only 1 - DECAY**n; dividing by that sum turns the raw EMA into a proper
    weighted average (e.g. constant payments of 100 give exactly 100).
    """
    if state.payments_seen == 0:
        return None
    weight_on_real_payments = 1.0 - DECAY ** state.payments_seen
    return state.ema / weight_on_real_payments


def naive_is_suspicious(state: SpendState, amount: float) -> bool:
    """Original rule on the raw feature: a zero average makes everything look big."""
    return amount > FLAG_MULTIPLE * naive_typical_spend(state)


def is_suspicious(state: SpendState, amount: float) -> bool:
    """Flag a payment far above the customer's typical spend.

    With no history this rule has nothing to compare against, so it does not
    flag; new customers are covered by other checks (device, velocity, address).
    """
    typical = typical_spend(state)
    if typical is None:
        return False
    return amount > FLAG_MULTIPLE * typical


def flagged_payment_numbers(amounts: list[float], use_fix: bool) -> list[int]:
    """Score a customer's payments in order; return the 1-based numbers that were flagged."""
    state = SpendState()
    flagged = []
    for number, amount in enumerate(amounts, start=1):
        # Each payment is scored against history BEFORE it, then added to it.
        suspicious = is_suspicious(state, amount) if use_fix else naive_is_suspicious(state, amount)
        if suspicious:
            flagged.append(number)
        update(state, amount)
    return flagged
