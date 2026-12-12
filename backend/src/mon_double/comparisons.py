"""Local age and regional cards. Support checks precede all displayed statistics."""

import hashlib
import json
from decimal import Decimal

from mon_double.contracts import QUESTIONS, AgeCard, AgeFeature, Criterion, Profile, RegionalCard
from mon_double.normalization import DIMENSIONS
from mon_double.portrait import percentage_metric, supported
from mon_double.real_statistics import Comparison, NationalCube

POLICY_VERSION = "rp2023-comparisons-local-v1"


def evidence_id(kind: str, profile: Profile, release_id: str) -> str:
    public = {
        "kind": kind,
        "profile": profile.model_dump(mode="json", exclude_none=True),
        "release": release_id,
        "policy": POLICY_VERSION,
    }
    return f"{kind}-{hashlib.sha256(json.dumps(public, sort_keys=True).encode()).hexdigest()[:12]}"


def usable(result: Comparison) -> bool:
    return (
        result.eligible.raw_n >= 1000
        and supported(result.matching)
        and supported(result.complement)
    )


def criterion(field: str, value: str) -> Criterion:
    option = next(option for option in QUESTIONS[field]["options"] if option["value"] == value)
    return Criterion(id=field, value=value, label=option["label"])


def age_card(profile: Profile, cube: NationalCube, release_id: str) -> AgeCard:
    values = profile.model_dump(mode="json")
    features = []
    for field in DIMENSIONS[1:]:
        if values[field] is None:
            continue
        cohort = cube.characteristic(profile, field, within_age=True)
        comparator = cube.characteristic(profile, field, within_age=False)
        if not usable(cohort) or not usable(comparator):
            features.append(
                AgeFeature(
                    criterion=criterion(field, values[field]),
                    category_label=QUESTIONS[field]["short_label"],
                    status="suppressed",
                )
            )
            continue
        cohort_metric = percentage_metric(cohort.matching.sum_w, cohort.eligible.sum_w)
        comparator_metric = percentage_metric(comparator.matching.sum_w, comparator.eligible.sum_w)
        delta = None
        if cohort_metric.operator == comparator_metric.operator == "eq":
            # Do not leak extra precision or contradict the two displayed rates.
            delta = float(Decimal(str(cohort_metric.value)) - Decimal(str(comparator_metric.value)))
        features.append(
            AgeFeature(
                criterion=criterion(field, values[field]),
                category_label=QUESTIONS[field]["short_label"],
                status="ready",
                cohort_metric=cohort_metric,
                comparator_metric=comparator_metric,
                delta_points=delta,
            )
        )
    age_label = criterion("age_band", values["age_band"]).label
    population = "Adultes en emploi" if profile.commute is not None else "Adultes"
    return AgeCard(
        status="ready"
        if any(f.status == "ready" for f in features)
        else "suppressed"
        if features
        else "not_applicable",
        age_label=age_label,
        population_label=f"{population} en logement ordinaire",
        denominator_label=f"{population} · {age_label} · logement ordinaire",
        comparator_label=f"{population} de tous âges en logement ordinaire",
        features=features,
        evidence_id=evidence_id("age", profile, release_id),
    )


def regional_card(
    profile: Profile,
    national: Comparison,
    regions: dict[str, Comparison] | None,
    labels: dict[str, str],
    release_id: str,
) -> RegionalCard:
    population = "Adultes en emploi" if profile.commute is not None else "Adultes"
    common = {
        "release_id": release_id,
        "denominator_label": f"{population} en logement ordinaire dans chaque région",
        "evidence_id": evidence_id("region", profile, release_id),
    }
    if not any(profile.model_dump(mode="json")[field] is not None for field in DIMENSIONS[1:]):
        return RegionalCard(
            status="not_applicable",
            headline="Un écho régional.",
            message="Ajoutez une réponse en plus de l’âge pour explorer les régions.",
            **common,
        )
    if regions is None:
        return RegionalCard(
            status="not_applicable",
            headline="Un écho régional.",
            message="La comparaison régionale n’est pas disponible dans cet aperçu.",
            **common,
        )
    eligible = [(code, result) for code, result in regions.items() if usable(result)]
    if len(eligible) < 3 or not usable(national):
        return RegionalCard(
            status="suppressed",
            headline="Un peu trop tôt pour situer ce profil.",
            message=(
                "Pas assez de régions avec un résultat suffisamment soutenu "
                "pour comparer ce profil complet."
            ),
            **common,
        )
    ordered = sorted(
        eligible, key=lambda pair: pair[1].matching.sum_w / pair[1].eligible.sum_w, reverse=True
    )
    code, winner = ordered[0]
    runner = ordered[1][1]
    metric = percentage_metric(winner.matching.sum_w, winner.eligible.sum_w)
    second = percentage_metric(runner.matching.sum_w, runner.eligible.sum_w)
    raw_gap = (
        winner.matching.sum_w / winner.eligible.sum_w * 100
        - runner.matching.sum_w / runner.eligible.sum_w * 100
    )
    display_gap = Decimal(str(metric.value)) - Decimal(str(second.value))
    if (
        metric.operator != "eq"
        or second.operator != "eq"
        or raw_gap < 0.2
        or display_gap < Decimal("0.2")
    ):
        return RegionalCard(
            status="suppressed",
            headline="Des taux trop proches pour trancher.",
            message=(
                "On préfère ne pas désigner une région quand les fréquences "
                "sont trop proches à la précision affichée."
            ),
            **common,
        )
    return RegionalCard(
        status="ready",
        headline="Un écho régional.",
        message=(
            f"Le profil complet est le plus fréquent ici parmi les {len(eligible)} "
            f"régions suffisamment soutenues, sur {len(labels)}."
        ),
        region_code=code,
        region_label=labels[code],
        metric=metric,
        national_metric=percentage_metric(national.matching.sum_w, national.eligible.sum_w),
        compared_regions=len(eligible),
        **common,
    )
