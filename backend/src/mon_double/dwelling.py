"""Generate the three national RP2023 dwelling-type rates from the reviewed local source."""

import argparse
import json
from math import isclose
from pathlib import Path

import duckdb

from mon_double.local_release import LocalRelease, verified_manifest
from mon_double.profiling import ADULT_HOUSEHOLD, sha256_file
from mon_double.public_cards import public_rate, summary

GROUPS = {"house": ("1",), "flat": ("2",), "other": ("3", "4", "5", "6")}


def dwelling_rates(cells: dict[str, dict]) -> dict:
    expected = {code for codes in GROUPS.values() for code in codes}
    if set(cells) != expected:
        raise ValueError("Unexpected or missing dwelling category in the verified vintage.")
    rates = {}
    for name, codes in GROUPS.items():
        rate = public_rate(
            [cell for code, cell in cells.items() if code in codes],
            [cell for code, cell in cells.items() if code not in codes],
        )
        if rate is None:
            # One exhaustive partition. Even a single hidden value could be recovered
            # from its siblings and the known parent. Withhold the whole partition.
            return {}
        rates[name] = rate
    return rates


def generate(root: Path) -> dict:
    manifest = verified_manifest(root)
    release = LocalRelease(manifest, root)
    try:
        path = root / "data/raw/RP2023_indreg.parquet"
        source_hash = release.manifest["provenance"]["source_sha256"]
        if sha256_file(path) != source_hash:
            raise ValueError("Unverified national source.")
        with duckdb.connect() as db:
            rows = db.execute(
                f"""SELECT TYPL, count(*), fsum(IPONDI), fsum(IPONDI*IPONDI)
                    FROM read_parquet(?) WHERE {ADULT_HOUSEHOLD} GROUP BY TYPL""",
                [str(path)],
            ).fetchall()
            cells = {
                code: {"raw_n": n, "sum_w": weight, "sum_w2": squares}
                for code, n, weight, squares in rows
            }
            total = summary(list(cells.values()))
            n, weight, squares = db.execute(
                "SELECT sum(raw_n), fsum(sum_w), fsum(sum_w2) FROM read_parquet(?)",
                [str(manifest.with_suffix(".parquet"))],
            ).fetchone()
            if total.raw_n != n or not all(
                isclose(a, b, rel_tol=1e-10)
                for a, b in [(total.sum_w, weight), (total.sum_w2, squares)]
            ):
                raise ValueError("Dwelling denominator differs from the verified national cube.")
        return {
            "policy": "rp2023-national-dwelling-v1",
            "source_year": 2023,
            "source_sha256": source_hash,
            "national_release": release.manifest["release_id"],
            "rates": dwelling_rates(cells),
        }
    finally:
        release.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(generate(Path.cwd()), indent=2) + "\n")
