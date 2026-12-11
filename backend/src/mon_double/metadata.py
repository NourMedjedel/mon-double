"""Validate official metadata against a reviewed, selected-field snapshot, without microdata."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import yaml


def inspect_metadata(path: Path, contract: Path) -> dict:
    expected = yaml.safe_load(contract.read_text(encoding="utf-8"))["fields"]
    fields = {}
    required = {"COD_VAR", "LIB_VAR", "COD_MOD", "LIB_MOD", "TYPE_VAR", "LONG_VAR"}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected metadata CSV schema.")
        for row in reader:
            field = row["COD_VAR"]
            if field not in expected:
                continue
            entry = fields.setdefault(field, {"type": row["TYPE_VAR"], "codes": {}})
            if row["TYPE_VAR"] != entry["type"] or row["COD_MOD"] in entry["codes"]:
                raise ValueError(f"Inconsistent or duplicate metadata for {field}.")
            entry["codes"][row["COD_MOD"]] = row["LIB_MOD"]
    if fields != {
        key: {"type": val["type"], "codes": val["codes"]} for key, val in expected.items()
    }:
        raise ValueError("Source categories or labels changed; mapping review is required.")
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "selected_fields": sorted(fields),
        "status": "metadata_snapshot_matches",
        "real_data_release_allowed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata_csv", type=Path)
    parser.add_argument("--contract", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(inspect_metadata(args.metadata_csv, args.contract), indent=2))


if __name__ == "__main__":
    main()
