# Mon Double

**Unique. Mais à quel point ?**

A French statistical portrait exploring a simple question: **how common is a
profile like yours?** The intended experience compares broad characteristics
such as age, household, education and activity using weighted census data.

**Early prototype:** weight calculations and source-metadata validation are
available. The questionnaire and interactive portraits are not available yet.

## Local setup

Requires Python **3.12.9** and [uv](https://docs.astral.sh/uv/).
From the repository root:

```bash
uv sync --project backend --locked
uv run --project backend --locked pytest backend/tests
uv run --project backend --locked ruff check backend
uv run --project backend --locked ruff format --check backend
```

Tests run on synthetic inputs. No data download or AI account is required.

## Data and privacy

Source: [INSEE RP2023 INDREG](https://www.insee.fr/fr/statistiques/9004831).
Only synthetic example rows are included; no real population estimates are
published. The project is independent of INSEE.

[Methodology](docs/METHODOLOGY.md) · [Source verification](docs/SOURCE_REVIEW.md)
