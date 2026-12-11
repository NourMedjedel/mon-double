# RP2023 source feasibility review

Reviewed on 11 December 2026. This is a **metadata review**, not a completed M0
data profile or approval for public statistical results.

## Verified evidence

- The [official publication](https://www.insee.fr/fr/statistiques/9004831)
  is dated 29 June 2026. It advertises 17,702,858 observations, 101 fields and a
  608 MB national Parquet. These are publisher figures, not locally measured counts.
- The Parquet URL in `data/sources.yml` was obtained from that page's national
  download link. An HTTP HEAD request returned 200; it did not provide a size.
- The official metadata CSV was retrieved: 265,380 bytes, SHA-256
  `b5889469c178776797d51e04b8d2417943b0cd6a909cbbda201f4c93fabef3f2`.
- Available disk space was approximately 130 GiB when checked before download
  planning. The national microdata download has not been started.

## Selected fields

`data/mappings/rp2023.yml` records official category codes and labels for the
12 selected source fields. It is not a user-facing mapping or normalization function.
It deliberately omits household identifiers and unrelated personal dimensions.

| Purpose | Metadata evidence | Remaining check |
| --- | --- | --- |
| Age | AGEREV lists string codes 000 through 120 | Actual types, range, missingness |
| Adult household scope | CATPC 0; CATL 1 | Validate the combined filter on actual records |
| Cohabitation | MOCO 11, 12, 21, 22, 23, 31, 32, 40 | Actual frequencies and eligible universe |
| Activity | TACT, TACTD16 and STAT | Validate precedence and applicability; STAT 121 includes some salaried company heads |
| Education | DIPL categories 101–106, 108–111 and ZZZ | Review the proposed coarse groups before UI options |
| Housing | STOCD 10, 21, 22, 23, 30 and ZZ in CSV | Resolve PDF discrepancy below |
| Commute | TRANS 1–6 and Z | Restrict denominator to employed adults with applicable known values |
| Region | 17 codes listed, including 01–04, with no 06 | Verify actual coverage; do not infer scope from dictionary alone |
| Person weights | IPONDI is numeric metadata | Actual distribution, nulls, finite positive values and precision |

The [dictionary PDF](https://www.insee.fr/fr/statistiques/fichier/9004831/contenu_RP2023_indreg.pdf)
and [source methodology](https://www.insee.fr/fr/information/2383215) were consulted.
The metadata CSV is a distinct source artifact; its hash does not identify the PDF
or national Parquet.

## Differences requiring review

The PDF lists CATL 2, 3 and 4 and STOCD 00, while the current metadata CSV does
not list those categories. The CSV lists CATL 1/Z and STOCD 10/21/22/23/30/ZZ.
These differences may describe unused categories, but **that has not been verified**.
No production mapper is implemented. Do not silently reconcile the documents or
accept an unlisted observed code.

Also preserve the official meaning of MOCO 31: people outside a family in a
multi-person household, not necessarily roommates. TRANS 1 means no transport,
not necessarily working from home. STOCD describes household occupancy, not
whether the individual personally owns the home.

## Go or no-go

**Go:** repository foundations and synthetic tests.

**No-go:** real-data cards, public queries and benchmarks. Remaining M0 work:

1. Download once with a checksum, then inspect the actual Parquet schema and only
   the approved fields. Recheck disk and network first.
2. Resolve category differences, frequency tables, sentinel values, eligibility,
   geographic scope and weight-quality gates. Keep diagnostic outputs local.
3. Verify source-specific attribution and reuse terms.
4. Review the bounded query families, denominators, suppression and differencing
   risks; public release remains disabled.
5. Measure candidate aggregate size and build/query timings on documented hardware.

Do not treat the foundation tests as evidence that any of these real-data checks passed.
