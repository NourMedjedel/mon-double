"""Finite public output policy on invented populations, never private source records."""

import json

from mon_double.public_cards import catalogue, public_rate, secondary_suppression, strong
from mon_double.weights import WeightSummary


def cell(cohabitation, count, region="national"):
    return {
        "age_band": "30_39",
        "cohabitation": cohabitation,
        "activity": "employed_salaried",
        "education": "higher",
        "housing": "tenant",
        "commute": "public_transit",
        "raw_n": count,
        "sum_w": count * 10.0,
        "sum_w2": count * 100.0,
        "region": region,
    }


def test_stronger_support_and_complement_are_both_required():
    assert strong(WeightSummary(500, 5000, 50000))
    assert not strong(WeightSummary(499, 5000, 50000))
    assert not strong(WeightSummary(500, 4999, 50000))
    assert not strong(WeightSummary(500, 5000, 100000))
    assert public_rate([cell("alone", 500)], [cell("other_household", 1000)]) == [33.3, "eq"]
    assert public_rate([cell("alone", 1000)], [cell("other_household", 90)]) is None


def test_one_hidden_child_gets_complementary_suppression():
    rows = [cell("alone", 1000), cell("couple_without_children", 1000), cell("other_household", 90)]
    visible = secondary_suppression(rows, {0, 1})
    assert len(visible) == 1
    assert 2 not in visible
    # The previously demonstrated parent-minus-rest attack cannot have both visible children.
    assert len(set(range(3)) - visible) == 2


def test_geographic_parent_also_gets_complementary_suppression():
    rows = [cell("alone", 1000, "11"), cell("alone", 1200, "52"), cell("alone", 90, "94")]
    visible = secondary_suppression(rows, {0, 1})
    assert visible == {1}


def test_catalogue_contains_only_rounded_visible_cards_not_weight_moments():
    rows = [cell("alone", 1200), cell("couple_without_children", 900), cell("other_household", 20)]
    result = catalogue(rows, [], {})
    serialized = json.dumps(result)
    assert "30_39|alone|employed_salaried|higher|tenant|public_transit" in result["profiles"]
    assert (
        "30_39|other_household|employed_salaried|higher|tenant|public_transit"
        not in result["profiles"]
    )
    assert all(f'"{key}"' not in serialized for key in ("raw_n", "sum_w", "sum_w2", "effective_n"))
