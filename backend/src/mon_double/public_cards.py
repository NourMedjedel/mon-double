"""Export a finite, rounded card catalogue; never export the private questionnaire cubes.

Policy and the deliberately restricted query family are reviewed in docs/PUBLIC_RELEASE.md.
"""

import argparse
import hashlib
import json
from collections import defaultdict
from math import fsum
from pathlib import Path

import duckdb

from mon_double.contracts import EMPLOYED, QUESTIONNAIRE
from mon_double.local_release import LocalRelease, verified_manifest
from mon_double.normalization import DIMENSIONS
from mon_double.portrait import percentage_metric
from mon_double.weights import WeightSummary

POLICY = "rp2023-public-cards-v1"


def summary(cells: list[dict]) -> WeightSummary:
    return WeightSummary(
        sum(cell["raw_n"] for cell in cells),
        fsum(cell["sum_w"] for cell in cells),
        fsum(cell["sum_w2"] for cell in cells),
    )


def strong(total: WeightSummary) -> bool:
    return total.raw_n >= 500 and total.effective_n >= 500 and total.sum_w >= 5000


def public_rate(matching: list[dict], others: list[dict]) -> list | None:
    numerator, complement = summary(matching), summary(others)
    if not strong(numerator) or not strong(complement):
        return None
    metric = percentage_metric(numerator.sum_w, numerator.sum_w + complement.sum_w)
    return [metric.value, metric.operator]


def profile_key(cell: dict) -> str:
    return "|".join(cell[field] or "-" for field in DIMENSIONS)


def secondary_suppression(cells: list[dict], visible: set[int]) -> set[int]:
    """Hide a second cell when a released parent would leave one hidden positive child.

    Covers the actual released age/marginal parents and national/regional relationships.
    This is complementary suppression, not a claim of differential privacy.
    """
    groups = defaultdict(list)
    for index, cell in enumerate(cells):
        geography = cell["region"]
        universes = ["all", "employed"] if cell["activity"] in EMPLOYED else ["all"]
        for universe in universes:
            for age in ("*", cell["age_band"]):
                groups[(geography, universe, age, "*", "*")].append(index)
                if geography == "national":
                    for field in DIMENSIONS[1:]:
                        if cell[field] is not None:
                            groups[(geography, universe, age, field, cell[field])].append(index)
        if geography != "national":
            groups[("across_regions", profile_key(cell))].append(index)
    visible = set(visible)
    changed = True
    while changed:
        changed = False
        for indices in groups.values():
            hidden = [index for index in indices if index not in visible]
            published = [index for index in indices if index in visible]
            if len(hidden) == 1 and published:
                visible.remove(min(published, key=lambda index: (cells[index]["sum_w"], index)))
                changed = True
    return visible


def catalogue(national: list[dict], regional: list[dict], labels: dict[str, str]) -> dict:
    cells = [{**cell, "region": "national"} for cell in national] + regional
    denominators = {}
    for geography in ["national", *labels]:
        subset = [cell for cell in cells if cell["region"] == geography]
        denominators[geography] = {
            "all": subset,
            "employed": [cell for cell in subset if cell["activity"] in EMPLOYED],
        }
    totals = {
        geography: {universe: summary(rows) for universe, rows in groups.items()}
        for geography, groups in denominators.items()
    }
    candidates = set()
    for index, cell in enumerate(cells):
        universe = "employed" if cell["commute"] is not None else "all"
        rest = totals[cell["region"]][universe]
        own = summary([cell])
        complement = WeightSummary(
            rest.raw_n - own.raw_n, rest.sum_w - own.sum_w, rest.sum_w2 - own.sum_w2
        )
        if strong(own) and strong(complement):
            candidates.add(index)
    visible = secondary_suppression(cells, candidates)
    profiles = {}
    for index, cell in enumerate(cells):
        if index not in visible:
            continue
        key = profile_key(cell)
        universe = "employed" if cell["commute"] is not None else "all"
        denominator = totals[cell["region"]][universe].sum_w
        metric = percentage_metric(cell["sum_w"], denominator)
        rate = [metric.value, metric.operator]
        if cell["region"] == "national":
            profiles[key] = {"rate": rate, "regions": {}}
    for index, cell in enumerate(cells[len(national) :], start=len(national)):
        key = profile_key(cell)
        if index in visible and key in profiles:
            universe = "employed" if cell["commute"] is not None else "all"
            denominator = totals[cell["region"]][universe].sum_w
            metric = percentage_metric(cell["sum_w"], denominator)
            profiles[key]["regions"][cell["region"]] = [metric.value, metric.operator]

    ages, age_regions, marginals = {}, {}, {}
    for age in QUESTIONNAIRE["questions"][0]["options"]:
        band = age["value"]
        ages[band] = public_rate(
            [c for c in national if c["age_band"] == band],
            [c for c in national if c["age_band"] != band],
        )
        age_regions[band] = {}
        for code in labels:
            subset = denominators[code]["all"]
            rate = public_rate(
                [c for c in subset if c["age_band"] == band],
                [c for c in subset if c["age_band"] != band],
            )
            if rate is not None:
                age_regions[band][code] = rate
        for universe in ("all", "employed"):
            eligible = denominators["national"][universe]
            cohort = [cell for cell in eligible if cell["age_band"] == band]
            for question in QUESTIONNAIRE["questions"][1:]:
                field = question["id"]
                if field == "commute" and universe != "employed":
                    continue
                for option in question["options"]:
                    value = option["value"]
                    pair = [
                        public_rate(
                            [c for c in group if c[field] == value],
                            [c for c in group if c[field] != value],
                        )
                        for group in (cohort, eligible)
                    ]
                    if all(rate is not None for rate in pair):
                        marginals[f"{universe}/{band}/{field}/{value}"] = pair
    return {"profiles": profiles, "ages": ages, "age_regions": age_regions, "marginals": marginals}


def export(root: Path, output: Path) -> dict:
    release = LocalRelease(verified_manifest(root), root)
    try:
        if release.regions is None:
            raise ValueError("Verified regional source is required.")
        parent = release.manifest
        regional_path = root / "data/staging" / f"{release.regions.release_id}.parquet"
        with duckdb.connect() as connection:

            def read(path):
                cursor = connection.execute("SELECT * FROM read_parquet(?)", [str(path)])
                names = [col[0] for col in cursor.description]
                return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

            national = read(verified_manifest(root).with_suffix(".parquet"))
            regional = read(regional_path)
        data = catalogue(national, regional, release.region_labels)
        provenance = {
            "national_release": parent["release_id"],
            "national_checksum": parent["artifact_sha256"],
            "regional_release": release.regions.release_id,
            "policy": POLICY,
        }
        payload = {
            "data_kind": "insee",
            "reference_year": 2023,
            "source_url": parent["source_url"],
            "policy": POLICY,
            "provenance": provenance,
            "region_labels": release.region_labels,
            **data,
        }
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        result = {"release_id": f"rp2023-public-cards-{digest[:12]}", **payload}
        serialized = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        if any(f'"{key}"' in serialized for key in ("raw_n", "sum_w", "sum_w2", "effective_n")):
            raise ValueError("Internal statistics cannot enter the public catalogue.")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(serialized + "\n")
        return {
            "release_id": result["release_id"],
            "published_profiles": len(data["profiles"]),
            "artifact_bytes": output.stat().st_size,
        }
    finally:
        release.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.root, args.output), indent=2))


if __name__ == "__main__":
    main()
