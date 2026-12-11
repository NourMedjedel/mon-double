import csv
from types import SimpleNamespace

import pytest

from mon_double.reference_tables import BANDS, TABLE_TITLE, compare_men7, read_men7


def reference_csv(path, *, title_year="2023", duplicate=False):
    rows = [
        [f"MEN7 - Population des ménages par sexe, âge et mode de cohabitation en {title_year}"],
        ["France entière"],
        [],
        [TABLE_TITLE],
        ["Mode de cohabitation", "Personnes vivant seules", "Ensemble"],
    ]
    for ages in BANDS.values():
        rows.extend([age, "200", "1000"] for age in ages)
    if duplicate:
        rows.append(["25 à 29 ans", "200", "1000"])
    rows.extend(
        [
            ["Ensemble", "2400", "12000"],
            [],
            ["MEN7 - Âge quinquennal - Sexe : Hommes"],
            ["25 à 29 ans", "80", "500"],
        ]
    )
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream, delimiter=";").writerows(rows)


def test_only_the_both_sexes_table_is_read_without_double_counting(tmp_path):
    path = tmp_path / "reference.csv"
    reference_csv(path)
    values = read_men7(path)
    assert values["25 à 29 ans"] == {"alone": 200, "total": 1000}
    assert len(values) == 12


@pytest.mark.parametrize("options", [{"title_year": "2022"}, {"duplicate": True}])
def test_changed_vintage_or_ambiguous_official_rows_require_review(tmp_path, options):
    path = tmp_path / "reference.csv"
    reference_csv(path, **options)
    with pytest.raises(ValueError):
        read_men7(path)


def test_all_ten_broad_marginals_match_with_only_source_rounding_tolerance(tmp_path):
    path = tmp_path / "reference.csv"
    reference_csv(path)
    reference = read_men7(path)

    def compare(profile):
        per_band = 200 if profile.cohabitation is not None else 1000
        total = len(BANDS[profile.age_band.value]) * per_band
        return SimpleNamespace(matching=SimpleNamespace(sum_w=total + 0.1))

    report = compare_men7(SimpleNamespace(compare=compare), reference)
    assert len(report["checks"]) == 10
    assert all(check["passed"] for check in report["checks"].values())
    wrong = SimpleNamespace(compare=lambda _p: SimpleNamespace(matching=SimpleNamespace(sum_w=100)))
    with pytest.raises(ValueError, match="official marginal"):
        compare_men7(wrong, reference)
