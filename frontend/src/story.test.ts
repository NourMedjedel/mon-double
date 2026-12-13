import { expect, it } from "vitest";
import { extreme } from "./story";
import { createPortrait } from "./public-data";
import { exampleAnswers } from "./flow";
async function fixture() {
  const profile = await createPortrait(exampleAnswers(), "demo-v1");
  const age = profile.cards.find((c) => c.id === "age_comparison");
  if (age?.id !== "age_comparison") throw Error("Missing age card");
  return age;
}
it("orders cohort values independently of national comparator rates", async () => {
  const age = await fixture();
  for (const high of [false, true])
    expect(extreme(age, high).rate?.value).toBe(
      (high ? Math.max : Math.min)(
        ...age.features.map((f) => f.cohort_metric!.value),
      ),
    );
});
it("keeps all displayed ties and discloses missing comparisons", async () => {
  const age = await fixture();
  age.features = age.features.slice(0, 3);
  age.features[0].cohort_metric = age.features[1].cohort_metric;
  age.features[2].status = "suppressed";
  const r = extreme(age, false);
  expect(r.labels).toHaveLength(2);
  expect(r.note).toMatch(/Ex æquo.*indisponibles/);
});
it("does not order bounds, lone values or empty cohorts", async () => {
  const age = await fixture();
  age.features[0].cohort_metric!.operator = "lt";
  expect(extreme(age, true).labels).toEqual([]);
  age.features = age.features.slice(0, 1);
  expect(extreme(age, false).labels).toEqual([]);
  expect(extreme(undefined, true).labels).toEqual([]);
});
