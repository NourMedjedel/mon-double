# Results experience review

The original 390 × 844 sample placed one prevalence card across nearly the entire viewport. The map and cohort comparisons required scrolling past it. On desktop the introduction still occupied half of the result layout. One figure was visible at a time without navigation between findings. The map and evidence details remain useful for inspection.

## Component decisions

- App retains the questionnaire contract, automatic answer progression and optional skips. The public catalogue opens ResultStory. The existing prevalence, ComparisonCards and FranceMap views form the analytical summary. Returning restores the chapter.
- ResultStory separates the joint estimate, two extremes, generational comparison, regional mirror and portrait. Navigation is manual, using native buttons and heading focus. No timed transitions.
- The extremes use published cohort values within a single age card and population. Unavailable features are counted out explicitly, all ties at displayed precision are named, fewer than two comparable features produce no ranking, and a bound blocks ranking. These are descriptive comparisons without a significance claim. Regional navigation defaults to the first published region in catalogue order.
- SharePortrait renders an opt-in selection locally on a canvas. The PNG includes geography, year and source. A joint rate is included only with its full set of criteria and denominator. Unchecking a response does not trigger a new statistical query.

## Verification

From frontend, install locked dependencies, then run npm test, npx playwright install chromium and npm run test:browser. The browser suite builds and serves the Pages configuration. It checks keyboard focus, heading and control geometry, overflow, WCAG axe rules on each chapter, summary navigation, PNG dimensions, and that answers stay out of URLs and external requests. Desktop and mobile screenshots are captured in the ignored test-results directory. Automated checks supplement manual screen-reader and device testing.
