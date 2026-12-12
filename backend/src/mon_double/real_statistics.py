"""Build and query a compact private national cube. Never activates the public API."""

import argparse
import hashlib
import json
import math
import platform
import statistics
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from time import perf_counter

import duckdb
import yaml

from mon_double import benchmarking, normalization, profiling
from mon_double.contracts import QUESTIONS, Profile
from mon_double.normalization import DIMENSIONS, NORMALIZATION_VERSION, projection_sql
from mon_double.profiling import private_destination, sha256_file, write_private_report
from mon_double.reference_tables import compare_men7, read_men7
from mon_double.weights import WeightSummary

QUESTIONNAIRE_PATH = Path(__file__).parent / "resources/questionnaire.json"


@dataclass(frozen=True)
class Comparison:
    matching: WeightSummary
    complement: WeightSummary
    eligible: WeightSummary


def summary_sql(predicate: str, *, raw: bool = False) -> str:
    count = "COUNT(*)" if raw else "SUM(raw_n)"
    weight = "CAST(IPONDI AS DOUBLE)" if raw else "sum_w"
    square = f"({weight}) * ({weight})" if raw else "sum_w2"
    return ", ".join(
        f"COALESCE({expression} FILTER (WHERE {predicate}), 0)"
        for expression in (count, f"fsum({weight})", f"fsum({square})")
    )


def comparison_from_row(row: tuple) -> Comparison:
    return Comparison(*(WeightSummary(int(row[i]), row[i + 1], row[i + 2]) for i in (0, 3, 6)))


class NationalCube:
    """Load a tiny aggregate once; serialize shared-connection access across threads."""

    def __init__(self, path: Path):
        self._lock = RLock()
        self._connection = duckdb.connect(config={"threads": 1, "memory_limit": "128MB"})
        try:
            self._connection.execute(
                "CREATE TABLE national AS SELECT * FROM read_parquet(?)", [str(path)]
            )
            columns = self._connection.execute("DESCRIBE national").fetchall()
            if [col[0] for col in columns] != [*DIMENSIONS, "raw_n", "sum_w", "sum_w2"]:
                raise ValueError("Unexpected national aggregate schema.")
        except Exception:
            self._connection.close()
            raise

    def compare(self, profile: Profile) -> Comparison:
        values = profile.model_dump(mode="json")
        selected = [(key, values[key]) for key in DIMENSIONS if values[key] is not None]
        return self._compare(selected, employed=profile.commute is not None)

    def characteristic(self, profile: Profile, field: str, *, within_age: bool) -> Comparison:
        if field not in DIMENSIONS[1:]:
            raise ValueError("Unknown comparison characteristic.")
        values = profile.model_dump(mode="json")
        if values[field] is None:
            raise ValueError("A skipped characteristic cannot be compared.")
        return self._compare(
            [(field, values[field])],
            employed=profile.commute is not None,
            age=values["age_band"] if within_age else None,
        )

    def _compare(self, selected: list, *, employed: bool, age: str | None = None) -> Comparison:
        match = " AND ".join(f"{key} = ?" for key, _ in selected)
        eligible = "commute IS NOT NULL" if employed else "TRUE"
        parameters = [value for _, value in selected]
        if age is not None:
            eligible += " AND age_band = ?"
            parameters.append(age)
        sql = (
            f"SELECT {summary_sql('matches')}, {summary_sql('NOT matches')}, {summary_sql('TRUE')} "
            f"FROM (SELECT *, ({match}) AS matches FROM national WHERE {eligible})"
        )
        with self._lock:
            return comparison_from_row(self._connection.execute(sql, parameters).fetchone())

    def close(self):
        with self._lock:
            self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


