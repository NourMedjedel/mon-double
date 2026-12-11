import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pytest
import yaml
from test_profiling import CONTRACT, write_source

from mon_double.benchmarking import AGE_BAND, build_and_measure
from mon_double.contracts import Profile
from mon_double.normalization import projection_sql, validate_mapping_contract
from mon_double.profiling import profile_source
from mon_double.real_statistics import NationalCube, build_national_cube, verify_and_measure

ROOT = Path(__file__).resolve().parents[2]


def prepare(root, mutate=None):
    """Use small synthetic source rows, never the real local file, in CI."""
    for folder in ("data/raw", "data/mappings", "data/reports", "data/staging"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    source = root / "data/raw/RP2023_indreg.parquet"
    write_source(source, mutate)
    contract = root / "data/mappings/rp2023.yml"
    contract.write_bytes(CONTRACT.read_bytes())
    profile = profile_source(source, contract)
    (root / "data/reports/rp2023-profile.json").write_text(json.dumps(profile))
    candidate = build_and_measure(
        source, contract, profile, root / "data/staging/rp2023-candidate.parquet", repetitions=1
    )
    (root / "data/reports/rp2023-benchmark.json").write_text(json.dumps(candidate))
    registry = yaml.safe_load((ROOT / "data/sources.yml").read_text())
    registry["sources"]["rp2023_indreg"]["national_data"]["sha256"] = profile["input_sha256"]
    (root / "data/sources.yml").write_text(yaml.safe_dump(registry))


def test_compact_cube_partitions_weights_and_skips_inapplicable_commute(tmp_path):
    prepare(tmp_path)
    manifest = build_national_cube(tmp_path)
    assert manifest["total_raw_n"] == 19
    assert manifest["total_sum_w"] == 44.5
    assert manifest["aggregate_cells"] == 2  # 17 regional cells merge into one national cell.
    assert manifest["real_data_release_allowed"] is False
    assert manifest["status"] == "offline_candidate"
    with NationalCube(Path(manifest["artifact_path"])) as cube:
        age = cube.compare(Profile(age_band="30_39"))
        assert age.matching.sum_w == 42.5
        assert age.complement.sum_w == 2
        assert age.eligible.sum_w == 44.5
        working = cube.compare(Profile(age_band="30_39", commute="public_transit"))
        assert working.eligible.sum_w == 42.5
        assert working.matching.sum_w == 42.5
        assert working.complement.raw_n == 0
        absent = cube.compare(Profile(age_band="30_39", housing="rent_free"))
        assert absent.matching.raw_n == 0
        assert absent.complement == absent.eligible
    with duckdb.connect() as connection:
        names = connection.read_parquet(manifest["artifact_path"]).columns
        assert "REGION" not in names and "NUMMR" not in names and "AGEREV" not in names


def test_unchanged_input_reuses_verified_artifact_and_corrupt_cache_is_rebuilt(tmp_path):
    prepare(tmp_path)
    first = build_national_cube(tmp_path)
    artifact = Path(first["artifact_path"])
    modified = artifact.stat().st_mtime_ns
    assert build_national_cube(tmp_path)["cache_hit"] is True
    assert artifact.stat().st_mtime_ns == modified
    artifact.write_bytes(b"corrupt")
    rebuilt = build_national_cube(tmp_path)
    assert rebuilt["cache_hit"] is False
    assert rebuilt["artifact_sha256"] == first["artifact_sha256"]


def test_cached_release_does_not_bypass_failed_provenance(tmp_path):
    prepare(tmp_path)
    build_national_cube(tmp_path)
    report_path = tmp_path / "data/reports/rp2023-profile.json"
    report = json.loads(report_path.read_text())
    report["data_quality_passed"] = False
    report_path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match="provenance"):
        build_national_cube(tmp_path)


@pytest.mark.parametrize("column,value", [(7, "ZZZ"), (4, "23"), (8, "ZZ")])
def test_known_but_ineligible_categories_do_not_get_silently_discarded(tmp_path, column, value):
    def mutate(rows):
        rows[0][column] = value
        if column == 4:
            rows[0][6], rows[0][9] = "ZZZ", "Z"

    prepare(tmp_path, mutate)
    with pytest.raises(ValueError, match="Unmapped"):
        build_national_cube(tmp_path)


