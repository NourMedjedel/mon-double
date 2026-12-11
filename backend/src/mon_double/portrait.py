"""Deterministic weighted card generation, restricted to the synthetic fixture."""

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal
from math import fsum

from mon_double.contracts import (
    EMPLOYED,
    QUESTIONS,
    Criterion,
    Metric,
    PortraitCard,
    PortraitResponse,
    Profile,
)
from mon_double.demo_data import DIMENSIONS
from mon_double.weights import WeightSummary


def summarize_cells(cells: list[dict]) -> WeightSummary:
    return WeightSummary(
        sum(cell["raw_n"] for cell in cells),
        fsum(cell["sum_w"] for cell in cells),
        fsum(cell["sum_w2"] for cell in cells),
    )


def supported(summary: WeightSummary) -> bool:
    # Demo-only implementation of the proposed guards. Not approval for real-data publication.
    return summary.raw_n >= 100 and summary.effective_n >= 100 and summary.sum_w >= 500


def create_portrait(profile: Profile, snapshot: dict) -> PortraitResponse:
    if snapshot.get("data_kind") != "synthetic":
        raise ValueError("Real-data portraits are disabled.")
    values = profile.model_dump(mode="json")
    selected = {field: values[field] for field in DIMENSIONS if values[field] is not None}
    eligible = [
        cell
        for cell in snapshot["cells"]
        if profile.commute is None or cell["activity"] in EMPLOYED
    ]
    matching = [
        cell for cell in eligible if all(cell[key] == value for key, value in selected.items())
    ]
    complement = [
        cell for cell in eligible if not all(cell[key] == value for key, value in selected.items())
    ]
    numerator, other, denominator = map(summarize_cells, (matching, complement, eligible))
    ready = denominator.raw_n >= 1000 and supported(numerator) and supported(other)
    metric = None
    if ready:
        percentage = Decimal(str(numerator.sum_w)) / Decimal(str(denominator.sum_w)) * 100
        metric = Metric(value=float(percentage.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)))
    criteria = [
        Criterion(
            id=field,
            value=value,
            label=next(
                option["label"]
                for option in QUESTIONS[field]["options"]
                if option["value"] == value
            ),
        )
        for field, value in selected.items()
    ]
    evidence = hashlib.sha256(
        json.dumps(
            {
                "release": snapshot["release_id"],
                "criteria": selected,
                "methodology": "synthetic-guards-v1",
            },
            sort_keys=True,
        ).encode()
    )
    denominator_label = (
        "Adultes en emploi de l’échantillon fictif"
        if profile.commute is not None
        else "Adultes de l’échantillon fictif"
    )
    return PortraitResponse(
        release_id=snapshot["release_id"],
        scope="Échantillon synthétique d’adultes vivant en ménage ordinaire.",
        cards=[
            PortraitCard(
                status="ready" if ready else "suppressed",
                headline="Votre profil, dans notre mini-monde."
                if ready
                else "Ici, on manque de recul.",
                metric=metric,
                denominator_label=denominator_label,
                criteria_used=criteria,
                evidence_id=f"demo-{evidence.hexdigest()[:12]}",
                caveat=(
                    "Données entièrement fictives. "
                    "Ce résultat ne décrit pas la population française."
                ),
            )
        ],
        warnings=["Démonstration synthétique : aucune conclusion sur votre rareté réelle."],
    )
