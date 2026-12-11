"""One versioned questionnaire drives API validation and the French interface."""

import json
from enum import Enum
from importlib.resources import files
from typing import Literal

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


class PortraitResponse(BaseModel):
    release_id: str
    methodology_version: Literal["synthetic-guards-v1", "rp2023-local-guards-v1"] = (
        "synthetic-guards-v1"
    )
    data_kind: Literal["synthetic", "insee"] = "synthetic"
    reference_year: Literal[2023] | None = None
    source_url: Literal["https://www.insee.fr/fr/statistiques/9004831"] | None = None
    attribution: str | None = None
    scope: str
    cards: list[PortraitCard] = Field(min_length=1, max_length=1)
    warnings: list[str]