def test_nonemployed_status_inconsistency_is_not_reclassified(tmp_path):
    prepare(tmp_path, lambda rows: rows[17].__setitem__(6, "111"))
    with pytest.raises(ValueError, match="applicability"):
        build_national_cube(tmp_path)


def test_approved_scope_exclusion_survives_normalization(tmp_path):
    prepare(tmp_path, lambda rows: rows[0].__setitem__(3, "40"))
    manifest = build_national_cube(tmp_path)
    assert manifest["total_raw_n"] == 18
    assert manifest["total_sum_w"] == 44


def test_reader_loads_once_and_serializes_concurrent_queries(tmp_path):
    prepare(tmp_path)
    manifest = build_national_cube(tmp_path)
    artifact = Path(manifest["artifact_path"])
    with NationalCube(artifact) as cube:
        artifact.unlink()  # Subsequent comparisons must work without any file reads.
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(cube.compare, [Profile(age_band="30_39")] * 12))
        assert all(result.matching.sum_w == 42.5 for result in results)


def test_independent_raw_checks_and_stale_source_detection(tmp_path):
    prepare(tmp_path)
    manifest = build_national_cube(tmp_path)
    report = verify_and_measure(tmp_path, manifest, repetitions=1)
    assert len(report["measurements"]) == 5
    assert all(case["equivalence_passed"] for case in report["measurements"].values())
    assert report["real_data_release_allowed"] is False
    (tmp_path / "data/raw/RP2023_indreg.parquet").write_bytes(b"changed")
    with pytest.raises(ValueError, match="source checksum"):
        verify_and_measure(tmp_path, manifest, repetitions=1)


def test_public_directory_redirection_is_rejected(tmp_path):
    prepare(tmp_path)
    target = tmp_path / "docs"
    target.mkdir()
    # Redirect just the output manifest after a valid build.
    manifest = build_national_cube(tmp_path)
    manifest_path = Path(manifest["artifact_path"]).with_suffix(".json")
    manifest_path.unlink()
    manifest_path.symlink_to(target / "leak.json")
    with pytest.raises(ValueError, match="ignored"):
        build_national_cube(tmp_path)
    assert not (target / "leak.json").exists()


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({"MOCO": "11", "DIPL": "105", "STOCD": "22"}, ("child_in_family", "secondary", "tenant")),
        ({"MOCO": "12", "DIPL": "106", "STOCD": "23"}, ("child_in_family", "secondary", "tenant")),
        ({"DIPL": "108"}, ("alone", "higher", "tenant")),
        ({"DIPL": "109"}, ("alone", "higher", "tenant")),
        ({"DIPL": "111"}, ("alone", "higher", "tenant")),
    ],
)
def test_merged_source_categories(changes, expected):
    row = {
        "age_band": "30_39",
        "MOCO": "32",
        "TACT": "11",
        "STAT": "111",
        "DIPL": "110",
        "STOCD": "21",
        "TRANS": "6",
        "raw_n": 1,
        "sum_w": 0.5,
        "sum_w2": 0.25,
        **changes,
    }
    with duckdb.connect() as connection:
        columns = ",".join(f"? AS {key}" for key in row)
        result = connection.execute(
            f"SELECT {projection_sql()} FROM (SELECT {columns})", list(row.values())
        ).fetchone()
    assert (result[1], result[3], result[4]) == expected


def test_mapping_still_agrees_with_verified_official_codes():
    validate_mapping_contract(yaml.safe_load(CONTRACT.read_text()))


@pytest.mark.parametrize(
    "age,expected",
    [
        (18, "18_24"),
        (24, "18_24"),
        (25, "25_29"),
        (29, "25_29"),
        (30, "30_39"),
        (39, "30_39"),
        (40, "40_49"),
        (49, "40_49"),
        (50, "50_64"),
        (64, "50_64"),
        (65, "65_plus"),
        (120, "65_plus"),
    ],
)
def test_source_age_band_boundaries(age, expected):
    with duckdb.connect() as connection:
        actual = connection.execute(
            f"SELECT {AGE_BAND} FROM (SELECT ? AS AGEREV)", [str(age)]
        ).fetchone()[0]
    assert actual == expected
