import asyncio
import json

import httpx
import pytest

from mon_double.api import create_app
from mon_double.contracts import EMPLOYED, QUESTIONNAIRE, Profile
from mon_double.demo_data import build_snapshot, load_snapshot
from mon_double.portrait import create_portrait

EXAMPLE = {
    "age_band": "30_39",
    "cohabitation": "alone",
    "activity": "employed_salaried",
    "education": "higher",
    "housing": "tenant",
    "commute": "public_transit",
}
APP = create_app()


def request(method, path, **kwargs):
    async def perform():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=APP), base_url="http://localhost"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(perform())


def test_synthetic_parquet_snapshot_is_reproducible():
    assert build_snapshot() == load_snapshot()


def test_questionnaire_options_and_profile_validation_agree():
    for question in QUESTIONNAIRE["questions"]:
        for option in question["options"]:
            values = {"age_band": "30_39", question["id"]: option["value"]}
            if question["id"] == "commute":
                values["activity"] = "employed_salaried"
            Profile(**values)
    assert len(QUESTIONNAIRE["questions"]) == 6


def test_weighted_example_and_no_private_moments_in_response():
    response = request("POST", "/v1/portrait", json=EXAMPLE)
    assert response.status_code == 200
    card = response.json()["cards"][0]
    # Hand-calculated: 1375 / 17875 = 1/13 of the employed fictional population.
    assert card["metric"]["value"] == 7.7
    assert card["status"] == "ready"
    assert len(card["criteria_used"]) == 6
    assert "en emploi" in card["denominator_label"]
    assert response.headers["cache-control"] == "no-store"
    assert not any(term in response.text for term in ("raw_n", "sum_w", "sum_w2", "effective_n"))
    assert response.json()["data_kind"] == "synthetic"


def test_age_only_uses_all_adults_without_guessing_skipped_criteria():
    response = request("POST", "/v1/portrait", json={"age_band": "30_39"})
    card = response.json()["cards"][0]
    # Hand-calculated age cohort: 6250 / 33250, rounded half-up to one decimal.
    assert card["metric"]["value"] == 18.8
    assert len(card["criteria_used"]) == 1
    assert "en emploi" not in card["denominator_label"]


def test_zero_support_is_suppressed_without_zero_population_claim_or_silent_fallback():
    response = request(
        "POST",
        "/v1/portrait",
        json={
            "age_band": "18_24",
            "cohabitation": "couple_with_children",
            "housing": "rent_free",
        },
    )
    card = response.json()["cards"][0]
    assert card["status"] == "suppressed"
    assert "metric" not in card
    assert len(card["criteria_used"]) == 3


def test_entire_population_match_is_suppressed_by_complement_guard():
    snapshot = load_snapshot()
    only = next(cell for cell in snapshot["cells"] if cell["age_band"] == "30_39")
    result = create_portrait(Profile(age_band="30_39"), {**snapshot, "cells": [only]})
    assert result.cards[0].status == "suppressed"
    assert result.cards[0].metric is None


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"age_band": "under_18"},
        {"age_band": "30_39", "region": "52"},
        {"age_band": "30_39", "name": "PRIVATE_INPUT_CANARY"},
        {**EXAMPLE, "activity": "retired"},
        {"age_band": "30_39", "commute": "NA"},
        {"age_band": "30_39", "education": ""},
        {"age_band": "30_39", "profile_version": "real-data"},
    ],
)
def test_invalid_or_unapproved_inputs_rejected_without_echo(body):
    response = request("POST", "/v1/portrait", json=body)
    assert response.status_code == 422
    assert "PRIVATE_INPUT_CANARY" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_payload_limit_and_invalid_json():
    response = request("POST", "/v1/portrait", content=b"x" * 4097)
    assert response.status_code == 413
    assert response.headers["cache-control"] == "no-store"
    assert request("POST", "/v1/portrait", content=b"{").status_code == 422


def test_replay_is_deterministic_and_metadata_is_honest():
    assert (
        request("POST", "/v1/portrait", json=EXAMPLE).json()
        == request("POST", "/v1/portrait", json=EXAMPLE).json()
    )
    dataset = request("GET", "/v1/dataset").json()
    assert dataset["reference_year"] is None
    assert dataset["real_data_enabled"] is False
    assert request("GET", "/health/ready").json()["status"] == "ok"


def test_commute_denominator_restricts_to_employed_even_when_activity_is_skipped():
    result = create_portrait(Profile(age_band="30_39", commute="public_transit"), load_snapshot())
    assert "en emploi" in result.cards[0].denominator_label
    assert {criterion.id for criterion in result.cards[0].criteria_used} == {"age_band", "commute"}


def test_real_source_is_never_enabled_by_request_or_snapshot():
    with pytest.raises(ValueError, match="disabled"):
        create_portrait(Profile(age_band="30_39"), {"data_kind": "real"})
    assert all(
        cell["commute"] is None or cell["activity"] in EMPLOYED for cell in load_snapshot()["cells"]
    )
    assert "synthetic" in json.dumps(request("GET", "/v1/dataset").json())
