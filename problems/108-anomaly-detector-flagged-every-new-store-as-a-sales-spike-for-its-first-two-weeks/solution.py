"""Exponential moving average baseline that started at zero and flagged every new store.

The sales anomaly detector kept an exponential moving average (EMA) of each
store's daily revenue and alerted when a day exceeded 1.5x that baseline. The
EMA started at 0, so for a new store it crept up from zero and the store's
perfectly normal sales looked like a spike for its first ~11 days, burying
real alerts under noise every time stores opened. The fix applies the
standard bias correction (divide by 1 - decay^n) so the baseline is an
unbiased average from day one, and waits for a few days of history before
alerting at all.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

SMOOTHING = 0.1                # weight of the newest day in the EMA
SPIKE_RATIO = 1.5              # alert when a day is 50% above the baseline
MIN_HISTORY_DAYS = 3           # one or two days are not a baseline
DAILY_NOISE = 0.10             # normal day-to-day variation, +/-10%


class NaiveEmaDetector:
    """Original detector: EMA initialised to zero, no correction."""

    def __init__(self, smoothing: float = SMOOTHING):
        self.smoothing = smoothing
        self.baseline = 0.0

    def observe(self, revenue: float) -> bool:
        """Return True if today's revenue is a spike, then fold it into the baseline."""
        # Bug: on day one the baseline is 0, so any sales at all look like a spike.
        is_spike = revenue > SPIKE_RATIO * self.baseline
        self.baseline = self.smoothing * revenue + (1 - self.smoothing) * self.baseline
        return is_spike


class BiasCorrectedEmaDetector:
    """Fixed detector: bias-corrected EMA plus a short warm-up."""

    def __init__(self, smoothing: float = SMOOTHING):
        if not 0 < smoothing <= 1:
            raise ValueError("smoothing must be in (0, 1]")
        self.smoothing = smoothing
        self.raw_average = 0.0
        self.days_seen = 0

    def baseline(self) -> float | None:
        """Unbiased baseline, or None before any data.

        A zero-started EMA after n days only carries 1 - (1 - smoothing)^n of
        the total weight; dividing by that restores a proper weighted average.
        """
        if self.days_seen == 0:
            return None
        weight_seen = 1 - (1 - self.smoothing) ** self.days_seen
        return self.raw_average / weight_seen

    def observe(self, revenue: float) -> bool:
        """Return True if today's revenue is a spike, then fold it into the baseline."""
        current = self.baseline()
        is_spike = False
        # Only judge a day once there is enough history to compare it with.
        if current is not None and self.days_seen >= MIN_HISTORY_DAYS:
            is_spike = revenue > SPIKE_RATIO * current
        self.raw_average = self.smoothing * revenue + (1 - self.smoothing) * self.raw_average
        self.days_seen += 1
        return is_spike


@dataclass
class StoreHistory:
    """Daily revenue of one store, and the day (if any) of a real anomaly."""
    revenues: list[float]
    real_spike_day: int | None


def new_store_history(rng: random.Random, days: int, typical_revenue: float,
                      real_spike_day: int | None) -> StoreHistory:
    """A store from its opening day: steady sales with noise, optionally one real spike."""
    revenues = []
    for day in range(days):
        revenue = typical_revenue * rng.uniform(1 - DAILY_NOISE, 1 + DAILY_NOISE)
        if day == real_spike_day:
            revenue *= 2   # e.g. a pricing error that sold stock at a loss
        revenues.append(revenue)
    return StoreHistory(revenues, real_spike_day)


@dataclass
class AlertSummary:
    false_alerts: int
    real_spikes_caught: int
    last_false_alert_day: int | None


def run_detector(detector_class, stores: list[StoreHistory]) -> AlertSummary:
    """Feed every store's days through its own detector and tally alerts."""
    false_alerts = 0
    caught = 0
    last_false_day = None
    for store in stores:
        detector = detector_class()
        for day, revenue in enumerate(store.revenues):
            if not detector.observe(revenue):
                continue
            if day == store.real_spike_day:
                caught += 1
            else:
                false_alerts += 1
                last_false_day = day if last_false_day is None else max(last_false_day, day)
    return AlertSummary(false_alerts, caught, last_false_day)


def opening_wave(seed: int, store_count: int = 20, days: int = 60) -> list[StoreHistory]:
    """New stores opening in one quarter; store 0 has a real spike on day 30."""
    rng = random.Random(seed)
    stores = []
    for index in range(store_count):
        typical = rng.uniform(5_000, 20_000)
        spike_day = 30 if index == 0 else None
        stores.append(new_store_history(rng, days, typical, spike_day))
    return stores
