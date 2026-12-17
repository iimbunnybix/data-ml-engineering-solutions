"""Choose a sales forecast without rewarding forecasts that are too low.

A food retailer compared forecast models by their average percentage error
(MAPE). A forecast that is too low can be wrong by at most 100 percent, one
that is too high by any amount, so this measure prefers models that guess low.
The "best" model ordered too little and shelves were empty. This version
compares models by total error divided by total sales (WAPE) and refuses
models whose forecasts are clearly too low or too high in total.
"""
from __future__ import annotations

# A model may be off by at most this share of total sales, in either direction.
MAX_BIAS = 0.10


class NoAcceptableModel(Exception):
    """Every model forecasts clearly too much or too little."""


def check_same_length(actual: list[float], forecast: list[float]) -> None:
    """Each forecast must belong to exactly one real value."""
    if len(actual) != len(forecast):
        raise ValueError(f"{len(actual)} actual values but {len(forecast)} forecasts")


def total_sales(actual: list[float]) -> float:
    """Sum of real sales; the measures below divide by it, so it must not be zero."""
    total = sum(actual)
    if total <= 0:
        raise ValueError("cannot judge a forecast without any sales")
    return total


def mean_percentage_error(actual: list[float], forecast: list[float]) -> float:
    """MAPE, the original measure: average of |error| / actual over all days.

    Days without sales must be skipped, because dividing by zero is impossible.
    """
    check_same_length(actual, forecast)
    errors = []
    for real, predicted in zip(actual, forecast):
        if real > 0:
            errors.append(abs(predicted - real) / real)
    if not errors:
        raise ValueError("cannot judge a forecast without any sales")
    return sum(errors) / len(errors)


def weighted_error(actual: list[float], forecast: list[float]) -> float:
    """WAPE: sum of all errors divided by total sales.

    One missed unit counts the same on a quiet day and on a busy day, so
    guessing low no longer looks good.
    """
    check_same_length(actual, forecast)
    absolute_errors = 0.0
    for real, predicted in zip(actual, forecast):
        absolute_errors += abs(predicted - real)
    return absolute_errors / total_sales(actual)


def bias(actual: list[float], forecast: list[float]) -> float:
    """Share by which the forecast total is too high (positive) or too low (negative)."""
    check_same_length(actual, forecast)
    return (sum(forecast) - sum(actual)) / total_sales(actual)


def naive_choose_model(actual: list[float], forecasts: dict[str, list[float]]) -> str:
    """Original choice: the model with the lowest average percentage error."""
    def error_of(model: str) -> float:
        return mean_percentage_error(actual, forecasts[model])
    return min(forecasts, key=error_of)


def choose_model(actual: list[float], forecasts: dict[str, list[float]],
                 max_bias: float = MAX_BIAS) -> str:
    """Fixed choice: drop models that are too low or too high in total, then compare WAPE.

    The bias check comes first because WAPE alone can still prefer a slightly
    low forecast when sales have a few very good days.
    """
    errors: dict[str, float] = {}
    for model, forecast in forecasts.items():
        if abs(bias(actual, forecast)) <= max_bias:
            errors[model] = weighted_error(actual, forecast)
    if not errors:
        raise NoAcceptableModel(f"no model is within {max_bias:.0%} of total sales")
    return min(errors, key=errors.__getitem__)