def build_national_cube(root: Path) -> dict:
    contract_path = root / "data/mappings/rp2023.yml"
    contract = yaml.safe_load(contract_path.read_text())
    source = yaml.safe_load((root / "data/sources.yml").read_text())["sources"]["rp2023_indreg"]
    profile = json.loads((root / "data/reports/rp2023-profile.json").read_text())
    candidate_report = json.loads((root / "data/reports/rp2023-benchmark.json").read_text())
    candidate = root / "data/staging/rp2023-candidate.parquet"
    normalization.validate_mapping_contract(contract)
    checks = {
        "reference_year": source.get("reference_year") == 2023,
        "source_quality": profile.get("data_quality_passed") is True,
        "scope": profile.get("eligibility_policy_version") == profiling.ELIGIBILITY_POLICY_VERSION,
        "candidate_scope": candidate_report.get("eligibility_policy_version")
        == profiling.ELIGIBILITY_POLICY_VERSION,
        "source_checksum": profile.get("input_sha256")
        == candidate_report.get("input_sha256")
        == source["national_data"]["sha256"],
        "contract_checksum": profile.get("metadata_contract_sha256")
        == candidate_report.get("metadata_contract_sha256")
        == sha256_file(contract_path),
        "profile_code": profile.get("profiling_code_sha256")
        == candidate_report.get("profiling_code_sha256")
        == sha256_file(Path(profiling.__file__)),
        "candidate_code": candidate_report.get("benchmarking_code_sha256")
        == sha256_file(Path(benchmarking.__file__)),
        "candidate_checksum": candidate_report.get("artifact_sha256") == sha256_file(candidate),
        "candidate_equivalence": bool(candidate_report.get("measurements"))
        and all(
            check.get("numerical_equivalence_passed") is True
            for check in candidate_report.get("measurements", {}).values()
        ),
    }
    if not all(checks.values()):
        failures = [key for key, value in checks.items() if not value]
        raise ValueError(f"Offline provenance gates failed: {failures}")
    provenance = {
        "source_sha256": profile["input_sha256"],
        "candidate_sha256": candidate_report["artifact_sha256"],
        "source_metadata_sha256": hashlib.sha256(
            json.dumps(source, sort_keys=True).encode()
        ).hexdigest(),
        "metadata_contract_sha256": sha256_file(contract_path),
        "questionnaire_sha256": sha256_file(QUESTIONNAIRE_PATH),
        "normalization_code_sha256": sha256_file(Path(normalization.__file__)),
        "builder_code_sha256": sha256_file(Path(__file__)),
        "eligibility_policy_version": profiling.ELIGIBILITY_POLICY_VERSION,
        "normalization_version": NORMALIZATION_VERSION,
    }
    fingerprint = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()
    artifact = private_destination(
        root / f"data/staging/rp2023-national-{fingerprint[:12]}.parquet", contract_path, "staging"
    )
    manifest_path = private_destination(artifact.with_suffix(".json"), contract_path, "staging")
    if artifact.exists() and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        if (
            manifest.get("provenance") == provenance
            and manifest.get("artifact_sha256") == sha256_file(artifact)
            and manifest.get("status") == "offline_candidate"
            and manifest.get("real_data_release_allowed") is False
        ):
            return {**manifest, "cache_hit": True, "artifact_path": str(artifact)}

    started = perf_counter()
    with duckdb.connect(config={"threads": 2, "memory_limit": "256MB"}) as connection:
        connection.read_parquet(str(candidate)).create_view("candidate")
        incompatible = connection.execute("""
            SELECT COUNT(*) FROM candidate WHERE
                (TACT = '11' AND (STAT NOT IN ('111','121','122')
                    OR TRANS NOT IN ('1','2','3','4','5','6')))
                OR (TACT != '11' AND (STAT != 'ZZZ' OR TRANS != 'Z'))
                OR raw_n IS NULL OR sum_w IS NULL OR sum_w2 IS NULL
                OR raw_n <= 0 OR sum_w <= 0 OR sum_w2 <= 0
                OR NOT isfinite(sum_w) OR NOT isfinite(sum_w2)
        """).fetchone()[0]
        if incompatible:
            raise ValueError(
                "Incompatible source applicability or aggregate moments; review required."
            )
        connection.execute(f"CREATE TEMP TABLE mapped AS SELECT {projection_sql()} FROM candidate")
        # Nothing gets silently dropped or mapped to 'other' by an ELSE catch-all.
        invalid = []
        for key in DIMENSIONS:
            options = [opt["value"] for opt in QUESTIONS[key]["options"]]
            placeholders = ",".join("?" for _ in options)
            condition = f"{key} NOT IN ({placeholders})"
            if key != "commute":
                condition = f"{key} IS NULL OR {condition}"
            invalid.append(
                connection.execute(
                    f"SELECT COUNT(*) FROM mapped WHERE {condition}", options
                ).fetchone()[0]
            )
        if any(invalid):
            raise ValueError("Unmapped eligible categories; review required.")
        connection.execute(f"""
            CREATE TEMP TABLE compact AS
            SELECT {", ".join(DIMENSIONS)}, CAST(SUM(raw_n) AS BIGINT) AS raw_n,
                fsum(sum_w) AS sum_w, fsum(sum_w2) AS sum_w2 FROM mapped GROUP BY ALL
        """)
        total = connection.execute(
            "SELECT SUM(raw_n), fsum(sum_w), fsum(sum_w2) FROM compact"
        ).fetchone()
        previous = connection.execute(
            "SELECT SUM(raw_n), fsum(sum_w), fsum(sum_w2) FROM candidate"
        ).fetchone()
        if (
            total[0] != profile["scope"]["adult_household_n"]
            or total[0] != previous[0]
            or not all(
                math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-8)
                for a, b in zip(total[1:], previous[1:], strict=True)
            )
        ):
            raise ValueError("Normalization changed the eligible population or weights.")
        cells = connection.execute("SELECT COUNT(*) FROM compact").fetchone()[0]
        temporary = artifact.with_suffix(".part.parquet")
        connection.execute(
            f"COPY (SELECT * FROM compact ORDER BY {', '.join(DIMENSIONS)}) "
            "TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
            [str(temporary)],
        )
        temporary.replace(artifact)
    manifest = {
        "release_id": f"rp2023-national-{fingerprint[:12]}",
        "data_kind": "insee",
        "reference_year": source["reference_year"],
        "source_url": source["source_url"],
        "attribution": source["reuse_terms"]["attribution"],
        "scope": (
            "Adults 18+ in ordinary households, France excluding Mayotte, approved MOCO exclusion."
        ),
        "status": "offline_candidate",
        "real_data_release_allowed": False,
        "provenance": provenance,
        "created_at": datetime.now(UTC).isoformat(),
        "artifact_sha256": sha256_file(artifact),
        "artifact_bytes": artifact.stat().st_size,
        "aggregate_cells": cells,
        "build_seconds": perf_counter() - started,
        "total_raw_n": total[0],
        "total_sum_w": total[1],
        "total_sum_w2": total[2],
    }
    temporary = manifest_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    temporary.replace(manifest_path)
    return {**manifest, "cache_hit": False, "artifact_path": str(artifact)}


