import type { Answers, Question, QuestionId } from "./types";

export const EMPLOYED = new Set([
  "employed_salaried",
  "employed_own_account",
  "employed_other",
]);
export const emptyAnswers = (): Answers => ({
  age_band: null,
  cohabitation: null,
  activity: null,
  education: null,
  housing: null,
  commute: null,
});
export const exampleAnswers = (): Answers => ({
  age_band: "30_39",
  cohabitation: "alone",
  activity: "employed_salaried",
  education: "higher",
  housing: "tenant",
  commute: "public_transit",
});
export function visibleQuestions(questions: Question[], answers: Answers) {
  const inactive = answers.activity !== null && !EMPLOYED.has(answers.activity);
  return questions.filter((question) => question.id !== "commute" || !inactive);
}
export function choose(
  answers: Answers,
  field: QuestionId,
  value: string | null,
): Answers {
  const updated = { ...answers, [field]: value };
  if (field === "activity" && value !== null && !EMPLOYED.has(value))
    updated.commute = null;
  return updated;
}
export function payload(answers: Answers, version: string) {
  const sanitized = choose(answers, "activity", answers.activity);
  return {
    profile_version: version,
    ...Object.fromEntries(
      Object.entries(sanitized).filter(([, value]) => value !== null),
    ),
  };
}
