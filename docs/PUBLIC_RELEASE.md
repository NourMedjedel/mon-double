# Public card catalogue · RP2023

The public Pages build uses **real, precomputed census estimates**, not the synthetic
fixture and not the private national/regional cubes. This review covers the fixed
catalogue `rp2023-public-cards-v1` only. It is an engineering disclosure review,
not an external audit or an official INSEE publication rule.

## Reviewed output family

- One joint frequency for a **complete** six-question profile. Commute is inapplicable
  for known non-employed activities, so those complete profiles have five answers.
- Age-only frequencies, selected explicitly. No silent relaxation of a partial profile.
- Each selected characteristic compared separately within the age cohort and across
  all ages, with a consistent all-adult or employed-adult denominator.
- Regional full-profile frequencies and a **separate, labelled age-only** regional view.
  Each dot is a regional aggregate, never a record or a person's location. The optional
  user marker is placed at a region's cartographic centre and kept only in page memory.

No arbitrary subset-query API, source records, household identifiers, source coordinates,
raw counts, weight sums, effective sample sizes or unrounded estimates are published.
Unavailable profiles and regions omit their metrics. Absence does not mean zero people.
The catalogue cannot be used to calculate arbitrary additional joint statistics.

## Review and support policy

Both a matching cell and its complement need **at least 500 contributing records,
Kish effective n of 500, and weighted population of 5,000**. This is deliberately stricter
than the local preview. It is a support/display rule, not survey-design uncertainty.
Rates use one decimal, with explicit bounds below 0.1% and above 99.9%. No hidden
precision drives the map's point size or its regional frequency bars.

Primary suppression alone failed the previously documented parent-minus-rest example.
The exporter therefore also performs **iterative complementary suppression**: if a
released parent group would leave just one unpublished positive full-profile child,
it withholds a second child. Checked groups cover released national age/marginal parents,
all-adult/employed universes, regional age parents and national/regional profile relations.
Only rounded metrics surviving this process enter the asset; unpublished child values
and suppression reasons are not exported. Regression tests exercise the single-hidden-child
and geographic variants. This does not claim differential privacy or protection against
every possible inference using outside information. Any extra query family needs review.

Only open census data, coarse non-sensitive categories, and substantial population cohorts
are used. Nothing identifies, contacts or locates another person. The private cube and
the unrestricted local API remain private; their `real_data_release_allowed` flags stay false.

## Reproduce

First complete the provenance, raw-source and official-reference checks in
[SOURCE_REVIEW.md](SOURCE_REVIEW.md). The exporter refuses an unverified source or
missing verified regional release. From the repository root:

```bash
uv run --project backend --locked python -m mon_double.public_cards \
  --output frontend/src/data/public-rp2023.json
cd frontend
npm exec prettier -- --write src/data/public-rp2023.json
npm test
npm run build:pages
```

The asset carries the public policy/release ID and parent release/checksum provenance.
It reuses the approved adult-household scope, MOCO conflict exclusion and original
fractional weights. It has not been validated against every possible joint profile;
the existing source-equality and official marginal checks still define that limit.
Results describe **2023**, not today's population.

Map contours: IGN Admin Express 2018, converted/simplified by
[france-geojson](https://github.com/gregoiredavid/france-geojson), Licence Ouverte.
The bundled schematic paths retain the 17 matching region codes, exclude Mayotte,
and reposition the four overseas regions in labelled insets at different scales.
This is a regional illustration, not a navigation or precise-location map.

## Optional dwelling chapter · rp2023-national-dwelling-v1

One exhaustive national partition covers adults aged 18+ in ordinary households,
France excluding Mayotte, using the existing adult-household eligibility predicate,
including the MOCO conflict exclusion. Each individual contributes their IPONDI
weight. Official TYPL codes 1 and 2 identify houses and apartments respectively.
Codes 3–6 form one other-ordinary-dwelling category. The six codes exactly cover
the eligible observations in this vintage.

The exporter verifies the raw file checksum, national release, and agreement of
the denominator's row count, weight sum and squared-weight sum with the national
cube. A separate conditional-sum scan reproduced the three displayed values.
For an independent plausibility check, one-person households of all ages yield
house/apartment/other shares of 38.75/59.46/1.80 percent in INDREG. The analogous
shares in the published PRINC3 one-person column are 39.02/59.19/1.78 percent.
This checks category interpretation on a comparable subset. PRINC3 counts
dwellings and uses the main exploitation. It cannot certify the full adult
person-weighted rates. [INSEE PRINC3](https://www.insee.fr/fr/statistiques/9001799?geo=FE-1&sommaire=9001809)

Both each category and its complement must pass the established 500 raw record,
500 effective record and 5,000 weighted person minima. If any category fails,
withhold the entire partition to prevent recovery by subtraction from 100%.
Only rounded public rates enter the browser. The prior catalogue exposes tenure,
but has no TYPL parent, child or intersection at any age, region, tenure or profile.
The only shared parent is the full adult population. Selecting a dwelling in the
interface highlights the same national marginal for everyone. Adding any
conditional rate or publishing a replacement vintage requires a new joint review.

From the repository root, reproduce with
`python -m mon_double.dwelling --output frontend/src/data/public-dwelling.json`
using the locked backend environment and verified private inputs. Format the asset
with the frontend's pinned Prettier after generation.
