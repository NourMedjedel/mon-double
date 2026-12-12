# RP2023 source feasibility review

Reviewed on 11 December 2026 against the official metadata and national Parquet.
The approved scope exclusion below resolves the source consistency gate.
Public real-data results remain disabled pending disclosure-policy review.

## Verified evidence

- The [official publication](https://www.insee.fr/fr/statistiques/9004831)
  is dated 29 June 2026. It advertises 17,702,858 observations, 101 fields and a
  608 MB national Parquet. The downloaded file confirms 17,702,858 rows and 101 columns.
- The Parquet URL in `data/sources.yml` was obtained from that page's national
  download link. An HTTP HEAD request returned 200; it did not provide a size.
- The official metadata CSV was retrieved: 265,380 bytes, SHA-256
  `b5889469c178776797d51e04b8d2417943b0cd6a909cbbda201f4c93fabef3f2`.
- The complete national file was downloaded locally: 637,707,093 bytes, SHA-256
  `0b254410209f383841b84a0bc1a8d45f3dd4906521127342c54bd6527779615e`.
  It is excluded from Git and will not be deployed with the application.
- The selected categories are VARCHAR; IPONDI is DOUBLE. All selected codes match
  the metadata, no selected category is null, and all person weights are finite
  and strictly positive. Fractional weights are retained.
- Observed geography matches the 17 metadata regions, including Guadeloupe,
  Martinique, Guyane and La Réunion, and excluding Mayotte.

## Selected fields

`data/mappings/rp2023.yml` records official category codes and labels for the
12 selected source fields. It is not a user-facing mapping or normalization function.
It deliberately omits household identifiers and unrelated personal dimensions.

| Purpose | Metadata evidence | Remaining check |
| --- | --- | --- |
| Age | Three-character source codes, all known to the metadata | Coarse bands implemented and boundary-tested |
| Adult household scope | CATPC 0 and CATL 1, with the approved MOCO exclusion | Apply the same scope in every calculation |
| Cohabitation | All observed MOCO codes are known | Do not reclassify excluded contradictions |
| Activity | Employed adults have applicable known STAT values | Mapping implemented; STAT 121 includes some salaried company heads |
| Education | All observed DIPL codes are known | Coarse categories implemented without discarding eligible records |
| Housing | Observed STOCD codes match the CSV | No observed code 00; PDF difference resolved for this file |
| Commute | Employed adults have applicable TRANS; others have Z | Keep the employed-only denominator when selected |
| Region | Actual coverage matches all 17 metadata regions | No Mayotte comparison |
| Person weights | Finite, positive DOUBLE values, including fractional weights | No rounding before aggregation |

The [dictionary PDF](https://www.insee.fr/fr/statistiques/fichier/9004831/contenu_RP2023_indreg.pdf)
and [source methodology](https://www.insee.fr/fr/information/2383215) were consulted.
The metadata CSV is a distinct source artifact; its hash does not identify the PDF
or national Parquet.

## CSV and PDF categories

The PDF lists CATL 2, 3 and 4 and STOCD 00, while the current metadata CSV does
not list those categories. The CSV lists CATL 1/Z and STOCD 10/21/22/23/30/ZZ.
The actual Parquet contains only the categories listed in the CSV, resolving this
difference for the downloaded source version. Any future unlisted code still
requires review; the PDF's wider list is not an implicit acceptance rule.

Also preserve the official meaning of MOCO 31: people outside a family in a
multi-person household, not necessarily roommates. TRANS 1 means no transport,
not necessarily working from home. STOCD describes household occupancy, not
whether the individual personally owns the home.

## Scope consistency rule

Some adult records meet CATPC 0 and CATL 1 but have MOCO 40, labelled outside a
household. No individual examples or small-cell counts are published here. The
adopted policy `adult-households-v0.2.0` excludes these records from every
numerator and denominator without guessing another cohabitation category. This
rule was explicitly approved on 11 December 2026. Other scope inconsistencies
continue to fail validation. Detailed diagnostics stay in ignored `data/reports/`.

## Reproduce locally

After obtaining the official national Parquet in ignored `data/raw/`:

```bash
uv run --project backend --locked python -m mon_double.profiling \
  data/raw/RP2023_indreg.parquet --contract data/mappings/rp2023.yml \
  --expected-rows 17702858 --expected-columns 101 \
  --output data/reports/rp2023-profile.json
```

The command exits unsuccessfully on failed gates. The benchmark tool also rejects
a failed profile, changed source checksum or obsolete eligibility policy. Its
candidate aggregate is private and unsuppressed, never a public serving artifact.

```bash
uv run --project backend --locked python -m mon_double.benchmarking \
  data/raw/RP2023_indreg.parquet --contract data/mappings/rp2023.yml \
  --profile data/reports/rp2023-profile.json \
  --artifact data/staging/rp2023-candidate.parquet \
  --output data/reports/rp2023-benchmark.json \
  --hardware-label 'Describe the actual host model and RAM'
```

## Local measurements

Measured on 11 December 2026 on an Apple M3 (Mac15,12), 16 GiB RAM, macOS/arm64,
Python 3.12.9 and DuckDB 2.0.1. DuckDB used two threads and a 1 GB memory limit.
The private candidate Parquet contained 257,006 aggregate cells, occupied
4,489,801 bytes, and took 0.419 seconds to build from the local source file.

Three repetitions per fixed scenario, median scan times:

| Offline scenario | Source scan | Aggregate scan |
| --- | ---: | ---: |
| Age | 75.358 ms | 4.384 ms |
| Age and cohabitation | 57.355 ms | 3.941 ms |
| Age, employment, housing and education | 125.435 ms | 4.463 ms |

Record counts matched exactly in all checks. Weight sums and squared weight sums
matched with relative tolerance 1e-10 and absolute tolerance 1e-8. These are local
offline measurements with uncontrolled OS caches, not HTTP latency, cold-cache
timings or a load test. Candidate byte size and order may vary between builds.
Source, code and artifact checksums are recorded in the local benchmark report.

## National questionnaire cube

`normalization.py` implements `rp2023-questionnaire-v1` for the existing six
questions. It operates on the verified private candidate, not another download.
It merges regions, source diploma bands and housing subcategories, retaining the
joint distribution rather than multiplying marginal percentages.

| Question | Reviewed source grouping |
| --- | --- |
| Age | Existing 18–24, 25–29, 30–39, 40–49, 50–64 and 65+ bands |
| Household | MOCO 11/12 → child in family; 21/22/23/31/32 retain their documented meanings |
| Activity | TACT 11 uses STAT 111/121/122; TACT 12/21/22 become unemployed/retired/student; 24/25 become other inactive |
| Education | DIPL 101; 102/103; 104; 105/106; 108/109/110/111 form the five questionnaire groups |
| Housing | STOCD 10 → owner; 21/22/23 → tenant; 30 → rent-free |
| Commute | TRANS 1–6 map directly; non-employed records retain an inapplicable NULL |

Unmapped eligible categories, contradictory applicability, changed checksums or
failed provenance gates stop the build. The compact cube preserves record counts,
weight sums and squared weight sums. Its data and manifests stay in ignored
`data/staging/`; they are not public assets or approved serving artifacts.

Measured on the same Apple M3/16 GiB host on 11 December 2026:

- National source: **637,707,093 bytes**; intermediate candidate: **4,489,801 bytes**.
- Questionnaire cube: **153,166 bytes**, **8,799 aggregate cells**.
- Additional normalization: **0.094 seconds**, excluding initial download/profiling.
- Load into the in-memory reader once: **8.918 ms**. Subsequent comparisons do not
  read the Parquet again. Shared-connection access is serialized across threads.
- An unchanged, checksum-verified artifact is reused; no source download or
  full national scan occurs during a normal cube build/cache check.

Seven repetitions per fixed scenario, medians:

| Offline comparison | Direct national file | Loaded questionnaire cube |
| --- | ---: | ---: |
| Age only | 477.812 ms | 1.326 ms |
| Merged family and education groups | 567.200 ms | 1.455 ms |
| All six answers | 570.675 ms | 1.670 ms |
| Retired and homeowner | 527.699 ms | 1.488 ms |
| Commute with activity skipped | 378.655 ms | 1.408 ms |

Each comparison calculates matching, complementary and eligible populations.
These are more extensive queries than the earlier M0 numerator-only scans.
Counts matched exactly, and both weight moments matched the direct source within
relative tolerance 1e-10 / absolute tolerance 1e-8. Source scans used two threads
and a 1 GB limit; the loaded cube used one thread and a 128 MB limit. OS cache state
was uncontrolled. These are local calculation timings, not HTTP latency, a memory
usage measurement or a concurrent load benchmark.

## Independent official checks

The [published national MEN7 table](https://www.insee.fr/fr/statistiques/9005652?geo=FE-1&sommaire=9005654)
provides an independent check on the five age bands from 25+ and their living-alone
populations. All **10 comparisons pass** within rounding tolerance: 0.5 person per
summed published cell plus 0.01 for floating-point arithmetic. This checks selected
marginals, not every joint combination. The 18–24 band cannot be isolated from
MEN7's published 15–19 grouping and is checked only against the raw source here.
National marginal agreement is observed despite the reference table using 2026
geography and the detail file using 2025 geography; no regional-boundary equivalence
is inferred from that national agreement.

The downloaded reference CSV is 6,980 bytes; its URL and SHA-256 are pinned under
`validation_references` in `data/sources.yml`. It is used for validation only.
After the preceding profiling and candidate-build commands:

```bash
curl --fail --location --output data/raw/td_rp_men7_france2023.csv \
  https://www.insee.fr/fr/statistiques/tableaux/9005652/FE/1/td_rp_men7.csv
uv run --project backend --locked python -m mon_double.real_statistics \
  --verify-source --verify-official
```

Without the verification flags, the same command builds or reuses the compact
cube without scanning the raw national file. Verification reports stay in ignored
`data/reports/`. The command never changes the API's default synthetic mode.
The [local real-data review](METHODOLOGY.md#local-real-data-card-review) documents
the opt-in preview and its release checks.

## Regional cube and comparison cards

After the national verification, prepare the optional regional release:

```bash
uv run --project backend --locked python -m mon_double.regional_statistics --verify-source
```

The private regional Parquet contains **92,433 aggregate cells** and occupies
**1,488,904 bytes** in the local build checked on 12 December 2026. Its rollup
reproduces all 8,799 national cells: counts agree exactly and both weight moments
agree within relative tolerance 1e-10 / absolute tolerance 1e-8. Direct source
checks also pass for fixed profiles in Île-de-France (11), Pays de la Loire (52)
and Guadeloupe (01), covering the employed-only commute denominator as well.
These checks are numerical transformation checks, not independent validation of
every regional joint profile. The official MEN7 checks above remain national.

Region codes/labels and actual coverage use the reviewed metadata contract;
no city or postcode is introduced. The cube, its manifest and verification report
remain ignored local files. The loader binds this release to its exact national
parent and loads only these small artifacts and reports. Rebuilding the national
release requires rebuilding/verifying its regional child before restarting.
The [comparison review](METHODOLOGY.md#age-and-regional-comparison-review) defines
the conditional age populations, regional support/coverage and tie policy.

## Feasibility boundary

The source supports joint-profile and age-cohort aggregation with the versioned
scope above. It also covers all 17 reviewed regions; regional comparisons still
need adequate support and comparable denominators. A narrative may describe only
verified metrics, without personality or causal claims. Public cards require
separate implementation and disclosure-policy checks; the candidate cube must
not be copied into a public frontend.

Before a public real-data card is enabled, review the complete allowed query family,
suppression/differencing behavior and the display of supported rates below 0.05%:
rounding those to `0.0%` would misleadingly suggest zero. Statistical support
thresholds are not a disclosure guarantee. The local card now uses explicit bounds
for positive rates below 0.1%; public disclosure review remains pending. Age and
regional cards are available only in the local preview. Sharing remains outside
this comparison change.

INSEE's [general reuse terms](https://www.insee.fr/fr/information/2008466) identify
Licence Ouverte 2.0 unless stated otherwise, with source/date attribution and
preservation of meaning. Record source and vintage on future result cards.
