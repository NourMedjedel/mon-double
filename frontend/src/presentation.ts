import type { Metric } from "./types";

export function metricPresentation(metric: Metric) {
  const number = new Intl.NumberFormat("fr-FR", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  }).format(metric.value);
  const bound =
    metric.operator === "lt"
      ? "Moins de"
      : metric.operator === "gt"
        ? "Plus de"
        : "";
  return {
    number,
    bound,
    spoken: `${bound ? bound + " " : ""}${number} pour cent`,
  };
}
