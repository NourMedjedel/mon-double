# Mon Double

**Unique. Mais à quel point ?**

A French statistical portrait exploring a simple question: **how common is a
profile like yours?** The intended experience compares broad characteristics
such as age, household, education and activity using weighted census data.

**Interactive prototype:** six questions, optional answers and one weighted
result card. All displayed percentages use **fictional data**, not INSEE estimates.
Unsupported results stay hidden; broader comparisons require your explicit choice.

## Local setup

Requires Python **3.12.9**, [uv](https://docs.astral.sh/uv/) and Node **24**.
Start the API from the repository root:

```bash
uv sync --project backend --locked
uv run --project backend --locked uvicorn mon_double.api:app --host 127.0.0.1 --port 8792 --no-access-log
```

In another terminal, run `cd frontend`, `npm ci`, then `npm run dev`.
Open **http://127.0.0.1:5174/**. No data download or AI account is required.

Checks, from the repository root:

```bash
uv run --project backend --locked pytest backend/tests
uv run --project backend --locked ruff check backend
uv run --project backend --locked ruff format --check backend
cd frontend
npm run format:check
npm test
npm run build
```

## Data and privacy

Source: [INSEE RP2023 INDREG](https://www.insee.fr/fr/statistiques/9004831).
Only synthetic example rows are included; no real population estimates are
published. The project is independent of INSEE.
Answers remain in page memory, are sent only to the local API for calculation,
and are neither stored nor sent to an AI provider.

[Methodology](docs/METHODOLOGY.md) · [Source verification](docs/SOURCE_REVIEW.md)
