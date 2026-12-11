import csv
from pathlib import Path

import pytest
import yaml

from mon_double.metadata import inspect_metadata

CONTRACT = Path(__file__).resolve().parents[2] / "data/mappings/rp2023.yml"


def write_snapshot(path, mutate=None):
    fields = yaml.safe_load(CONTRACT.read_text())["fields"]
    rows = [
        [field, "Synthetic test label", code, label, details["type"], "3"]
        for field, details in fields.items()
        for code, label in details["codes"].items()
    ]
    if mutate:
        mutate(rows)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(["COD_VAR", "LIB_VAR", "COD_MOD", "LIB_MOD", "TYPE_VAR", "LONG_VAR"])
        writer.writerows(rows)


def test_snapshot_is_metadata_only_and_cannot_enable_real_results(tmp_path):
    path = tmp_path / "metadata.csv"
    write_snapshot(path)
    report = inspect_metadata(path, CONTRACT)
    assert report["status"] == "metadata_snapshot_matches"
    assert report["real_data_release_allowed"] is False
    assert len(report["sha256"]) == 64
    assert "NUMMR" not in report["selected_fields"]


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows.pop(),
        lambda rows: rows.append(rows[0]),
        lambda rows: rows[0].__setitem__(3, "Changed meaning"),
        lambda rows: rows[0].__setitem__(4, "UNKNOWN"),
    ],
)
def test_metadata_drift_blocks_validation(tmp_path, change):
    path = tmp_path / "metadata.csv"
    write_snapshot(path, change)
    with pytest.raises(ValueError):
        inspect_metadata(path, CONTRACT)


def test_wrong_file_rejected(tmp_path):
    path = tmp_path / "metadata.csv"
    path.write_text("<html>Service unavailable</html>")
    with pytest.raises(ValueError, match="schema"):
        inspect_metadata(path, CONTRACT)


def test_no_identifying_or_sensitive_fields_in_projection():
    fields = yaml.safe_load(CONTRACT.read_text())["fields"]
    assert set(fields) == {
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
    }
