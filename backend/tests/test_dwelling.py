import pytest

from mon_double.dwelling import dwelling_rates


def rows(counts):
    return {
        str(index): {"raw_n": count, "sum_w": count * 10, "sum_w2": count * 100}
        for index, count in enumerate(counts, 1)
    }


def test_three_bands_include_all_other_dwellings_and_only_public_rates():
    assert dwelling_rates(rows([2000, 1000, 125, 125, 125, 125])) == {
        "house": [57.1, "eq"],
        "flat": [28.6, "eq"],
        "other": [14.3, "eq"],
    }


@pytest.mark.parametrize("counts", [[2000, 1000, 100, 100, 100, 100], [1000, 10, 5, 5, 5, 5]])
def test_primary_or_complement_failure_withholds_siblings_and_parent_residual(counts):
    assert dwelling_rates(rows(counts)) == {}


def test_unexpected_or_absent_source_codes_stop_export():
    with pytest.raises(ValueError):
        dwelling_rates(rows([2000] * 5))
    with pytest.raises(ValueError):
        dwelling_rates(rows([2000] * 7))
