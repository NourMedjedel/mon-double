export type QuestionId =
  | "age_band"
  | "cohabitation"
  | "activity"
  | "education"
  | "housing"
  | "commute";
export type Answers = Record<QuestionId, string | null>;
export interface Option {
  value: string;
  label: string;
  detail?: string;
}
export interface Question {
  id: QuestionId;
  title: string;
  hint: string;
  short_label: string;
  required: boolean;
  options: Option[];
}
export interface Questionnaire {
  version: string;
  language: string;
  scope: string;
  questions: Question[];
}
export interface Card {
  status: "ready" | "suppressed";
  headline: string;
  metric?: { value: number; unit: "percent"; rounding: string };
  denominator_label: string;
  criteria_used: { id: string; value: string; label: string }[];
  evidence_id: string;
  caveat: string;
}
export interface Portrait {
  release_id: string;
  data_kind: "synthetic";
  scope: string;
  cards: [Card];
  warnings: string[];
}
