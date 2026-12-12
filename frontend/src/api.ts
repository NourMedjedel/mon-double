import type { Answers, Dataset, Portrait, Questionnaire } from "./types";
import { payload } from "./flow";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    signal: AbortSignal.timeout(10000),
    cache: "no-store",
  });
  if (!response.ok)
    throw new Error(
      response.status === 422
        ? "Certaines réponses ne sont pas compatibles. Vérifiez vos choix."
        : "Le calcul est momentanément indisponible. Réessayez dans un instant.",
    );
  return response.json() as Promise<T>;
}
export const loadQuestionnaire = () =>
  import.meta.env.MODE === "pages"
    ? import("./public-data").then((demo) => demo.questionnaire)
    : request<Questionnaire>("/v1/questionnaire");
export const loadDataset = () =>
  import.meta.env.MODE === "pages"
    ? import("./public-data").then((demo) => demo.dataset)
    : request<Dataset>("/v1/dataset");
export const getPortrait = (answers: Answers, version: string) =>
  import.meta.env.MODE === "pages"
    ? import("./public-data").then((demo) =>
        demo.createPortrait(answers, version),
      )
    : request<Portrait>("/v1/portrait", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload(answers, version)),
      });
