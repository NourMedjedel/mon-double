import { describe, expect, it } from "vitest";
import {
  choose,
  emptyAnswers,
  exampleAnswers,
  payload,
  visibleQuestions,
} from "./flow";
import type { Question } from "./types";

const questions = [
  "age_band",
  "cohabitation",
  "activity",
  "education",
  "housing",
  "commute",
].map((id) => ({ id })) as Question[];
describe("questionnaire state", () => {
  it("only removes commute for a known non-employed activity", () => {
    expect(visibleQuestions(questions, emptyAnswers())).toHaveLength(6);
    expect(
      visibleQuestions(questions, { ...emptyAnswers(), activity: "student" }),
    ).toHaveLength(5);
    expect(visibleQuestions(questions, exampleAnswers())).toHaveLength(6);
  });
  it("clears stale commute when employment changes", () => {
    const updated = choose(exampleAnswers(), "activity", "retired");
    expect(updated.commute).toBeNull();
    expect(updated.age_band).toBe("30_39");
  });
  it("removes skipped criteria from the request", () => {
    const answers = { ...emptyAnswers(), age_band: "30_39" };
    expect(payload(answers, "demo-v1")).toEqual({
      profile_version: "demo-v1",
      age_band: "30_39",
    });
  });
  it("sanitizes incompatible stale state before sending", () => {
    const sent = payload(
      { ...exampleAnswers(), activity: "unemployed" },
      "demo-v1",
    );
    expect(sent).not.toHaveProperty("commute");
  });
  it("does not mutate previous answers when navigating or selecting", () => {
    const original = exampleAnswers();
    choose(original, "activity", "student");
    expect(original.commute).toBe("public_transit");
  });
});
