import json

import duckdb
import pytest
from test_profiling import CONTRACT, write_source

from mon_double.benchmarking import build_and_measure
from mon_double.profiling import profile_source


def test_candidate_roundtrip_matches_source_without_identifier_leakage(tmp_path):
    source = tmp_path / "source.parquet"
    write_source(source)
    contract = tmp_path / "data/mappings/contract.yml"
    contract.parent.mkdir(parents=True)
    contract.write_bytes(CONTRACT.read_bytes())
    profile = profile_source(source, contract)
    artifact = tmp_path / "data/staging/candidate.parquet"
    report = build_and_measure(source, contract, profile, artifact, repetitions=1)
    assert report["real_data_release_allowed"] is False
    assert report["artifact_bytes"] > 0
    assert all(value["numerical_equivalence_passed"] for value in report["measurements"].values())
    assert "PRIVATE_CANARY" not in json.dumps(report)
    with duckdb.connect() as connection:
        relation = connection.read_parquet(str(artifact))
        assert "NUMMR" not in relation.columns
        assert "AGEREV" not in relation.columns
        assert connection.execute(
            "SELECT SUM(raw_n) FROM read_parquet(?)", [str(artifact)]
        ).fetchone() == (19,)


def test_failed_quality_gates_block_build(tmp_path):
    with pytest.raises(ValueError, match="quality"):
        build_and_measure(tmp_path / "missing", CONTRACT, {}, tmp_path / "candidate.parquet")


def test_checksum_change_blocks_build(tmp_path):
    source = tmp_path / "source.parquet"
    write_source(source)
    profile = profile_source(source, CONTRACT)
    profile["input_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="checksum"):
        build_and_measure(source, CONTRACT, profile, tmp_path / "candidate.parquet")


def test_public_destination_is_rejected(tmp_path):
    source = tmp_path / "source.parquet"
    write_source(source)
    profile = profile_source(source, CONTRACT)
    with pytest.raises(ValueError, match="ignored"):
        build_and_measure(source, CONTRACT, profile, tmp_path / "public.parquet")
