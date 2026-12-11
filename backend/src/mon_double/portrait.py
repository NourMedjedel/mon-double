"""Deterministic cards with support guards and bounded display at extreme rates."""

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
    # Local engineering guards, never authorization for public real-data release.
    return summary.raw_n >= 100 and summary.effective_n >= 100 and summary.sum_w >= 500


def percentage_metric(numerator: float, denominator: float) -> Metric:
    percentage = Decimal(str(numerator)) / Decimal(str(denominator)) * 100
    if not 0 < percentage < 100:
        raise ValueError(
            "A publishable metric requires supported matching and complementary cells."
        )
    if percentage < Decimal("0.1"):
        return Metric(value=0.1, operator="lt", rounding="threshold_bound")
    if percentage > Decimal("99.9"):
        return Metric(value=99.9, operator="gt", rounding="threshold_bound")
    return Metric(value=float(percentage.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)))


def build_card(
    profile: Profile,
    numerator: WeightSummary,
    complement: WeightSummary,
    denominator: WeightSummary,
    release_id: str,
    *,
    real: bool = False,
) -> PortraitCard:
    values = profile.model_dump(mode="json")
    selected = {field: values[field] for field in DIMENSIONS if values[field] is not None}
    ready = denominator.raw_n >= 1000 and supported(numerator) and supported(complement)
    criteria = [
        Criterion(
            id=field,
            value=value,
            label=next(
                opt["label"] for opt in QUESTIONS[field]["options"] if opt["value"] == value
            ),
        )
        for field, value in selected.items()
    ]
    # Hash only public inputs and versions, never a hidden or unrounded statistic.
    evidence = hashlib.sha256(
        json.dumps(
            {
                "release": release_id,
                "criteria": selected,
                "methodology": "rp2023-local-guards-v1" if real else "synthetic-guards-v1",
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()[:12]
    population = "Adultes en emploi" if profile.commute is not None else "Adultes"
    population += " en logement ordinaire" if real else " de l’échantillon fictif"
    return PortraitCard(
        status="ready" if ready else "suppressed",
        headline=(
            "Votre profil, dans la France de 2023."
            if real
            else "Votre profil, dans notre mini-monde."
        )
        if ready
        else "Ici, on manque de recul.",
        metric=percentage_metric(numerator.sum_w, denominator.sum_w) if ready else None,
        denominator_label=population,
        criteria_used=criteria,
        evidence_id=f"{'rp2023' if real else 'demo'}-{evidence}",
        caveat=(
            "Estimation pondérée issue du RP2023, France hors Mayotte. "
            "Elle ne décrit pas la population actuelle ni un nombre exact de doubles."
        )
        if real
        else "Données entièrement fictives. Ce résultat ne décrit pas la population française.",
    )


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
    return PortraitResponse(
        release_id=snapshot["release_id"],
        scope="Échantillon synthétique d’adultes vivant en ménage ordinaire.",
        cards=[build_card(profile, numerator, other, denominator, snapshot["release_id"])],
        warnings=["Démonstration synthétique : aucune conclusion sur votre rareté réelle."],
    )
