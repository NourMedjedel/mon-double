/** Finite reviewed INSEE cards: no raw cube, query engine or remote requests. */
import raw from "./data/public-rp2023.json";
import questions from "../../backend/src/mon_double/resources/questionnaire.json";
import { choose, EMPLOYED } from "./flow";
import type {
  Answers,
  AgeComparison,
  Card,
  Dataset,
  Metric,
  Portrait,
  Questionnaire,
  RegionalMap,
} from "./types";

type Rate = [number, "eq" | "lt" | "gt"];
interface Catalogue {
  release_id: string;
  policy: string;
  data_kind: string;
  reference_year: number;
  source_url: string;
  region_labels: Record<string, string>;
  profiles: Record<string, { rate: Rate; regions: Record<string, Rate> }>;
  ages: Record<string, Rate | null>;
  age_regions: Record<string, Record<string, Rate>>;
  marginals: Record<string, [Rate, Rate]>;
}
const data = raw as unknown as Catalogue;
if (data.data_kind !== "insee" || data.policy !== "rp2023-public-cards-v1")
  throw new Error("Unrecognised public card catalogue.");
export const questionnaire = questions as Questionnaire;
export const dataset: Dataset = {
  release_id: data.release_id,
  data_kind: "insee",
  reference_year: 2023,
  source_url: data.source_url,
  real_data_enabled: true,
  public_release_allowed: true,
  local_only: false,
};
function metric(rate: Rate): Metric {
  return {
    value: rate[0],
    operator: rate[1],
    unit: "percent",
    rounding: rate[1] === "eq" ? "one_decimal_half_up" : "threshold_bound",
  };
}
function map(
  rates: Record<string, Rate>,
  criteria: Card["criteria_used"],
  mode: RegionalMap["mode"],
  employed: boolean,
): RegionalMap {
  return {
    mode,
    criteria_used: criteria,
    denominator_label: `${employed ? "Adultes en emploi" : "Adultes"} en logement ordinaire dans chaque région`,
    regions: Object.entries(data.region_labels).map(([code, label]) => ({
      code,
      label,
      ...(rates[code] ? { metric: metric(rates[code]) } : {}),
    })),
  };
}
export async function createPortrait(
  input: Answers,
  version: string,
): Promise<Portrait> {
  if (version !== questionnaire.version || !input.age_band)
    throw new Error("Vérifiez votre tranche d’âge et réessayez.");
  const answers = choose(input, "activity", input.activity);
  const criteria = questionnaire.questions.flatMap((question) => {
    const value = answers[question.id];
    if (value === null) return [];
    const option = question.options.find((item) => item.value === value);
    if (!option)
      throw new Error("Une réponse ne correspond pas au questionnaire.");
    return [{ id: question.id, value, label: option.label }];
  });
  const age = criteria[0];
  const ageOnly = criteria.length === 1;
  const complete = questionnaire.questions.every(
    (question) =>
      answers[question.id] !== null ||
      (question.id === "commute" &&
        answers.activity !== null &&
        !EMPLOYED.has(answers.activity)),
  );
  const key = questionnaire.questions
    .map((question) => answers[question.id] ?? "-")
    .join("|");
  const published = complete ? data.profiles[key] : undefined;
  const rate = ageOnly ? data.ages[age.value] : published?.rate;
  const employed = !ageOnly && answers.commute !== null;
  const universe = employed ? "employed" : "all";
  const population = `${employed ? "Adultes en emploi" : "Adultes"} en logement ordinaire`;
  const card: Card = {
    id: "profile_frequency",
    status:
      !ageOnly && !complete ? "incomplete" : rate ? "ready" : "suppressed",
    headline:
      !ageOnly && !complete
        ? "Encore quelques points à préciser."
        : rate
          ? "Votre profil, dans la France de 2023."
          : "Ici, on manque de recul.",
    ...(!ageOnly && !complete
      ? {
          message:
            "Complétez les questions pour voir le profil complet. Vous pouvez aussi choisir de comparer uniquement votre âge, ou explorer les critères séparément ci-dessous.",
        }
      : !rate
        ? {
            message:
              "Ce profil n’a pas de résultat publiable dans le catalogue. Cela ne signifie pas qu’il n’existe pas.",
          }
        : {}),
    ...(rate ? { metric: metric(rate) } : {}),
    denominator_label: population,
    criteria_used: criteria,
    evidence_id: `${data.release_id}:${ageOnly ? age.value : key}`,
    caveat:
      "Recensement INSEE 2023, France hors Mayotte. Statistiques arrondies et pré-calculées, pas de personnes identifiées. Les résultats insuffisamment soutenus restent masqués.",
  };
  const features: AgeComparison["features"] = criteria
    .slice(1)
    .map((criterion) => {
      const rates =
        data.marginals[
          `${universe}/${age.value}/${criterion.id}/${criterion.value}`
        ];
      const base = {
        criterion,
        category_label: questionnaire.questions.find(
          (q) => q.id === criterion.id,
        )!.short_label,
      };
      return rates
        ? {
            ...base,
            status: "ready",
            cohort_metric: metric(rates[0]),
            comparator_metric: metric(rates[1]),
            ...(rates[0][1] === "eq" && rates[1][1] === "eq"
              ? {
                  delta_points:
                    Math.round((rates[0][0] - rates[1][0]) * 10) / 10,
                }
              : {}),
          }
        : { ...base, status: "suppressed" };
    });
  const ageCard: AgeComparison = {
    id: "age_comparison",
    status: features.some((f) => f.status === "ready")
      ? "ready"
      : features.length
        ? "suppressed"
        : "not_applicable",
    headline: "Dans votre tranche d’âge.",
    age_label: age.label,
    population_label: population,
    denominator_label: `${population} · ${age.label}`,
    comparator_label: `${population} de tous âges`,
    features,
    evidence_id: `${data.release_id}:age:${age.value}`,
    caveat: "Un critère à la fois, sans cumuler les autres réponses.",
  };
  const ageMap = map(
    data.age_regions[age.value] ?? {},
    [age],
    "age_only",
    false,
  );
  return {
    release_id: data.release_id,
    data_kind: "insee",
    reference_year: 2023,
    source_url: data.source_url,
    scope: "Adultes en logement ordinaire, France hors Mayotte.",
    cards: [card, ageCard],
    regional_map: ageOnly
      ? ageMap
      : map(published?.regions ?? {}, criteria, "full_profile", employed),
    age_map: ageMap,
    age_distribution: questionnaire.questions[0].options.flatMap((option) =>
      data.ages[option.value]
        ? [
            {
              label: option.label,
              selected: option.value === age.value,
              metric: metric(data.ages[option.value]!),
            },
          ]
        : [],
    ),
    warnings: [
      "Catalogue public limité aux profils complets, à l’âge seul et aux comparaisons séparées. Aucun filtre n’est retiré automatiquement.",
    ],
  };
}
