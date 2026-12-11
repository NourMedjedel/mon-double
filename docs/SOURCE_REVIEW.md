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
| Age | Three-character source codes, all known to the metadata | Preserve the proposed coarse bands |
| Adult household scope | CATPC 0 and CATL 1, with the approved MOCO exclusion | Apply the same scope in every calculation |
| Cohabitation | All observed MOCO codes are known | Do not reclassify excluded contradictions |
| Activity | Employed adults have applicable known STAT values | Review final user-facing labels; STAT 121 includes some salaried company heads |
| Education | All observed DIPL codes are known | Review coarse labels before questionnaire implementation |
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

## Feasibility boundary

The source supports joint-profile and age-cohort aggregation with the versioned
scope above. It also covers all 17 reviewed regions; regional comparisons still
need adequate support and comparable denominators. A narrative may describe only
verified metrics, without personality or causal claims. Public cards require
separate implementation and disclosure-policy checks; the candidate cube must
not be copied into a public frontend.

INSEE's [general reuse terms](https://www.insee.fr/fr/information/2008466) identify
Licence Ouverte 2.0 unless stated otherwise, with source/date attribution and
preservation of meaning. Record source and vintage on future result cards.
