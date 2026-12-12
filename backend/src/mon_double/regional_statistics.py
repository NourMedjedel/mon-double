"""Private regional aggregation and verification; never a public download."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from threading import RLock
from time import perf_counter

import duckdb
import yaml

from mon_double.contracts import Profile
from mon_double.normalization import DIMENSIONS, projection_sql
from mon_double.profiling import (
    ADULT_HOUSEHOLD,
    private_destination,
    sha256_file,
    source_view,
    write_private_report,
)
from mon_double.real_statistics import (
    REFERENCE_CASES,
    Comparison,
    build_national_cube,
    comparison_from_row,
    summary_sql,
)


class RegionalCube:
    def __init__(self, path: Path, *, release_id: str | None = None):
        self.release_id = release_id
        self._lock = RLock()
        self._connection = duckdb.connect(config={"threads": 1, "memory_limit": "256MB"})
        try:
            self._connection.execute(
                "CREATE TABLE regional AS SELECT * FROM read_parquet(?)", [str(path)]
            )
            names = [col[0] for col in self._connection.execute("DESCRIBE regional").fetchall()]
            if names != ["region", *DIMENSIONS, "raw_n", "sum_w", "sum_w2"]:
                raise ValueError("Unexpected regional aggregate schema.")
        except Exception:
            self._connection.close()
            raise

    def compare(self, profile: Profile) -> dict[str, Comparison]:
        values = profile.model_dump(mode="json")
        selected = [(key, values[key]) for key in DIMENSIONS if values[key] is not None]
        predicate = " AND ".join(f"{key} = ?" for key, _ in selected)
        eligible = "commute IS NOT NULL" if profile.commute is not None else "TRUE"
        sql = (
            f"SELECT region, {summary_sql('matches')}, {summary_sql('NOT matches')}, "
            f"{summary_sql('TRUE')} FROM (SELECT *, ({predicate}) AS matches "
            f"FROM regional WHERE {eligible}) GROUP BY region ORDER BY region"
        )
        with self._lock:
            rows = self._connection.execute(sql, [value for _, value in selected]).fetchall()
        return {row[0]: comparison_from_row(row[1:]) for row in rows}

    def close(self):
        with self._lock:
            self._connection.close()


def build_regional_cube(root: Path) -> dict:
    national = build_national_cube(
        root
    )  # Rechecks candidate provenance and reuses the national cache.
    contract_path = root / "data/mappings/rp2023.yml"
    labels = yaml.safe_load(contract_path.read_text())["fields"]["REGION"]["codes"]
    provenance = {
        "parent_release_id": national["release_id"],
        "parent_artifact_sha256": national["artifact_sha256"],
        "parent_provenance": national["provenance"],
        "builder_code_sha256": sha256_file(Path(__file__)),
    }
    fingerprint = hashlib.sha256(json.dumps(provenance, sort_keys=True).encode()).hexdigest()[:12]
    artifact = private_destination(
        root / f"data/staging/rp2023-regional-{fingerprint}.parquet", contract_path, "staging"
    )
    manifest_path = private_destination(artifact.with_suffix(".json"), contract_path, "staging")
    if artifact.exists() and manifest_path.exists():
        cached = json.loads(manifest_path.read_text())
        if (
            cached.get("provenance") == provenance
            and cached.get("artifact_sha256") == sha256_file(artifact)
            and cached.get("real_data_release_allowed") is False
        ):
            return {**cached, "artifact_path": str(artifact), "cache_hit": True}
    started = perf_counter()
    with duckdb.connect(config={"threads": 2, "memory_limit": "256MB"}) as connection:
        connection.read_parquet(str(root / "data/staging/rp2023-candidate.parquet")).create_view(
            "candidate"
        )
        connection.read_parquet(national["artifact_path"]).create_view("national")
        connection.execute(f"""
            CREATE TEMP TABLE compact AS
            SELECT region, {", ".join(DIMENSIONS)}, CAST(SUM(raw_n) AS BIGINT) AS raw_n,
                fsum(sum_w) AS sum_w, fsum(sum_w2) AS sum_w2
            FROM (SELECT REGION AS region, {projection_sql()} FROM candidate) GROUP BY ALL
        """)
        observed = {
            row[0] for row in connection.execute("SELECT DISTINCT region FROM compact").fetchall()
        }
        if observed != set(labels):
            raise ValueError("Regional coverage changed; review required.")
        connection.execute(f"""
            CREATE TEMP TABLE rolled_up AS
            SELECT {", ".join(DIMENSIONS)}, SUM(raw_n) AS raw_n, fsum(sum_w) AS sum_w,
                fsum(sum_w2) AS sum_w2 FROM compact GROUP BY ALL
        """)
        join = " AND ".join(f"a.{field} IS NOT DISTINCT FROM b.{field}" for field in DIMENSIONS)
        mismatch = connection.execute(f"""
            SELECT COUNT(*) FROM rolled_up a FULL OUTER JOIN national b ON {join}
            WHERE a.raw_n IS NULL OR b.raw_n IS NULL OR a.raw_n != b.raw_n
                OR ABS(a.sum_w-b.sum_w) > 1e-8 + 1e-10 * ABS(b.sum_w)
                OR ABS(a.sum_w2-b.sum_w2) > 1e-8 + 1e-10 * ABS(b.sum_w2)
        """).fetchone()[0]
        if mismatch:
            raise ValueError("Regional aggregation does not reproduce the national cube.")
        cells = connection.execute("SELECT COUNT(*) FROM compact").fetchone()[0]
        temporary = artifact.with_suffix(".part.parquet")
        connection.execute(
            f"COPY (SELECT * FROM compact ORDER BY region, {', '.join(DIMENSIONS)}) "
            "TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
            [str(temporary)],
        )
        temporary.replace(artifact)
    manifest = {
        "release_id": f"rp2023-regional-{fingerprint}",
        "data_kind": "insee",
        "reference_year": 2023,
        "status": "offline_candidate",
        "real_data_release_allowed": False,
        "provenance": provenance,
        "artifact_sha256": sha256_file(artifact),
        "artifact_bytes": artifact.stat().st_size,
        "aggregate_cells": cells,
        "region_codes": sorted(labels),
        "national_rollup_passed": True,
        "build_seconds": perf_counter() - started,
    }
    temporary = manifest_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    temporary.replace(manifest_path)
    return {**manifest, "artifact_path": str(artifact), "cache_hit": False}


def verify_regions(root: Path, manifest: dict) -> dict:
    raw = root / "data/raw/RP2023_indreg.parquet"
    expected_source = manifest["provenance"]["parent_provenance"]["source_sha256"]
    if (
        sha256_file(raw) != expected_source
        or sha256_file(Path(manifest["artifact_path"])) != manifest["artifact_sha256"]
    ):
        raise ValueError("Regional verification checksum changed.")
    cube = RegionalCube(Path(manifest["artifact_path"]))
    checks = {}
    try:
        with duckdb.connect(config={"threads": 2, "memory_limit": "1GB"}) as connection:
            source_view(connection, raw)
            for code, name in (
                ("11", "six_answers"),
                ("52", "age_only"),
                ("01", "commute_activity_skipped"),
            ):
                values, predicate = REFERENCE_CASES[name]
                profile = Profile(**values)
                eligible = "TACT = '11'" if profile.commute is not None else "TRUE"
                expected = comparison_from_row(
                    connection.execute(
                        f"SELECT {summary_sql(predicate, raw=True)}, "
                        f"{summary_sql(f'NOT ({predicate})', raw=True)}, "
                        f"{summary_sql('TRUE', raw=True)} "
                        f"FROM source WHERE ({ADULT_HOUSEHOLD}) AND REGION = ? AND ({eligible})",
                        [code],
                    ).fetchone()
                )
                actual = cube.compare(profile)[code]
                for a, b in zip(
                    (actual.matching, actual.complement, actual.eligible),
                    (expected.matching, expected.complement, expected.eligible),
                    strict=True,
                ):
                    if a.raw_n != b.raw_n or not all(
                        math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-8)
                        for x, y in ((a.sum_w, b.sum_w), (a.sum_w2, b.sum_w2))
                    ):
                        raise ValueError("Regional and raw-source comparisons disagree.")
                checks[code] = True
    finally:
        cube.close()
    return {
        "release_id": manifest["release_id"],
        "artifact_sha256": manifest["artifact_sha256"],
        "parent_release_id": manifest["provenance"]["parent_release_id"],
        "raw_source_checksum_verified": True,
        "national_rollup_passed": True,
        "region_checks": checks,
        "real_data_release_allowed": False,
    }


def open_verified_regional(root: Path, parent: dict) -> RegionalCube | None:
    report_path = root / "data/reports/rp2023-regional-verification.json"
    if not report_path.exists():
        return None
    report = json.loads(report_path.read_text())
    release_id = report.get("release_id", "")
    if not re.fullmatch(r"rp2023-regional-[0-9a-f]{12}", release_id):
        raise ValueError("Invalid regional release identifier.")
    contract = root / "data/mappings/rp2023.yml"
    manifest_path = private_destination(
        root / f"data/staging/{release_id}.json", contract, "staging"
    )
    manifest = json.loads(manifest_path.read_text())
    artifact = private_destination(manifest_path.with_suffix(".parquet"), contract, "staging")
    codes = sorted(yaml.safe_load(contract.read_text())["fields"]["REGION"]["codes"])
    provenance = manifest["provenance"]
    checks = [
        manifest.get("real_data_release_allowed") is False,
        manifest.get("status") == "offline_candidate",
        manifest.get("reference_year") == parent["reference_year"],
        manifest.get("release_id") == report.get("release_id"),
        manifest.get("artifact_sha256") == report.get("artifact_sha256") == sha256_file(artifact),
        manifest.get("region_codes") == codes,
        manifest.get("national_rollup_passed") is True,
        provenance.get("parent_release_id")
        == report.get("parent_release_id")
        == parent["release_id"],
        provenance.get("parent_artifact_sha256") == parent["artifact_sha256"],
        provenance.get("parent_provenance") == parent["provenance"],
        provenance.get("builder_code_sha256") == sha256_file(Path(__file__)),
        report.get("raw_source_checksum_verified") is True,
        report.get("national_rollup_passed") is True,
        report.get("region_checks") == {"01": True, "11": True, "52": True},
        report.get("real_data_release_allowed") is False,
    ]
    if not all(checks):
        raise ValueError("Regional release verification failed; rebuild and verify it.")
    return RegionalCube(artifact, release_id=manifest["release_id"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--verify-source", action="store_true")
    args = parser.parse_args()
    manifest = build_regional_cube(args.root)
    if args.verify_source:
        report = verify_regions(args.root, manifest)
        write_private_report(
            report,
            args.root / "data/reports/rp2023-regional-verification.json",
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