# Independent raw-field predicates, not generated from the normalization expressions.
REFERENCE_CASES = {
    "age_only": ({"age_band": "30_39"}, "TRY_CAST(AGEREV AS INTEGER) BETWEEN 30 AND 39"),
    "merged_family_education": (
        {"age_band": "18_24", "cohabitation": "child_in_family", "education": "secondary"},
        "TRY_CAST(AGEREV AS INTEGER) BETWEEN 18 AND 24 "
        "AND MOCO IN ('11','12') AND DIPL IN ('105','106')",
    ),
    "six_answers": (
        {
            "age_band": "30_39",
            "cohabitation": "alone",
            "activity": "employed_salaried",
            "education": "higher",
            "housing": "tenant",
            "commute": "public_transit",
        },
        "TRY_CAST(AGEREV AS INTEGER) BETWEEN 30 AND 39 AND MOCO='32' AND TACT='11' "
        "AND STAT='111' AND DIPL IN ('108','109','110','111') "
        "AND STOCD IN ('21','22','23') AND TRANS='6'",
    ),
    "retired_housing": (
        {"age_band": "65_plus", "activity": "retired", "housing": "owner"},
        "TRY_CAST(AGEREV AS INTEGER) >= 65 AND TACT='21' AND STOCD='10'",
    ),
    "commute_activity_skipped": (
        {"age_band": "40_49", "commute": "car"},
        "TRY_CAST(AGEREV AS INTEGER) BETWEEN 40 AND 49 AND TRANS='5'",
    ),
}


