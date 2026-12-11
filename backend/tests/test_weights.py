import csv
from math import isclose
from pathlib import Path

import pytest

from mon_double.weights import summarize_weights

FIXTURE = Path(__file__).resolve().parents[2] / "data/fixtures/weighted_profiles.csv"


def test_hand_calculated_fractional_fixture():
    with FIXTURE.open(newline="") as stream:
        weights = [float(row["weight"]) for row in csv.DictReader(stream)]
    summary = summarize_weights(weights)
    assert summary.raw_n == 6
    assert summary.sum_w == 6.25
    assert summary.sum_w2 == 8.6875
    assert isclose(summary.effective_n, 39.0625 / 8.6875)


def test_empty_summary():
    summary = summarize_weights([])
    assert (summary.raw_n, summary.sum_w, summary.sum_w2, summary.effective_n) == (0, 0, 0, 0)


@pytest.mark.parametrize("bad", [0, -1, float("nan"), float("inf"), -float("inf")])
def test_invalid_weight_blocks_calculation(bad):
    with pytest.raises(ValueError):
        summarize_weights([1.25, bad])


def test_weight_scaling_preserves_effective_sample_size():
    summary = summarize_weights([0.25, 0.5, 1.25])
    scaled = summarize_weights([2.5, 5, 12.5])
    assert scaled.sum_w == 10 * summary.sum_w
    assert isclose(scaled.effective_n, summary.effective_n)


def test_order_independence():
    assert summarize_weights([0.5, 1.25, 0.75]) == summarize_weights([0.75, 1.25, 0.5])


@pytest.mark.parametrize("weights", [[1e308, 1e308], [1e-300]])
def test_unrepresentable_totals_fail_closed(weights):
    with pytest.raises(ValueError):
        summarize_weights(weights)
