import { afterEach, describe, expect, it, vi } from "vitest";
import { emptyAnswers, exampleAnswers } from "./flow";
import { createPortrait, dataset } from "./static-demo";
import { getPortrait, loadDataset, loadQuestionnaire } from "./api";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("public fictional demo", () => {
  it("matches the Python engine’s employed denominator and evidence ID", async () => {
    const result = await createPortrait(exampleAnswers(), "demo-v1");
    expect(result.data_kind).toBe("synthetic");
    expect(result.cards[0]).toMatchObject({
      status: "ready",
      metric: { value: 7.7, operator: "eq" },
      denominator_label: "Adultes en emploi de l’échantillon fictif",
      evidence_id: "demo-9c66c9c96a2b",
    });
    expect(
      result.cards[0].id === "profile_frequency" &&
        result.cards[0].criteria_used,
    ).toHaveLength(6);
  });

  it("matches the Python age-only result without silently keeping other filters", async () => {
    const result = await createPortrait(
      { ...emptyAnswers(), age_band: "30_39" },
      "demo-v1",
    );
    expect(result.cards[0]).toMatchObject({
      metric: { value: 18.8 },
      denominator_label: "Adultes de l’échantillon fictif",
      evidence_id: "demo-b6b53362a4e4",
    });
  });

  it("omits unsupported percentages rather than reporting zero", async () => {
    const result = await createPortrait(
      { ...emptyAnswers(), age_band: "18_24", activity: "retired" },
      "demo-v1",
    );
    expect(result.cards[0]).toMatchObject({
      status: "suppressed",
      evidence_id: "demo-f4af78237a83",
    });
    expect(result.cards[0]).not.toHaveProperty("metric");
  });

  it("clears inapplicable commute answers", async () => {
    const answers = { ...exampleAnswers(), activity: "retired" };
    expect(await createPortrait(answers, "demo-v1")).toEqual(
      await createPortrait({ ...answers, commute: null }, "demo-v1"),
    );
  });

  it("rejects missing age, unknown categories and a mismatched questionnaire", async () => {
    await expect(createPortrait(emptyAnswers(), "demo-v1")).rejects.toThrow();
    await expect(
      createPortrait({ ...exampleAnswers(), age_band: "unknown" }, "demo-v1"),
    ).rejects.toThrow();
    await expect(createPortrait(exampleAnswers(), "unknown")).rejects.toThrow();
  });

  it("runs the complete Pages adapter without sending answers to an API", async () => {
    vi.stubEnv("MODE", "pages");
    const fetch = vi.fn(() => {
      throw new Error("No API is available on Pages");
    });
    vi.stubGlobal("fetch", fetch);
    expect(await loadQuestionnaire()).toMatchObject({ version: "demo-v1" });
    expect(await loadDataset()).toEqual(dataset);
    expect(
      (await getPortrait(exampleAnswers(), "demo-v1")).cards[0],
    ).toMatchObject({ status: "ready" });
    expect(dataset.real_data_enabled).toBe(false);
    expect(fetch).not.toHaveBeenCalled();
  });
});