def verify_and_measure(root: Path, manifest: dict, repetitions: int = 7) -> dict:
    if not 1 <= repetitions <= 50:
        raise ValueError("Repetitions must be between 1 and 50.")
    source = root / "data/raw/RP2023_indreg.parquet"
    if sha256_file(source) != manifest["provenance"]["source_sha256"]:
        raise ValueError("Raw source checksum changed.")
    if sha256_file(Path(manifest["artifact_path"])) != manifest["artifact_sha256"]:
        raise ValueError("National aggregate checksum changed.")
    started = perf_counter()
    cube = NationalCube(Path(manifest["artifact_path"]))
    load_ms = (perf_counter() - started) * 1000
    measurements = {}
    try:
        with duckdb.connect(config={"threads": 2, "memory_limit": "1GB"}) as connection:
            profiling.source_view(connection, source)
            for name, (values, raw_predicate) in REFERENCE_CASES.items():
                profile = Profile(**values)
                eligibility = "TACT = '11'" if profile.commute is not None else "TRUE"
                raw_sql = (
                    f"SELECT {summary_sql(raw_predicate, raw=True)}, "
                    f"{summary_sql(f'NOT ({raw_predicate})', raw=True)}, "
                    f"{summary_sql('TRUE', raw=True)} "
                    f"FROM source WHERE ({profiling.ADULT_HOUSEHOLD}) AND ({eligibility})"
                )
                raw_times, query_times = [], []
                for _ in range(repetitions):
                    started = perf_counter()
                    expected = comparison_from_row(connection.execute(raw_sql).fetchone())
                    raw_times.append((perf_counter() - started) * 1000)
                    started = perf_counter()
                    actual = cube.compare(profile)
                    query_times.append((perf_counter() - started) * 1000)
                    for a, b in zip(
                        (actual.matching, actual.complement, actual.eligible),
                        (expected.matching, expected.complement, expected.eligible),
                        strict=True,
                    ):
                        if a.raw_n != b.raw_n or not all(
                            math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-8)
                            for x, y in ((a.sum_w, b.sum_w), (a.sum_w2, b.sum_w2))
                        ):
                            raise ValueError("Raw and normalized statistics disagree.")
                measurements[name] = {
                    "source_scan_ms": raw_times,
                    "loaded_cube_query_ms": query_times,
                    "source_median_ms": statistics.median(raw_times),
                    "cube_median_ms": statistics.median(query_times),
                    "equivalence_passed": True,
                }
    finally:
        cube.close()
    return {
        "release_id": manifest["release_id"],
        "artifact_sha256": manifest["artifact_sha256"],
        "generated_at": datetime.now(UTC).isoformat(),
        "load_once_ms": load_ms,
        "repetitions": repetitions,
        "measurements": measurements,
        "raw_source_checksum_verified": True,
        "real_data_release_allowed": False,
        "environment": {
            "os": platform.system(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
            "duckdb": duckdb.__version__,
            "source_threads": 2,
            "cube_threads": 1,
            "source_memory_limit": "1GB",
            "cube_memory_limit": "128MB",
        },
        "limitations": [
            "Offline local tests with uncontrolled OS caches, not HTTP or concurrent load tests.",
            "Raw-record equality checks transformations, not an independent official benchmark.",
            "Unsuppressed internal cube; publication and differencing review remain required.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--verify-source",
        action="store_true",
        help="Compare fixed cases against the local national file",
    )
    parser.add_argument("--repetitions", type=int, default=7)
    parser.add_argument(
        "--verify-official",
        action="store_true",
        help="Check the downloaded MEN7 national marginals",
    )
    args = parser.parse_args()
    manifest = build_national_cube(args.root)
    if args.verify_official:
        registry = yaml.safe_load((args.root / "data/sources.yml").read_text())
        reference = registry["validation_references"]["men7_rp2023"]
        path = args.root / "data/raw/td_rp_men7_france2023.csv"
        if sha256_file(path) != reference["sha256"]:
            raise ValueError("Official reference checksum changed.")
        with NationalCube(Path(manifest["artifact_path"])) as cube:
            official_report = compare_men7(cube, read_men7(path))
        official_report.update(
            {
                "release_id": manifest["release_id"],
                "artifact_sha256": manifest["artifact_sha256"],
                "reference_sha256": reference["sha256"],
                "reference_url": reference["source_url"],
                "real_data_release_allowed": False,
            }
        )
        write_private_report(
            official_report,
            args.root / "data/reports/rp2023-official-verification.json",
            args.root / "data/mappings/rp2023.yml",
        )
    if args.verify_source:
        report = verify_and_measure(args.root, manifest, args.repetitions)
        write_private_report(
            report,
            args.root / "data/reports/rp2023-national-verification.json",
            args.root / "data/mappings/rp2023.yml",
        )
    print(
        json.dumps(
            {
                key: manifest[key]
                for key in (
                    "release_id",
                    "artifact_bytes",
                    "aggregate_cells",
                    "cache_hit",
                    "real_data_release_allowed",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
