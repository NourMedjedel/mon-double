# Methodology and publication gates

The intended population is adults aged 18 or over in ordinary households, subject
to validation against actual RP2023 records. A questionnaire profile is a cohort
description, never a request to find another person.

The planned estimate is the sum of person weights for matching records divided by
the sum of person weights for eligible records. Retain fractional IPONDI values.
Do not multiply marginal percentages or confuse person and household weights.
Skipped answers are absent filters; they are not source missing values.

Eligibility must be explicit for every result. A commute comparison requires an
employed population with known, applicable commute values. Counts from different
universes are not interchangeable. Age-cohort and regional comparisons need their
own comparable denominators.

The current code checks weight sums, squared weight sums and the Kish effective
sample-size diagnostic on synthetic inputs. Kish effective n is not a confidence
interval and does not model the census survey design. There is no portrait engine,
production normalization, suppression implementation or serving API yet.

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

Real-data results are disabled until [the M0 source gates](SOURCE_REVIEW.md) pass.
No AI provider receives questionnaire data and no LLM is used in the foundation.
