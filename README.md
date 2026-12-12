# Mon Double

**Unique. Mais à quel point ?**

A French statistical portrait exploring a simple question: **how common is a
profile like yours?** The intended experience compares broad characteristics
such as age, household, education and activity using weighted census data.

**Interactive prototype:** six questions, optional answers and one weighted
result card. The default demo uses **fictional data**. A verified **INSEE 2023**
preview adds age-group and regional comparisons after preparing the source data.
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

For the local INSEE preview, first follow [source validation](docs/SOURCE_REVIEW.md),
then start the API with:

```bash
MON_DOUBLE_LOCAL_RELEASE=verified uv run --project backend --locked uvicorn mon_double.api:app --host 127.0.0.1 --port 8792 --no-access-log --no-proxy-headers
```

This mode accepts only loopback clients, local hosts and local browser origins.
It is a local preview; public real-data release remains disabled.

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
Only synthetic example rows are included in Git. Real aggregates remain local;
unsupported metrics are omitted. The project is independent of INSEE.
Answers remain in page memory, are sent only to the local API for calculation,
and are neither stored nor sent to an AI provider.

[Methodology](docs/METHODOLOGY.md) · [Source verification](docs/SOURCE_REVIEW.md)
