"""Build an explicitly fictional aggregate fixture through temporary synthetic Parquet."""

import hashlib
import json
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from mon_double.contracts import Profile

DIMENSIONS = ("age_band", "cohabitation", "activity", "education", "housing", "commute")
WEIGHTS = (0.5, 1.25, 2.0, 0.75, 1.5, 0.25)
# Hand-authored test scenarios, deliberately not a model of the French population.
ARCHETYPES = [
    ("18_24", "child_in_family", "student", "secondary", "owner", None),
    ("18_24", "other_household", "student", "higher", "tenant", None),
    ("18_24", "alone", "employed_salaried", "vocational", "tenant", "public_transit"),
    ("25_29", "couple_without_children", "employed_salaried", "higher", "tenant", "bicycle"),
    ("25_29", "alone", "employed_salaried", "higher", "tenant", "public_transit"),
    ("25_29", "other_household", "unemployed", "secondary", "tenant", None),
    ("30_39", "alone", "employed_salaried", "higher", "tenant", "public_transit"),
    ("30_39", "couple_without_children", "employed_own_account", "higher", "owner", "no_transport"),
    ("30_39", "couple_with_children", "employed_salaried", "secondary", "owner", "car"),
    ("30_39", "single_parent", "employed_salaried", "higher", "tenant", "public_transit"),
    ("40_49", "couple_with_children", "employed_own_account", "secondary", "owner", "car"),
    ("40_49", "alone", "employed_salaried", "vocational", "tenant", "motorcycle"),
    ("40_49", "single_parent", "other_inactive", "lower_secondary", "rent_free", None),
    ("50_64", "couple_without_children", "employed_salaried", "higher", "owner", "public_transit"),
    ("50_64", "alone", "unemployed", "no_qualification", "tenant", None),
    ("50_64", "couple_with_children", "employed_other", "vocational", "owner", "walking"),
    ("65_plus", "alone", "retired", "vocational", "owner", None),
    ("65_plus", "couple_without_children", "retired", "higher", "owner", None),
    ("65_plus", "other_household", "retired", "lower_secondary", "rent_free", None),
]


def build_snapshot() -> dict:
    records = []
    for index, values in enumerate(ARCHETYPES):
        Profile(**dict(zip(DIMENSIONS, values, strict=True)))
        for repetition in range(600 + 120 * index):
            records.append((*values, WEIGHTS[repetition % len(WEIGHTS)]))
    with TemporaryDirectory(prefix="mon-double-synthetic-") as temporary:
        parquet = Path(temporary) / "synthetic.parquet"
        with duckdb.connect() as connection:
            columns = ", ".join(f"{field} VARCHAR" for field in DIMENSIONS)
            connection.execute(f"CREATE TABLE sample ({columns}, weight DOUBLE)")
            connection.executemany("INSERT INTO sample VALUES (?, ?, ?, ?, ?, ?, ?)", records)
            connection.execute("COPY sample TO ? (FORMAT PARQUET)", [str(parquet)])
            result = connection.execute(
                f"""
                SELECT {", ".join(DIMENSIONS)}, COUNT(*) AS raw_n,
                    fsum(weight) AS sum_w, fsum(weight * weight) AS sum_w2
                FROM read_parquet(?) GROUP BY ALL ORDER BY ALL
            """,
                [str(parquet)],
            )
            cells = [
                dict(zip([col[0] for col in result.description], row, strict=True))
                for row in result.fetchall()
            ]
    payload = {"data_kind": "synthetic", "contract_version": "demo-v1", "cells": cells}
    checksum = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return {**payload, "release_id": f"synthetic-{checksum[:12]}", "checksum": checksum}


def load_snapshot() -> dict:
    snapshot = json.loads(
        files("mon_double").joinpath("resources/demo-aggregates.json").read_text()
    )
    payload = {key: snapshot[key] for key in ("data_kind", "contract_version", "cells")}
    checksum = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    if snapshot["data_kind"] != "synthetic" or snapshot["contract_version"] != "demo-v1":
        raise ValueError("Only the reviewed synthetic fixture is enabled.")
    if checksum != snapshot["checksum"] or snapshot["release_id"] != f"synthetic-{checksum[:12]}":
        raise ValueError("Synthetic fixture checksum does not match.")
    return snapshot


if __name__ == "__main__":
    output = Path(__file__).parent / "resources/demo-aggregates.json"
    output.write_text(json.dumps(build_snapshot(), indent=2) + "\n")
    print("Built synthetic fixture; no real source data were used.")
