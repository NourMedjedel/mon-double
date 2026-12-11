"""Independent checks against published MEN7 marginals, not synthetic truth."""

import csv
from pathlib import Path
from typing import TYPE_CHECKING

from mon_double.contracts import Profile

if TYPE_CHECKING:
    from mon_double.real_statistics import NationalCube

BANDS = {
    "25_29": ("25 à 29 ans",),
    "30_39": ("30 à 34 ans", "35 à 39 ans"),
    "40_49": ("40 à 44 ans", "45 à 49 ans"),
    "50_64": ("50 à 54 ans", "55 à 59 ans", "60 à 64 ans"),
    "65_plus": ("65 à 69 ans", "70 à 74 ans", "75 à 79 ans", "80 ans ou plus"),
}
TABLE_TITLE = "MEN7 - Âge quinquennal - Sexe : Ensemble"


def read_men7(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream, delimiter=";"))
    if len(rows) < 2 or rows[0] != [
        "MEN7 - Population des ménages par sexe, âge et mode de cohabitation en 2023"
    ]:
        raise ValueError("Unexpected official reference vintage or title.")
    if rows[1] != ["France entière"]:
        raise ValueError("Unexpected official reference geography.")
    start = rows.index([TABLE_TITLE]) + 1
    header = rows[start]
    if header[0] != "Mode de cohabitation":
        raise ValueError("Official reference schema changed.")
    alone, total = header.index("Personnes vivant seules"), header.index("Ensemble")
    values = {}
    for row in rows[start + 1 :]:
        if not row or row[0] == "Ensemble":
            break
        if row[0] in values:
            raise ValueError("Duplicate official reference age band.")
        values[row[0]] = {"alone": int(row[alone]), "total": int(row[total])}
    if not set(age for ages in BANDS.values() for age in ages).issubset(values):
        raise ValueError("Missing official reference age bands.")
    return values


def compare_men7(cube: "NationalCube", reference: dict) -> dict:
    checks = {}
    for age_band, source_bands in BANDS.items():
        for column in ("total", "alone"):
            values = {"age_band": age_band}
            if column == "alone":
                values["cohabitation"] = "alone"
            actual = cube.compare(Profile(**values)).matching.sum_w
            expected = sum(reference[age][column] for age in source_bands)
            # Each official source cell is already rounded to a whole person.
            tolerance = len(source_bands) * 0.5 + 0.01
            difference = abs(actual - expected)
            if difference > tolerance:
                raise ValueError("Independent official marginal check failed; review required.")
            checks[f"{age_band}_{column}"] = {
                "absolute_difference": difference,
                "rounding_tolerance": tolerance,
                "passed": True,
            }
    return {
        "checks": checks,
        "limitations": [
            "Checks five age bands and living-alone marginals, not every joint combination.",
            "The published 15-19 band cannot isolate ages 18-19, so 18-24 is not checked here.",
        ],
    }
