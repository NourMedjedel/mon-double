"""One versioned questionnaire drives API validation and the French interface."""

import json
from enum import Enum
from importlib.resources import files
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

QUESTIONNAIRE = json.loads(files("mon_double").joinpath("resources/questionnaire.json").read_text())
QUESTIONS = {question["id"]: question for question in QUESTIONNAIRE["questions"]}
EMPLOYED = frozenset({"employed_salaried", "employed_own_account", "employed_other"})


def question_enum(name: str, field: str):
    return Enum(
        name,
        {f"OPTION_{i}": opt["value"] for i, opt in enumerate(QUESTIONS[field]["options"])},
        type=str,
    )


AgeBand = question_enum("AgeBand", "age_band")
Cohabitation = question_enum("Cohabitation", "cohabitation")
Activity = question_enum("Activity", "activity")
Education = question_enum("Education", "education")
Housing = question_enum("Housing", "housing")
Commute = question_enum("Commute", "commute")


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile_version: Literal["demo-v1"] = "demo-v1"
    age_band: AgeBand
    cohabitation: Cohabitation | None = None
    activity: Activity | None = None
    education: Education | None = None
    housing: Housing | None = None
    commute: Commute | None = None

    @model_validator(mode="after")
    def applicable_commute(self):
        if self.commute is not None and self.activity is not None:
            if self.activity.value not in EMPLOYED:
                raise ValueError("Commute only applies to people in employment.")
        return self


class Metric(BaseModel):
    value: float = Field(gt=0, lt=100)
    unit: Literal["percent"] = "percent"
    rounding: Literal["one_decimal_half_up", "threshold_bound"] = "one_decimal_half_up"
    operator: Literal["eq", "lt", "gt"] = "eq"


class Criterion(BaseModel):
    id: str
    label: str
    value: str


class PortraitCard(BaseModel):
    id: Literal["profile_frequency"] = "profile_frequency"
    type: Literal["joint_frequency"] = "joint_frequency"
    status: Literal["ready", "suppressed"]
    headline: str
    metric: Metric | None = None
    denominator_label: str
    criteria_used: list[Criterion]
    evidence_id: str
    caveat: str


class AgeFeature(BaseModel):
    criterion: Criterion
    category_label: str
    status: Literal["ready", "suppressed"]
    cohort_metric: Metric | None = None
    comparator_metric: Metric | None = None
    delta_points: float | None = Field(default=None, ge=-100, le=100)


class AgeCard(BaseModel):
    id: Literal["age_comparison"] = "age_comparison"
    status: Literal["ready", "suppressed", "not_applicable"]
    headline: str = "Dans votre tranche d’âge."
    age_label: str
    population_label: str
    denominator_label: str
    comparator_label: str
    features: list[AgeFeature]
    evidence_id: str
    caveat: str = "Un critère à la fois, sans cumuler les autres réponses."


class RegionalCard(BaseModel):
    id: Literal["regional_mirror"] = "regional_mirror"
    release_id: str
    status: Literal["ready", "suppressed", "not_applicable"]
    headline: str
    message: str
    region_code: str | None = None
    region_label: str | None = None
    metric: Metric | None = None
    national_metric: Metric | None = None
    compared_regions: int = 0
    denominator_label: str
    evidence_id: str


ResultCard = Annotated[PortraitCard | AgeCard | RegionalCard, Field(discriminator="id")]


class PortraitResponse(BaseModel):
    release_id: str
    methodology_version: Literal[
        "synthetic-guards-v1", "rp2023-local-guards-v1", "rp2023-comparisons-local-v1"
    ] = "synthetic-guards-v1"
    data_kind: Literal["synthetic", "insee"] = "synthetic"
    reference_year: Literal[2023] | None = None
    source_url: Literal["https://www.insee.fr/fr/statistiques/9004831"] | None = None
    attribution: str | None = None
    scope: str
    cards: list[ResultCard] = Field(min_length=1, max_length=3)
    warnings: list[str]
