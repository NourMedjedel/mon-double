"""Offline source checks. Detailed reports must stay outside the public repository."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import duckdb
import yaml

FIELDS = (
    "AGEREV",
    "CATL",
    "CATPC",
    "MOCO",
    "TACT",
    "TACTD16",
    "STAT",
    "DIPL",
    "STOCD",
    "TRANS",
    "REGION",
    "IPONDI",
)
ELIGIBILITY_POLICY_VERSION = "adult-households-v0.2.0"
BASE_ADULT_HOUSEHOLD = "TRY_CAST(AGEREV AS INTEGER) >= 18 AND CATPC = '0' AND CATL = '1'"
# Explicit exclusion approved on 2026-12-11. Never impute a replacement category.
COHABITATION_CONFLICT = f"({BASE_ADULT_HOUSEHOLD}) AND MOCO = '40'"
ADULT_HOUSEHOLD = f"({BASE_ADULT_HOUSEHOLD}) AND MOCO != '40'"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_view(connection, path: Path) -> list[tuple[str, str]]:
    """Project before reading values; unrelated fields and identifiers are never selected."""
    relation = connection.read_parquet(str(path))
    schema = list(zip(relation.columns, map(str, relation.types), strict=True))
    if not set(FIELDS).issubset(relation.columns):
        raise ValueError("Required source columns are missing.")
    # Source codes are strings: casting numeric codes could silently lose leading zeroes.
    if any(kind != "VARCHAR" for name, kind in schema if name in FIELDS[:-1]):
        raise ValueError("Unexpected category types; review source encoding before mapping.")
    relation.project(", ".join(FIELDS)).create_view("source")
    return schema


def profile_source(
    path: Path,
    contract: Path,
    expected_rows: int | None = None,
    expected_columns: int | None = None,
) -> dict:
    """Return local-only aggregate diagnostics; never return example individual records."""
    started = perf_counter()
    snapshot = yaml.safe_load(contract.read_text(encoding="utf-8"))
    expected = snapshot["fields"]
    if snapshot.get("eligibility_policy", {}).get("version") != ELIGIBILITY_POLICY_VERSION:
        raise ValueError("Eligibility contract changed; explicit scope review is required.")
    if set(expected) != set(FIELDS):
        raise ValueError("Selected fields changed; explicit source review is required.")
    with duckdb.connect(config={"threads": 2, "memory_limit": "1GB"}) as connection:
        schema = source_view(connection, path)
        weights = connection.execute("""
            SELECT COUNT(*),
                COUNT(*) FILTER (WHERE w IS NULL OR NOT isfinite(w) OR w <= 0),
                MIN(w) FILTER (WHERE isfinite(w) AND w > 0),
                MAX(w) FILTER (WHERE isfinite(w) AND w > 0),
                fsum(w) FILTER (WHERE isfinite(w) AND w > 0),
                fsum(w*w) FILTER (WHERE isfinite(w) AND w > 0),
                COUNT(*) FILTER (WHERE isfinite(w) AND w > 0 AND w != trunc(w)),
                approx_quantile(w, [0.05, 0.25, 0.50, 0.75, 0.95, 0.99])
                    FILTER (WHERE isfinite(w) AND w > 0)
            FROM (SELECT TRY_CAST(IPONDI AS DOUBLE) AS w FROM source)
        """).fetchone()
        raw_n, invalid_weights, minimum, maximum, sum_w, sum_w2, fractional_n, quantiles = weights
        frequencies = {}
        unexpected = {}
        nulls = {}
        for field in FIELDS[:-1]:
            counts = connection.execute(
                f'SELECT "{field}", COUNT(*) FROM source GROUP BY "{field}" ORDER BY 1'
            ).fetchall()
            frequencies[field] = {code: count for code, count in counts if code is not None}
            nulls[field] = sum(count for code, count in counts if code is None)
            unexpected[field] = sorted(set(frequencies[field]) - set(expected[field]["codes"]))
        scope = connection.execute(f"""
            SELECT COUNT(*) FILTER (WHERE {ADULT_HOUSEHOLD}),
                COUNT(*) FILTER (WHERE {BASE_ADULT_HOUSEHOLD}),
                COUNT(*) FILTER (WHERE {COHABITATION_CONFLICT}),
                COUNT(*) FILTER (WHERE CATPC = '0' AND CATL != '1'),
                COUNT(*) FILTER (WHERE CATPC != '0' AND CATL = '1'),
                COUNT(*) FILTER (WHERE {ADULT_HOUSEHOLD} AND MOCO = '40'),
                COUNT(*) FILTER (WHERE {ADULT_HOUSEHOLD} AND TACT = '11'
                    AND STAT NOT IN ('111', '121', '122')),
                COUNT(*) FILTER (WHERE {ADULT_HOUSEHOLD} AND TACT != '11' AND TRANS != 'Z'),
                COUNT(*) FILTER (WHERE {ADULT_HOUSEHOLD} AND TACT = '11' AND TRANS = 'Z')
            FROM source
        """).fetchone()
        scopes = dict(
            zip(
                [
                    "adult_household_n",
                    "base_adult_household_n",
                    "approved_cohabitation_exclusion_n",
                    "household_outside_main_residence_n",
                    "nonhousehold_in_main_residence_n",
                    "adult_household_moco40_n",
                    "employed_unknown_status_n",
                    "nonemployed_applicable_commute_n",
                    "employed_missing_commute_n",
                ],
                scope,
                strict=True,
            )
        )
        gates = {
            "nonempty": raw_n > 0,
            "expected_rows": expected_rows is None or raw_n == expected_rows,
            "expected_columns": expected_columns is None or len(schema) == expected_columns,
            "valid_weights": invalid_weights == 0,
            "known_codes": not any(unexpected.values()),
            "nonmissing_categories": not any(nulls.values()),
            "known_geography": set(frequencies["REGION"]) == set(expected["REGION"]["codes"]),
            "nonempty_scope": scopes["adult_household_n"] > 0,
            "consistent_scope": all(
                value == 0
                for key, value in scopes.items()
                if key
                not in {
                    "adult_household_n",
                    "base_adult_household_n",
                    "approved_cohabitation_exclusion_n",
                }
            ),
            "exclusion_accounted_for": (
                scopes["base_adult_household_n"]
                == scopes["adult_household_n"] + scopes["approved_cohabitation_exclusion_n"]
            ),
        }
    return {
        "report_version": "0.2.0",
        "eligibility_policy_version": ELIGIBILITY_POLICY_VERSION,
        "profiling_code_sha256": sha256_file(Path(__file__)),
        "generated_at": datetime.now(UTC).isoformat(),
        "input_sha256": sha256_file(path),
        "input_bytes": path.stat().st_size,
        "metadata_contract_sha256": sha256_file(contract),
        "source_schema_sha256": hashlib.sha256(json.dumps(schema).encode()).hexdigest(),
        "source_columns": len(schema),
        "selected_schema": {name: kind for name, kind in schema if name in FIELDS},
        "raw_n": raw_n,
        "weights": {
            "invalid_n": invalid_weights,
            "min": minimum,
            "max": maximum,
            "sum_w": sum_w,
            "sum_w2": sum_w2,
            "fractional_n": fractional_n,
            "approx_quantiles": dict(
                zip(
                    ["p05", "p25", "p50", "p75", "p95", "p99"],
                    quantiles or [None] * 6,
                    strict=True,
                )
            ),
        },
        "frequencies": frequencies,
        "unexpected_codes": unexpected,
        "nulls": nulls,
        "scope": scopes,
        "gates": gates,
        "data_quality_passed": all(gates.values()),
        "real_data_release_allowed": False,
        "profiling_seconds": perf_counter() - started,
    }


def private_destination(output: Path, contract: Path, directory: str) -> Path:
    if directory not in {"reports", "staging"}:
        raise ValueError("Unknown private directory.")
    private_root = contract.resolve().parents[2] / "data" / directory
    if private_root.resolve() != private_root:
        raise ValueError("Ignored private directories must not redirect through symlinks.")
    output = output.resolve()
    if not output.is_relative_to(private_root):
        raise ValueError(f"Output must stay in the ignored data/{directory} directory.")
    return output


def write_private_report(report: dict, output: Path, contract: Path) -> None:
    output = private_destination(output, contract, "reports")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet", type=Path)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-rows", type=int)
    parser.add_argument("--expected-columns", type=int)
    args = parser.parse_args()
    report = profile_source(args.parquet, args.contract, args.expected_rows, args.expected_columns)
    write_private_report(report, args.output, args.contract)
    print(
        json.dumps(
            {
                "status": "passed" if report["data_quality_passed"] else "review_required",
                "failed_gates": [key for key, passed in report["gates"].items() if not passed],
                "real_data_release_allowed": False,
                "report": str(args.output),
            },
            indent=2,
        )
    )
    if not report["data_quality_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
