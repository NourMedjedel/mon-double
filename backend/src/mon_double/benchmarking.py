"""Measure a private candidate aggregate; this is not a public serving artifact."""

import argparse
import json
import math
import platform
import statistics
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import duckdb

from mon_double.profiling import (
    ADULT_HOUSEHOLD,
    ELIGIBILITY_POLICY_VERSION,
    private_destination,
    sha256_file,
    source_view,
    write_private_report,
)

AGE_BAND = """CASE
    WHEN TRY_CAST(AGEREV AS INTEGER) < 25 THEN '18_24'
    WHEN TRY_CAST(AGEREV AS INTEGER) < 30 THEN '25_29'
    WHEN TRY_CAST(AGEREV AS INTEGER) < 40 THEN '30_39'
    WHEN TRY_CAST(AGEREV AS INTEGER) < 50 THEN '40_49'
    WHEN TRY_CAST(AGEREV AS INTEGER) < 65 THEN '50_64'
    ELSE '65_plus' END"""

# Fixed offline scenarios only. No user-supplied SQL and no public query API.
SCENARIOS = {
    "age": ("", ""),
    "age_cohabitation": (" AND MOCO = '32'", " AND MOCO = '32'"),
    "age_employment_housing_education": (
        " AND TACT = '11' AND STAT = '111' AND STOCD = '21' AND DIPL = '110'",
        " AND TACT = '11' AND STAT = '111' AND STOCD = '21' AND DIPL = '110'",
    ),
}


def build_and_measure(
    path: Path,
    contract: Path,
    profile: dict,
    artifact: Path,
    repetitions: int = 3,
    hardware_label: str | None = None,
) -> dict:
    if not profile.get("data_quality_passed"):
        raise ValueError("Source quality gates must pass before benchmarking.")
    if profile.get("eligibility_policy_version") != ELIGIBILITY_POLICY_VERSION:
        raise ValueError("Eligibility policy changed; source profiling must be rerun.")
    if profile.get("input_sha256") != sha256_file(path):
        raise ValueError("Source checksum no longer matches the profile.")
    if profile.get("metadata_contract_sha256") != sha256_file(contract):
        raise ValueError("Metadata contract no longer matches the profile.")
    if not 1 <= repetitions <= 20:
        raise ValueError("Repetitions must be between 1 and 20.")
    artifact = private_destination(artifact, contract, "staging")
    artifact.parent.mkdir(parents=True, exist_ok=True)
    temporary = artifact.with_suffix(".part.parquet")
    timings = {}
    with duckdb.connect(config={"threads": 2, "memory_limit": "1GB"}) as connection:
        source_view(connection, path)
        started = perf_counter()
        connection.execute(
            f"""
            COPY (
                SELECT {AGE_BAND} AS age_band,
                    MOCO, TACT, STAT, DIPL, STOCD, TRANS, REGION,
                    COUNT(*) AS raw_n,
                    fsum(CAST(IPONDI AS DOUBLE)) AS sum_w,
                    fsum(CAST(IPONDI AS DOUBLE) * CAST(IPONDI AS DOUBLE)) AS sum_w2
                FROM source WHERE {ADULT_HOUSEHOLD}
                GROUP BY ALL
            ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
        """,
            [str(temporary)],
        )
        build_seconds = perf_counter() - started
        temporary.replace(artifact)
        connection.read_parquet(str(artifact)).create_view("candidate")
        cells, total_n = connection.execute("SELECT COUNT(*), SUM(raw_n) FROM candidate").fetchone()
        if total_n != profile["scope"]["adult_household_n"]:
            raise ValueError("Aggregate does not partition the eligible source population.")
        for name, (raw_filter, aggregate_filter) in SCENARIOS.items():
            raw_sql = f"""
                SELECT COUNT(*), COALESCE(fsum(CAST(IPONDI AS DOUBLE)), 0),
                    COALESCE(fsum(CAST(IPONDI AS DOUBLE) * CAST(IPONDI AS DOUBLE)), 0)
                FROM source WHERE {ADULT_HOUSEHOLD}
                    AND TRY_CAST(AGEREV AS INTEGER) BETWEEN 30 AND 39 {raw_filter}
            """
            aggregate_sql = f"""
                SELECT COALESCE(SUM(raw_n), 0), COALESCE(fsum(sum_w), 0),
                    COALESCE(fsum(sum_w2), 0)
                FROM candidate WHERE age_band = '30_39' {aggregate_filter}
            """
            elapsed = {"source_scan_ms": [], "aggregate_scan_ms": []}
            for _ in range(repetitions):
                started = perf_counter()
                raw_result = connection.execute(raw_sql).fetchone()
                elapsed["source_scan_ms"].append((perf_counter() - started) * 1000)
                started = perf_counter()
                aggregate_result = connection.execute(aggregate_sql).fetchone()
                elapsed["aggregate_scan_ms"].append((perf_counter() - started) * 1000)
                if raw_result[0] != aggregate_result[0] or not all(
                    math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-8)
                    for a, b in zip(raw_result[1:], aggregate_result[1:], strict=True)
                ):
                    raise ValueError("Source and aggregate checks disagree.")
            timings[name] = {
                **elapsed,
                "source_scan_median_ms": statistics.median(elapsed["source_scan_ms"]),
                "aggregate_scan_median_ms": statistics.median(elapsed["aggregate_scan_ms"]),
                "numerical_equivalence_passed": True,
            }
    return {
        "report_version": "0.2.0",
        "eligibility_policy_version": ELIGIBILITY_POLICY_VERSION,
        "benchmarking_code_sha256": sha256_file(Path(__file__)),
        "profiling_code_sha256": profile["profiling_code_sha256"],
        "generated_at": datetime.now(UTC).isoformat(),
        "input_sha256": profile["input_sha256"],
        "metadata_contract_sha256": profile["metadata_contract_sha256"],
        "artifact_sha256": sha256_file(artifact),
        "artifact_bytes": artifact.stat().st_size,
        "artifact_cells": cells,
        "build_seconds": build_seconds,
        "measurements": timings,
        "environment": {
            "os": platform.system(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "duckdb": duckdb.__version__,
            "threads": 2,
            "memory_limit": "1GB",
            "repetitions": repetitions,
            "hardware_label": hardware_label,
        },
        "limitations": [
            "Local offline scans only; not HTTP latency or a concurrency/load test.",
            "OS cache state is uncontrolled; these are not cold-cache measurements.",
            "Candidate cells are unsuppressed and must never be served or published.",
        ],
        "real_data_release_allowed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--hardware-label", help="Verified host model and RAM for the report")
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text())
    report = build_and_measure(
        args.parquet, args.contract, profile, args.artifact, hardware_label=args.hardware_label
    )
    write_private_report(report, args.output, args.contract)
    print(
        json.dumps(
            {"status": "measured", "report": str(args.output), "real_data_release_allowed": False},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
