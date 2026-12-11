"""Offline weight validation; this does not authorize publishing any estimate."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, isfinite


@dataclass(frozen=True)
class WeightSummary:
    raw_n: int
    sum_w: float
    sum_w2: float

    @property
    def effective_n(self) -> float:
        """Kish diagnostic, not design-based uncertainty or a publication guarantee."""
        return (self.sum_w / self.sum_w2) * self.sum_w if self.sum_w2 else 0.0


def summarize_weights(weights: Iterable[float]) -> WeightSummary:
    """Retain fractional precision; reject invalid data rather than silently dropping it."""
    values = tuple(float(value) for value in weights)
    if any(not isfinite(value) or value <= 0 for value in values):
        raise ValueError("Weights must be finite and strictly positive.")
    try:
        total = fsum(values)
        squares = fsum(value * value for value in values)
    except OverflowError as exc:
        raise ValueError("Weight totals exceed finite precision.") from exc
    if not isfinite(total) or not isfinite(squares) or (values and squares == 0):
        raise ValueError("Weight totals exceed finite precision.")
    return WeightSummary(len(values), total, squares)
