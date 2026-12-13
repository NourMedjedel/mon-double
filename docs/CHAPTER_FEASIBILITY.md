# Optional RP2023 chapters · review draft

Inspected the official local category CSV and national Parquet documented in [source review](SOURCE_REVIEW.md). The design iteration adds no dimensions or estimates to the public catalogue. These mappings are proposals for review. Each proposed card describes **people** using IPONDI, including when a characteristic belongs to their household. A percentage of households would need a different validated design.

Scans used the approved adult, ordinary-household universe with MOCO 40 excluded. Grouped source frequencies showed the following observed codes. These are coverage checks, not population estimates.

| Candidate | Observed in scope | Proposed interpretation and eligibility |
| --- | --- | --- |
| Dwelling type, TYPL | 1–6 | House, apartment, other ordinary dwelling (3–6). All eligible adults. The residual includes several very different arrangements. |
| Household cars, VOIT | 0–3 | None, one, two or more (2–3). Code 3 means three or more. Household access, not individual car ownership. |
| Household size, NPERR | 1–6 | One, two, three to four, five or more. Code 6 is already top-coded. Includes children in household size although the reference person is an adult. |
| Rooms, NBPI | 01–20 | One to two, three to four, five or more. Code 20 is top-coded. Rooms, not bedrooms. |
| Residential mobility, IRAN | 1–9 | Same dwelling (1), different dwelling in same municipality (2), elsewhere (3–9). Reference is 1 January of the year preceding collection. No fixed 2022–23 move window. Metadata categories 0 and Z absent in scope. |
| Working time, TP | 11, 12, ZZ | Full-time or part-time only among employed adults (TACT 11). ZZ is inapplicable. |
| Employment contract, EMPL | 101, 102, ZZZ | Only salaried employed adults (STAT 111). 101 includes permanent contracts and civil servants. 102 includes several other contracts. Self-employed and unpaid family workers had ZZZ. |
| Broad occupation, CS | 29 detailed codes and ZZ | Among employed adults, consider six broad groups using the official occupational classification; validate group names and mappings independently. Occupation and the employer’s economic sector are different questions. |

Reproduce the distribution inspection privately in DuckDB by grouping each column in turn and inspecting cross-tabs of TACT, STAT, TP and EMPL. For example:

```sql
CREATE TEMP VIEW scope AS SELECT * FROM 'data/raw/RP2023_indreg.parquet'
WHERE CAST(AGEREV AS INTEGER) >= 18 AND CATPC='0' AND CATL='1' AND MOCO<>'40';
SELECT VOIT, count(*) FROM scope GROUP BY VOIT ORDER BY VOIT;
SELECT TACT, STAT, TP, EMPL, count(*) FROM scope GROUP BY ALL;
```

Start the next review with an optional housing chapter using TYPL alone. Check an independent person-weighted marginal and wording with users. Specify every proposed parent, child, denominator and overlap with the current catalogue, particularly dwelling and existing tenure, or household size and cohabitation. Test primary and iterative complementary suppression across both releases, including parent-minus-rest, single hidden cells, cross-geography if regional outputs are proposed, bounds and top codes. Review the release diff before generating a public artifact. Working life and mobility should have separate reviews.
