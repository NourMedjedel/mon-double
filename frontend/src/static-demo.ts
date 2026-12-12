/** Browser-only mirror of the Python engine, restricted to the fictional fixture. */
import sourceQuestions from "../../backend/src/mon_double/resources/questionnaire.json";
import snapshot from "../../backend/src/mon_double/resources/demo-aggregates.json";
import { EMPLOYED, choose } from "./flow";
import type {
  Answers,
  Dataset,
  Metric,
  Portrait,
  QuestionId,
  Questionnaire,
} from "./types";

export const questionnaire = sourceQuestions as Questionnaire;
if (
  snapshot.data_kind !== "synthetic" ||
  snapshot.contract_version !== questionnaire.version
)
  throw new Error(
    "Only the reviewed fictional fixture can be bundled for Pages.",
  );

export const dataset: Dataset = {
  release_id: snapshot.release_id,
  data_kind: "synthetic",
  reference_year: null,
  real_data_enabled: false,
  public_release_allowed: false,
};

type Cell = Record<QuestionId, string | null> & {
  raw_n: number;
  sum_w: number;
  sum_w2: number;
};

function summarize(cells: Cell[]) {
  return cells.reduce(
    (total, cell) => ({
      raw_n: total.raw_n + cell.raw_n,
      sum_w: total.sum_w + cell.sum_w,
      sum_w2: total.sum_w2 + cell.sum_w2,
    }),
    { raw_n: 0, sum_w: 0, sum_w2: 0 },
  );
}
function supported(total: ReturnType<typeof summarize>) {
  const effective = total.sum_w2 ? total.sum_w ** 2 / total.sum_w2 : 0;
  return total.raw_n >= 100 && effective >= 100 && total.sum_w >= 500;
}
function metric(numerator: number, denominator: number): Metric {
  const rate = (numerator / denominator) * 100;
  if (rate < 0.1)
    return {
      value: 0.1,
      unit: "percent",
      operator: "lt",
      rounding: "threshold_bound",
    };
  if (rate > 99.9)
    return {
      value: 99.9,
      unit: "percent",
      operator: "gt",
      rounding: "threshold_bound",
    };
  return {
    value: Math.round(rate * 10) / 10,
    unit: "percent",
    operator: "eq",
    rounding: "one_decimal_half_up",
  };
}

// Match the Python evidence hash: sorted keys, comma/colon spacing, no hidden values.
async function evidenceId(selected: Record<string, string>) {
  const criteria = Object.keys(selected)
    .sort()
    .map((key) => `${JSON.stringify(key)}: ${JSON.stringify(selected[key])}`)
    .join(", ");
  const evidence = `{"criteria": {${criteria}}, "methodology": "synthetic-guards-v1", "release": "${snapshot.release_id}"}`;
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(evidence),
  );
  return (
    "demo-" +
    Array.from(new Uint8Array(digest), (byte) =>
      byte.toString(16).padStart(2, "0"),
    )
      .join("")
      .slice(0, 12)
  );
}

export async function createPortrait(
  answers: Answers,
  version: string,
): Promise<Portrait> {
  if (version !== questionnaire.version || !answers.age_band)
    throw new Error(
      "Certaines réponses ne sont pas compatibles. Vérifiez vos choix.",
    );
  const sanitized = choose(answers, "activity", answers.activity);
  const selected: Record<string, string> = {};
  const criteria = questionnaire.questions.flatMap((question) => {
    const value = sanitized[question.id];
    if (value === null) return [];
    const option = question.options.find((item) => item.value === value);
    if (!option)
      throw new Error("Une réponse ne correspond pas au questionnaire.");
    selected[question.id] = value;
    return [{ id: question.id, value, label: option.label }];
  });
  const eligible: Cell[] = snapshot.cells.filter(
    (cell) => !selected.commute || EMPLOYED.has(cell.activity),
  );
  const matches = (cell: Cell) =>
    Object.entries(selected).every(
      ([key, value]) => cell[key as QuestionId] === value,
    );
  const numerator = summarize(eligible.filter(matches));
  const complement = summarize(eligible.filter((cell) => !matches(cell)));
  const denominator = summarize(eligible);
  const ready =
    denominator.raw_n >= 1000 && supported(numerator) && supported(complement);
  return {
    release_id: snapshot.release_id,
    data_kind: "synthetic",
    scope: "Échantillon synthétique d’adultes vivant en ménage ordinaire.",
    cards: [
      {
        id: "profile_frequency",
        status: ready ? "ready" : "suppressed",
        headline: ready
          ? "Votre profil, dans notre mini-monde."
          : "Ici, on manque de recul.",
        ...(ready
          ? { metric: metric(numerator.sum_w, denominator.sum_w) }
          : {}),
        denominator_label:
          (selected.commute ? "Adultes en emploi" : "Adultes") +
          " de l’échantillon fictif",
        criteria_used: criteria,
        evidence_id: await evidenceId(selected),
        caveat:
          "Données entièrement fictives. Ce résultat ne décrit pas la population française.",
      },
    ],
    warnings: [
      "Démonstration synthétique : aucune conclusion sur votre rareté réelle.",
    ],
  };
}
