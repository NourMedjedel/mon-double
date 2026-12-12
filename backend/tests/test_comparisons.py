import duckdb
import pytest

from mon_double.comparisons import age_card, regional_card
from mon_double.contracts import Profile
from mon_double.normalization import DIMENSIONS
from mon_double.real_statistics import Comparison, NationalCube
from mon_double.regional_statistics import RegionalCube
from mon_double.weights import WeightSummary


def parquet(path, rows, *, regional=False):
    with duckdb.connect() as connection:
        names = (["region"] if regional else []) + list(DIMENSIONS)
        columns = ",".join(f"{name} VARCHAR" for name in names)
        connection.execute(
            f"CREATE TABLE sample ({columns}, raw_n BIGINT, sum_w DOUBLE, sum_w2 DOUBLE)"
        )
        marks = ",".join("?" for _ in range(len(names) + 3))
        connection.executemany(f"INSERT INTO sample VALUES ({marks})", rows)
        connection.execute("COPY sample TO ? (FORMAT PARQUET)", [str(path)])


@pytest.fixture
def cube(tmp_path):
    path = tmp_path / "national.parquet"
    rows = [
        ("30_39", "alone", "employed_salaried", "higher", "tenant", "car", 1200, 1200, 1200),
        (
            "30_39",
            "couple_with_children",
            "employed_salaried",
            "secondary",
            "owner",
            "car",
            800,
            800,
            800,
        ),
        (
            "50_64",
            "alone",
            "employed_salaried",
            "higher",
            "tenant",
            "public_transit",
            800,
            800,
            800,
        ),
        ("50_64", "couple_with_children", "retired", "secondary", "owner", None, 3200, 3200, 3200),
    ]
    parquet(path, rows)
    with NationalCube(path) as reader:
        yield reader


def test_age_characteristics_are_separate_from_other_selected_filters(cube):
    profile = Profile(age_band="30_39", education="higher", housing="owner")
    result = age_card(profile, cube, "synthetic-test-release")
    feature = result.features[0]
    assert feature.cohort_metric.value == 60
    assert feature.comparator_metric.value == 33.3
    assert feature.delta_points == 26.7
    assert "tous âges" in result.comparator_label
    assert result.age_label == "30–39 ans"
    assert cube.compare(profile).matching.raw_n == 0


def test_age_comparison_uses_same_employed_universe_for_both_rates(cube):
    result = age_card(Profile(age_band="30_39", education="higher", commute="car"), cube, "test")
    education, commute = result.features
    assert education.cohort_metric.value == 60
    assert education.comparator_metric.value == 71.4
    assert education.delta_points == -11.4
    assert "en emploi" in result.population_label
    assert commute.status == "suppressed"
    assert commute.cohort_metric is None and commute.comparator_metric is None
    assert commute.delta_points is None


def test_age_only_and_skipped_characteristic_have_no_invented_comparison(cube):
    assert age_card(Profile(age_band="30_39"), cube, "test").status == "not_applicable"
    with pytest.raises(ValueError):
        cube.characteristic(Profile(age_band="30_39"), "education", within_age=True)
    with pytest.raises(ValueError):
        cube.characteristic(Profile(age_band="30_39"), "arbitrary_sql", within_age=True)


def unit_comparison(n, total):
    return Comparison(
        WeightSummary(n, n, n),
        WeightSummary(total - n, total - n, total - n),
        WeightSummary(total, total, total),
    )


def test_regional_reader_and_card_compare_weighted_rates_not_matching_counts(tmp_path):
    path = tmp_path / "regions.parquet"
    rows = []
    # Region 11 has fewer matching observations, yet the highest weighted rate.
    for code, n, weight, squares, other_n, other_w, other_sq in [
        ("11", 100, 20000, 4000000, 900, 10000, 100000000 / 900),
        ("52", 900, 900, 900, 9100, 9100, 9100),
        ("01", 600, 600, 600, 1400, 1400, 1400),
    ]:
        rows.extend(
            [
                (
                    code,
                    "30_39",
                    "alone",
                    "employed_salaried",
                    "higher",
                    "tenant",
                    "car",
                    n,
                    weight,
                    squares,
                ),
                (
                    code,
                    "50_64",
                    "alone",
                    "retired",
                    "secondary",
                    "owner",
                    None,
                    other_n,
                    other_w,
                    other_sq,
                ),
            ]
        )
    parquet(path, rows, regional=True)
    reader = RegionalCube(path)
    profile = Profile(age_band="30_39", education="higher")
    try:
        results = reader.compare(profile)
    finally:
        reader.close()
    assert results["11"].matching.raw_n < results["52"].matching.raw_n
    assert results["11"].eligible.raw_n == 1000
    total = Comparison(
        WeightSummary(1600, 21500, 4001500),
        WeightSummary(11400, 20500, 120000),
        WeightSummary(13000, 42000, 4200000),
    )
    result = regional_card(
        profile,
        total,
        results,
        {"11": "Île-de-France", "52": "Pays de la Loire", "01": "Guadeloupe"},
        "test",
    )
    assert result.status == "ready"
    assert result.region_code == "11"
    assert result.metric.value == 66.7
    assert result.compared_regions == 3


@pytest.mark.parametrize(
    "regions",
    [
        {code: unit_comparison(1000, 2000) for code in ("11", "52", "01")},
        {
            "11": unit_comparison(500, 1000000),
            "52": unit_comparison(600, 1000000),
            "01": unit_comparison(700, 1000000),
        },
        {
            "11": unit_comparison(1000, 2000),
            "52": unit_comparison(10, 2000),
            "01": unit_comparison(20, 2000),
        },
    ],
)
def test_ties_bounds_or_insufficient_regions_never_name_a_winner(regions):
    result = regional_card(
        Profile(age_band="30_39", education="higher"),
        unit_comparison(2000, 5000),
        regions,
        {"11": "A", "52": "B", "01": "C"},
        "test",
    )
    assert result.status == "suppressed"
    assert result.region_code is None and result.metric is None and result.national_metric is None
    assert "metric" not in result.model_dump(exclude_none=True)


def test_region_requires_more_than_age():
    result = regional_card(Profile(age_band="30_39"), unit_comparison(2000, 5000), None, {}, "test")
    assert result.status == "not_applicable"
