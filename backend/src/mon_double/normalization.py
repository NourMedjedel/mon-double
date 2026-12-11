"""Reviewed RP2023 codes -> existing questionnaire categories, for offline use."""

from mon_double.contracts import QUESTIONS

NORMALIZATION_VERSION = "rp2023-questionnaire-v1"
DIMENSIONS = ("age_band", "cohabitation", "activity", "education", "housing", "commute")
CATEGORY_MAPS = {
    "MOCO": {
        "11": "child_in_family",
        "12": "child_in_family",
        "21": "couple_without_children",
        "22": "couple_with_children",
        "23": "single_parent",
        "31": "other_household",
        "32": "alone",
    },
    "DIPL": {
        "101": "no_qualification",
        "102": "lower_secondary",
        "103": "lower_secondary",
        "104": "vocational",
        "105": "secondary",
        "106": "secondary",
        "108": "higher",
        "109": "higher",
        "110": "higher",
        "111": "higher",
    },
    "STOCD": {"10": "owner", "21": "tenant", "22": "tenant", "23": "tenant", "30": "rent_free"},
    "TRANS": {
        "1": "no_transport",
        "2": "walking",
        "3": "bicycle",
        "4": "motorcycle",
        "5": "car",
        "6": "public_transit",
    },
    "STAT": {
        "111": "employed_salaried",
        "121": "employed_own_account",
        "122": "employed_other",
    },
    "TACT": {
        "12": "unemployed",
        "21": "retired",
        "22": "student",
        "24": "other_inactive",
        "25": "other_inactive",
    },
}


def case_expression(field: str) -> str:
    # Identifiers/codes below are source constants, never supplied by a user.
    choices = " ".join(
        f"WHEN '{code}' THEN '{value}'" for code, value in CATEGORY_MAPS[field].items()
    )
    return f"CASE {field} {choices} END"


def projection_sql() -> str:
    return f"""
        age_band,
        {case_expression("MOCO")} AS cohabitation,
        CASE WHEN TACT = '11' THEN {case_expression("STAT")}
            ELSE {case_expression("TACT")} END AS activity,
        {case_expression("DIPL")} AS education,
        {case_expression("STOCD")} AS housing,
        CASE WHEN TACT = '11' THEN {case_expression("TRANS")} END AS commute,
        raw_n, sum_w, sum_w2
    """


def validate_mapping_contract(metadata: dict) -> None:
    for field, categories in CATEGORY_MAPS.items():
        if not set(categories).issubset(metadata["fields"][field]["codes"]):
            raise ValueError(f"Unreviewed source categories in {field}.")
    for question, source in (
        ("cohabitation", "MOCO"),
        ("education", "DIPL"),
        ("housing", "STOCD"),
        ("commute", "TRANS"),
    ):
        actual = set(CATEGORY_MAPS[source].values())
        expected = {option["value"] for option in QUESTIONS[question]["options"]}
        if actual != expected:
            raise ValueError("Questionnaire and normalization categories disagree.")
    activity = set(CATEGORY_MAPS["TACT"].values()) | set(CATEGORY_MAPS["STAT"].values())
    if activity != {option["value"] for option in QUESTIONS["activity"]["options"]}:
        raise ValueError("Questionnaire and activity categories disagree.")
