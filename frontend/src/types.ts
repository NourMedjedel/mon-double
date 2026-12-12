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
  id: "profile_frequency";
  status: "ready" | "suppressed" | "incomplete";
  message?: string;
  headline: string;
  metric?: Metric;
  denominator_label: string;
  criteria_used: { id: string; value: string; label: string }[];
  evidence_id: string;
  caveat: string;
}
export interface AgeFeature {
  criterion: { id: string; value: string; label: string };
  category_label: string;
  status: "ready" | "suppressed";
  cohort_metric?: Metric;
  comparator_metric?: Metric;
  delta_points?: number;
}
export interface AgeComparison {
  id: "age_comparison";
  status: "ready" | "suppressed" | "not_applicable";
  headline: string;
  age_label: string;
  population_label: string;
  denominator_label: string;
  comparator_label: string;
  features: AgeFeature[];
  evidence_id: string;
  caveat: string;
}
export interface RegionalMirror {
  id: "regional_mirror";
  release_id: string;
  status: "ready" | "suppressed" | "not_applicable";
  headline: string;
  message: string;
  region_code?: string;
  region_label?: string;
  metric?: Metric;
  national_metric?: Metric;
  compared_regions: number;
  denominator_label: string;
  evidence_id: string;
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
  cards: (Card | AgeComparison | RegionalMirror)[];
  warnings: string[];
  regional_map?: RegionalMap;
  age_map?: RegionalMap;
  age_distribution?: { label: string; selected: boolean; metric: Metric }[];
}

export interface RegionalMap {
  mode: "full_profile" | "age_only";
  denominator_label: string;
  criteria_used: { id: string; value: string; label: string }[];
  regions: { code: string; label: string; metric?: Metric }[];
}
