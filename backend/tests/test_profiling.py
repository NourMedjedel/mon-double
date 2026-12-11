import json
from pathlib import Path

import duckdb
import pytest
import yaml

from mon_double.profiling import FIELDS, profile_source, write_private_report

CONTRACT = Path(__file__).resolve().parents[2] / "data/mappings/rp2023.yml"


def synthetic_rows():
    regions = yaml.safe_load(CONTRACT.read_text())["fields"]["REGION"]["codes"]
    records = [
        ["030", "1", "0", "32", "11", "111", "111", "110", "21", "6", region, 0.5 + i / 4]
        for i, region in enumerate(regions)
    ]
    records.extend(
        [
            ["070", "1", "0", "21", "21", "210", "ZZZ", "104", "10", "Z", "52", 1.25],
            ["070", "1", "0", "21", "21", "210", "ZZZ", "104", "10", "Z", "52", 0.75],
            ["010", "1", "0", "11", "23", "230", "ZZZ", "ZZZ", "21", "Z", "52", 2.0],
            ["022", "Z", "1", "40", "22", "220", "ZZZ", "105", "ZZ", "Z", "52", 3.0],
        ]
    )
    return records


def write_source(path, mutate=None):
    records = synthetic_rows()
    if mutate:
        mutate(records)
    with duckdb.connect() as connection:
        columns = ", ".join(f'"{field}" VARCHAR' for field in FIELDS[:-1])
        connection.execute(f"CREATE TABLE fixture ({columns}, IPONDI DOUBLE)")
        placeholders = ",".join("?" for _ in FIELDS)
        connection.executemany(f"INSERT INTO fixture VALUES ({placeholders})", records)
        # Deliberately include a forbidden unrelated column: it must never leave the scan.
        connection.execute("ALTER TABLE fixture ADD COLUMN NUMMR VARCHAR DEFAULT 'PRIVATE_CANARY'")
        connection.execute("COPY fixture TO ? (FORMAT PARQUET)", [str(path)])


def test_real_scan_on_synthetic_parquet(tmp_path):
    source = tmp_path / "synthetic.parquet"
    write_source(source)
    report = profile_source(source, CONTRACT, expected_rows=21, expected_columns=13)
    assert report["data_quality_passed"] is True
    assert report["raw_n"] == 21
    assert report["scope"]["adult_household_n"] == 19
    assert report["weights"]["sum_w"] == 49.5
    assert report["weights"]["min"] == 0.5
    assert report["weights"]["max"] == 4.5
    assert report["weights"]["fractional_n"] == 15
    assert len(report["weights"]["approx_quantiles"]) == 6
    assert report["real_data_release_allowed"] is False
    assert "PRIVATE_CANARY" not in json.dumps(report)
    assert "NUMMR" not in json.dumps(report)
    assert set(report["selected_schema"]) == set(FIELDS)


@pytest.mark.parametrize("value", [0.0, -0.5, None, float("nan"), float("inf")])
def test_invalid_weights_fail_the_gate(tmp_path, value):
    source = tmp_path / "synthetic.parquet"
    write_source(source, lambda records: records[0].__setitem__(-1, value))
    report = profile_source(source, CONTRACT)
    assert report["weights"]["invalid_n"] == 1
    assert report["gates"]["valid_weights"] is False
    assert report["data_quality_passed"] is False


@pytest.mark.parametrize(
    "column,value,gate",
    [
        ("DIPL", "999", "known_codes"),
        ("AGEREV", None, "nonmissing_categories"),
        ("REGION", "06", "known_geography"),
        ("CATL", "Z", "consistent_scope"),
        ("STAT", "ZZZ", "consistent_scope"),
    ],
)
def test_bad_categories_and_scope_fail_closed(tmp_path, column, value, gate):
    source = tmp_path / "synthetic.parquet"
    index = FIELDS.index(column)
    write_source(source, lambda records: records[0].__setitem__(index, value))
    report = profile_source(source, CONTRACT)
    assert report["gates"][gate] is False
    assert report["data_quality_passed"] is False


def test_source_count_changes_require_review(tmp_path):
    source = tmp_path / "synthetic.parquet"
    write_source(source)
    report = profile_source(source, CONTRACT, expected_rows=123, expected_columns=101)
    assert report["gates"]["expected_rows"] is False
    assert report["gates"]["expected_columns"] is False


def test_missing_source_columns_rejected(tmp_path):
    source = tmp_path / "synthetic.parquet"
    with duckdb.connect() as connection:
        connection.execute("COPY (SELECT 1 AS IPONDI) TO ? (FORMAT PARQUET)", [str(source)])
    with pytest.raises(ValueError, match="columns"):
        profile_source(source, CONTRACT)


def test_numeric_category_coercion_is_not_silent(tmp_path):
    source = tmp_path / "synthetic.parquet"
    write_source(source)
    changed = tmp_path / "numeric.parquet"
    with duckdb.connect() as connection:
        connection.execute(
            """
            COPY (SELECT * REPLACE (CAST(AGEREV AS INTEGER) AS AGEREV)
            FROM read_parquet(?)) TO ? (FORMAT PARQUET)
        """,
            [str(source), str(changed)],
        )
    with pytest.raises(ValueError, match="types"):
        profile_source(changed, CONTRACT)


def test_report_cannot_be_written_to_public_docs(tmp_path):
    contract = tmp_path / "data/mappings/contract.yml"
    with pytest.raises(ValueError, match="ignored"):
        write_private_report({"frequencies": {}}, tmp_path / "docs/report.json", contract)


def test_private_report_is_written_atomically(tmp_path):
    contract = tmp_path / "data/mappings/contract.yml"
    output = tmp_path / "data/reports/report.json"
    write_private_report({"real_data_release_allowed": False}, output, contract)
    assert json.loads(output.read_text()) == {"real_data_release_allowed": False}
    assert not output.with_suffix(".json.tmp").exists()
