import pytest

from mon_double.contracts import Profile
from mon_double.portrait import build_card, percentage_metric, supported
from mon_double.weights import WeightSummary


@pytest.mark.parametrize(
    "numerator,denominator,value,operator",
    [
        (1, 100000, 0.1, "lt"),
        (49, 100000, 0.1, "lt"),
        (99, 100000, 0.1, "lt"),
        (100, 100000, 0.1, "eq"),
        (150, 100000, 0.2, "eq"),
        (99900, 100000, 99.9, "eq"),
        (99999, 100000, 99.9, "gt"),
    ],
)
def test_extreme_rates_are_bounds_instead_of_zero_or_one_hundred(
    numerator, denominator, value, operator
):
    metric = percentage_metric(numerator, denominator)
    assert metric.value == value
    assert metric.operator == operator
    assert metric.rounding == ("one_decimal_half_up" if operator == "eq" else "threshold_bound")


@pytest.mark.parametrize("numerator", [0, -1, 100, 101])
def test_zero_full_or_invalid_matching_population_never_produces_a_metric(numerator):
    with pytest.raises(ValueError):
        percentage_metric(numerator, 100)


@pytest.mark.parametrize(
    "summary,expected",
    [
        (WeightSummary(100, 500, 2500), True),
        (WeightSummary(99, 500, 2500), False),
        (WeightSummary(100, 499.99, 2499), False),
        (WeightSummary(100, 500, 2500.01), False),
        (WeightSummary(0, 0, 0), False),
    ],
)
def test_each_local_support_guard_and_boundary(summary, expected):
    assert supported(summary) is expected


def card_for(count, *, denominator=2000):
    return build_card(
        Profile(age_band="30_39"),
        WeightSummary(count, count, count),
        WeightSummary(denominator - count, denominator - count, denominator - count),
        WeightSummary(denominator, denominator, denominator),
        "test-only-release",
        real=True,
    )


def test_both_matching_and_complementary_populations_need_support():
    assert card_for(1000).status == "ready"
    assert card_for(90).status == "suppressed"
    assert card_for(1910).status == "suppressed"
    assert card_for(500, denominator=999).status == "suppressed"


def test_suppressed_value_does_not_enter_evidence_hash_or_output():
    first, second = card_for(10), card_for(20)
    assert first.metric is None and second.metric is None
    assert first.evidence_id == second.evidence_id
    assert "metric" not in first.model_dump(exclude_none=True)


def test_thresholds_alone_do_not_prevent_differencing_so_public_mode_stays_blocked():
    # Toy populations with unit weights: a hidden cell of 90 sits inside 1,000.
    parent, rest, hidden = card_for(1000), card_for(910), card_for(90)
    assert parent.metric is not None and rest.metric is not None
    assert hidden.metric is None
    # Publishing both rounded percentages still bounds the hidden small cell.
    residual = parent.metric.value - rest.metric.value
    assert residual == 4.5
    assert (residual - 0.1) / 100 * 2000 < 90 < (residual + 0.1) / 100 * 2000
