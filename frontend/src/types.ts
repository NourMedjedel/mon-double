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
  metric?: Metric;
  denominator_label: string;
  criteria_used: { id: string; value: string; label: string }[];
  evidence_id: string;
  caveat: string;
}
export interface Metric {
  value: number;
  unit: "percent";
  rounding: string;
  operator: "eq" | "lt" | "gt";
}
export interface Dataset {
  release_id: string;
  data_kind: "synthetic" | "insee";
  reference_year: number | null;
  real_data_enabled: boolean;
  public_release_allowed: boolean;
  source_url?: string;
  attribution?: string;
  local_only?: boolean;
}
export interface Portrait {
  release_id: string;
  data_kind: "synthetic" | "insee";
  reference_year?: number;
  source_url?: string;
  attribution?: string;
  scope: string;
  cards: [Card];
  warnings: string[];
}
