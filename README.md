# Mon Double

**Unique. Mais à quel point ?**

A French statistical portrait exploring a simple question: **how common is a
profile like yours?** The intended experience compares broad characteristics
such as age, household, education and activity using weighted census data.

[**Try Mon Double**](https://NourMedjedel.github.io/mon-double/) — real **INSEE 2023**
estimates, regional map and age comparisons. No account or API key needed.

Answer six questions to explore a complete profile, compare individual characteristics
with your age group, and place a personal region marker on the map. The public site
reads a finite catalogue of rounded statistics; it does not identify or locate people.
Partial profiles are not silently broadened. Unsupported results stay hidden;
the age-only view is a separate, explicit choice.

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
It is a local preview; this unrestricted API is not enabled for public use.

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
Raw source data and private cubes remain local. The public bundle contains only
reviewed, rounded cards, with stricter support checks and complementary suppression.
The project is independent of INSEE. Answers and the optional region marker stay
in page memory on Pages; nothing is sent to an API or AI provider. The default
local API remains a fictional fixture; its opt-in verified INSEE mode remains local.

## GitHub Pages

Pushes to `main` test, build and deploy the public site through GitHub Actions.
The build uses `cd frontend && npm ci && npm run build:pages` and publishes only
`frontend/dist` under `/mon-double/`. To preview that build locally, run
`npm exec vite -- preview --mode pages --host 127.0.0.1 --port 4174`, then open
`http://127.0.0.1:4174/mon-double/`.
The finite INSEE catalogue is bundled; the private cubes are not.

[Public catalogue and map](docs/PUBLIC_RELEASE.md) · [Methodology](docs/METHODOLOGY.md) · [Source verification](docs/SOURCE_REVIEW.md)
