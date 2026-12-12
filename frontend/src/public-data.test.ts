import { afterEach, describe, expect, it, vi } from "vitest";
import { emptyAnswers, exampleAnswers } from "./flow";
import { createPortrait, dataset } from "./public-data";
import { getPortrait, loadDataset, loadQuestionnaire } from "./api";
import source from "./data/public-rp2023.json";
import geography from "./data/france-map.json";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
describe("finite public INSEE cards", () => {
  it("reproduces the verified sample and reports exactly which regions are visible", async () => {
    const result = await createPortrait(exampleAnswers(), "demo-v1");
    expect(result.data_kind).toBe("insee");
    expect(result.reference_year).toBe(2023);
    expect(result.age_distribution).toHaveLength(6);
    expect(result.age_distribution?.filter((item) => item.selected)).toEqual([
      {
        label: "30–39 ans",
        selected: true,
        metric: {
          value: 15.6,
          unit: "percent",
          operator: "eq",
          rounding: "one_decimal_half_up",
        },
      },
    ]);
    expect(result.cards[0]).toMatchObject({
      status: "ready",
      metric: { value: 0.4 },
    });
    expect(result.regional_map?.regions).toHaveLength(17);
    expect(
      result.regional_map?.regions.find((r) => r.code === "11"),
    ).toMatchObject({ metric: { value: 1.4 } });
    expect(
      result.regional_map?.regions.find((r) => r.code === "94"),
    ).not.toHaveProperty("metric");
    const age = result.cards.find((c) => c.id === "age_comparison");
    expect(
      age?.id === "age_comparison" &&
        age.features.find((f) => f.criterion.id === "education"),
    ).toMatchObject({
      cohort_metric: { value: 54.3 },
      comparator_metric: { value: 47.3 },
    });
  });
  it("never silently replaces a partial profile with an age-only frequency", async () => {
    const result = await createPortrait(
      { ...emptyAnswers(), age_band: "30_39", education: "higher" },
      "demo-v1",
    );
    expect(result.cards[0]).toMatchObject({ status: "incomplete" });
    expect(result.cards[0]).not.toHaveProperty("metric");
    expect(result.regional_map?.regions.every((r) => !r.metric)).toBe(true);
    expect(result.age_map?.mode).toBe("age_only");
    expect(result.age_map?.criteria_used).toHaveLength(1);
  });
  it("provides a separately labelled real age-only view", async () => {
    const result = await createPortrait(
      { ...emptyAnswers(), age_band: "30_39" },
      "demo-v1",
    );
    expect(result.cards[0]).toMatchObject({
      status: "ready",
      metric: { value: 15.6 },
    });
    expect(result.regional_map?.mode).toBe("age_only");
    expect(result.regional_map?.regions.filter((r) => r.metric)).toHaveLength(
      17,
    );
  });
  it("has no internal weight moments, identifiers or hidden precision in the catalogue", () => {
    expect(JSON.stringify(source)).not.toMatch(
      /"(?:raw_n|sum_w|sum_w2|effective_n)"/,
    );
    for (const profile of Object.values(source.profiles)) {
      for (const rate of [profile.rate, ...Object.values(profile.regions)]) {
        expect(Number(rate[0])).toBeGreaterThan(0);
        expect(Number(rate[0])).toBeLessThan(100);
        expect(Number(rate[0]) * 10).toBeCloseTo(
          Math.round(Number(rate[0]) * 10),
        );
      }
    }
    expect(geography.regions).toHaveLength(17);
    expect(geography.regions.some((r) => r.code === "06")).toBe(false);
  });
  it("keeps answers local on Pages and never calls an API", async () => {
    vi.stubEnv("MODE", "pages");
    const fetch = vi.fn(() => {
      throw new Error("No API on Pages");
    });
    vi.stubGlobal("fetch", fetch);
    expect(await loadQuestionnaire()).toMatchObject({ version: "demo-v1" });
    expect(await loadDataset()).toEqual(dataset);
    expect(
      (await getPortrait(exampleAnswers(), "demo-v1")).cards[0],
    ).toMatchObject({ status: "ready" });
    expect(fetch).not.toHaveBeenCalled();
  });
});
