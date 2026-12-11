# Methodology and publication gates

The intended population is adults aged 18 or over in ordinary households, subject
to validation against actual RP2023 records. A questionnaire profile is a cohort
description, never a request to find another person.

Eligibility policy `adult-households-v0.2.0` excludes adult records with CATPC 0
and CATL 1 but MOCO 40. These categories contradict each other. The exclusion
applies to every numerator and denominator, including comparisons that do not
filter on cohabitation. No replacement category is inferred. Source diagnostics
retain the exclusion count locally; no small-cell counts or examples are published.

The planned estimate is the sum of person weights for matching records divided by
the sum of person weights for eligible records. Retain fractional IPONDI values.
Do not multiply marginal percentages or confuse person and household weights.
Skipped answers are absent filters; they are not source missing values.

Eligibility must be explicit for every result. A commute comparison requires an
employed population with known, applicable commute values. Counts from different
universes are not interchangeable. Age-cohort and regional comparisons need their
own comparable denominators.

The offline tools validate the source, retain fractional weights, and build a
private aggregate with record counts, weight sums and squared weight sums.
Source and aggregate calculations are checked against each other on fixed offline
scenarios. Kish effective n is not a confidence
interval and does not model the census survey design. Real-data candidate aggregate
cells are unsuppressed and must remain local. The interactive API reads only the
separate synthetic fixture; it cannot activate the real-data candidate.

The roadmap proposes gates on the matching cell **and its complement**: raw counts,
weighted estimates, effective sample sizes and a minimum denominator. Those are
unreviewed engineering proposals, not official INSEE disclosure rules. They do not
establish privacy or prevent reconstruction on their own. Review the complete
query family before enabling public output; use reviewed precomputed cards if
interactive queries cannot be made safe.

Every future card must identify its release, population, criteria, reference year,
mapping and calculation versions. Unsupported cards must omit the metric. Any
fallback must explicitly name dropped filters. No exact twin count, personality
inference, causal claim or zero-population claim follows from this sample.

Real-data results remain disabled pending review of the public query and disclosure policy.
See [source verification](SOURCE_REVIEW.md) for the offline checks and measurements.
No AI provider receives questionnaire data and no LLM is used in the foundation.

## Offline real-data preparation

The private national questionnaire cube uses `rp2023-questionnaire-v1`, retaining
the joint distribution and three weight moments from the validated candidate.
Regions and finer source categories are merged only where the existing six
questions deliberately group them. The approved scope exclusion still applies
globally. A skipped answer removes a filter; selecting commute restricts the
denominator to employed adults even when activity was skipped.

Five fixed comparisons match the raw national source for matching, complementary
and eligible populations. Ten broad marginal checks also agree with the published
MEN7 table within its whole-person rounding precision; this is not validation of
every possible joint profile. Provenance checks, normalization rules, reproduction
commands and measured loading/query costs are in [source verification](SOURCE_REVIEW.md).
The real cube is private and unsuppressed. It cannot be activated by questionnaire
input, and building it does not change the synthetic-only application.

## Interactive synthetic demo

`demo-v1` defines the six questionnaire enums shared by the API and interface.
Age is required; skipped answers remove a filter. Commute is hidden and cleared
for a selected non-employed activity. Selecting commute without an activity still
restricts the denominator to employed adults. Every card names its denominator
and selected criteria. No filter is relaxed silently.

The fixture contains 19 hand-authored fictional archetypes expanded into 31,920
synthetic records with fractional weights. Rebuild its small aggregate snapshot
with `uv run --project backend --locked python -m mon_double.demo_data`. A content
checksum identifies the snapshot; no real source records are used in this build.

For this demo only, matching and complementary cells must each have at least
100 records, Kish effective n of at least 100 and weight sum of at least 500.
The denominator must contain at least 1,000 records. These guards exercise the
proposed policy; they do not authorize any real-data release. Unsupported results
omit the metric entirely. The explicit age-only option clears every other filter
before recalculation. Percentages use half-up rounding to one decimal place.

Profiles are not persisted, placed in URLs or sent to external services. The
local POST API rejects unknown fields, incompatible answers and bodies over 4 KiB;
its responses use `Cache-Control: no-store`. This local prototype has not undergone
a production security or disclosure review and is not intended for public hosting.
