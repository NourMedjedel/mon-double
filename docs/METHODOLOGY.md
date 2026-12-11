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
interval and does not model the census survey design. There is no public portrait
engine, suppression implementation or serving API yet. Candidate aggregate cells
are unsuppressed and must remain local.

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
