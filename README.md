# Mon Double

**Unique. Mais à quel point ?**

A French statistical portrait: answer a short questionnaire and compare your
profile with a comparable population, without searching for an identifiable person.
The planned experience uses weighted public census data. No LLM or API key is
required for the statistical core.

## Current status

**M0 foundations — not a working application yet.**

- Verified the official INSEE RP2023 source page and downloaded its metadata CSV.
- Recorded a selected-field metadata snapshot and a drift validator.
- Added fractional-weight checks, a small synthetic fixture and tests.
- Locked Python dependencies and added CI.

No national microdata have been downloaded, no real population estimates or
performance benchmarks have been calculated, and there is no public demo yet.
Metadata differences between the official CSV and PDF need resolving against
the actual data before enabling real results. See [source review](docs/SOURCE_REVIEW.md).

## Run the checks

Requires [uv](https://docs.astral.sh/uv/) and Python **3.12.9** (pinned in
`.python-version`). Run from the repository root:

```bash
uv sync --project backend --locked
uv run --project backend --locked pytest backend/tests
uv run --project backend --locked ruff check backend
uv run --project backend --locked ruff format --check backend
```

The default test suite uses synthetic inputs and the committed metadata snapshot.
It does not download INSEE data or contact an AI provider.

### Optional metadata verification

This retrieves the small metadata file only, not the national census file:

```bash
mkdir -p data/raw
curl --fail --location --max-time 60 \
  https://www.insee.fr/fr/statistiques/fichier/9004831/varmod_indreg_2023.csv \
  --output data/raw/varmod_indreg_2023.csv
uv run --project backend --locked python -m mon_double.metadata \
  data/raw/varmod_indreg_2023.csv --contract data/mappings/rp2023.yml
```

A metadata match is **not** approval to publish real-data results.

## Next milestone

Finish M0: inspect the national file locally, verify applicability and geographic
coverage, profile weights and missing values, review publication rules, and measure
the proposed aggregates. Then review the go/no-go decision before M1: a synthetic
vertical slice with a typed API, a French questionnaire and one result card.

See the [roadmap](docs/ROADMAP.md), [methodology](docs/METHODOLOGY.md) and
[agent instructions](AGENTS.md). Frontend dependencies and their lockfile will be
introduced with M1; there is no frontend runtime in this foundation commit.

## Data and privacy

Source: [INSEE RP2023 INDREG](https://www.insee.fr/fr/statistiques/9004831),
published 29 June 2026. INSEE retains ownership of its material; source reuse terms
must be recorded before a real-data release. This project is independent and is
not affiliated with INSEE or Spotify.

Only synthetic example rows are committed. Raw files, local reports, generated
artifacts and secrets are excluded from Git. The proposed public service will use
reviewed aggregates, not raw records. Small-cell suppression and protection against
query differencing remain release gates, not guarantees already delivered.
