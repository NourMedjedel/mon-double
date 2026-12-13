import { metricPresentation } from "./presentation";
import type { AgeComparison, Metric } from "./types";

export function displayRate(metric: Metric) {
  const { bound, number } = metricPresentation(metric);
  return [bound, number, "%"].filter(Boolean).join(" ");
}

// Only the published rounded cohort rates from one age card are comparable.
export function extreme(age: AgeComparison | undefined, high: boolean) {
  const features = age?.features ?? [];
  const visible = features.filter(
    (f) => f.status === "ready" && f.cohort_metric,
  );
  if (visible.length < 2)
    return {
      labels: [],
      note: "Il faut au moins deux caractéristiques publiées dans cette tranche d’âge pour les comparer.",
    };
  if (visible.some((f) => f.cohort_metric!.operator !== "eq"))
    return {
      labels: [],
      note: "Au moins un taux est publié sous forme de borne. Le classement reste indéterminé.",
    };
  const values = visible.map((f) => f.cohort_metric!.value);
  const target = high ? Math.max(...values) : Math.min(...values);
  const chosen = visible.filter((f) => f.cohort_metric!.value === target);
  return {
    rate: chosen[0].cohort_metric,
    labels: chosen.map((f) => f.criterion.label),
    note: [
      chosen.length > 1
        ? "Ex æquo à la précision publiée."
        : "Taux arrondis au dixième.",
      visible.length < features.length
        ? "Certains critères sont indisponibles et exclus du classement."
        : "",
      "Chaque réponse est comparée séparément.",
    ]
      .filter(Boolean)
      .join(" "),
  };
}
