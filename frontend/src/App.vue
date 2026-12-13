<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { getPortrait, loadDataset, loadQuestionnaire } from "./api";
import { choose, emptyAnswers, exampleAnswers, visibleQuestions } from "./flow";
import type {
  Answers,
  Dataset,
  Portrait,
  Questionnaire,
  Card,
  AgeComparison,
  RegionalMirror,
} from "./types";
import { metricPresentation } from "./presentation";
import DoubleIllustration from "./components/DoubleIllustration.vue";
import ComparisonCards from "./components/ComparisonCards.vue";
import ResultStory from "./components/ResultStory.vue";
import FranceMap from "./components/FranceMap.vue";

const homeUrl = import.meta.env.BASE_URL;
const questionnaire = ref<Questionnaire | null>(null);
const dataset = ref<Dataset | null>(null);
const answers = ref<Answers>(emptyAnswers());
const step = ref(0);
const result = ref<Portrait | null>(null);
const analysis = ref(false);
async function openAnalysis() {
  analysis.value = true;
  await focusHeading();
}
const busy = ref(false);
const advancing = ref(false);
let advanceTimer: ReturnType<typeof setTimeout> | undefined;
function cancelAdvance() {
  clearTimeout(advanceTimer);
  advanceTimer = undefined;
  advancing.value = false;
}
onBeforeUnmount(cancelAdvance);
const portraitSignal = computed(() =>
  Object.values(answers.value).filter(Boolean).join("|"),
);
function followPointer(event: PointerEvent) {
  const surface = event.currentTarget as HTMLElement;
  surface.style.setProperty(
    "--look-x",
    `${(event.clientX / window.innerWidth - 0.5) * 9}px`,
  );
  surface.style.setProperty(
    "--look-y",
    `${(event.clientY / window.innerHeight - 0.5) * 6}px`,
  );
}
function resetPointer(event: PointerEvent) {
  const surface = event.currentTarget as HTMLElement;
  surface.style.setProperty("--look-x", "0px");
  surface.style.setProperty("--look-y", "0px");
}
const error = ref("");
const methodDialog = ref<HTMLDialogElement | null>(null);
const heading = ref<HTMLElement | null>(null);
const questions = computed(() =>
  questionnaire.value
    ? visibleQuestions(questionnaire.value.questions, answers.value)
    : [],
);
const current = computed(() => questions.value[step.value]);
const card = computed(() =>
  result.value?.cards.find((c): c is Card => c.id === "profile_frequency"),
);
const ageComparison = computed(() =>
  result.value?.cards.find(
    (c): c is AgeComparison => c.id === "age_comparison",
  ),
);
const regionalMirror = computed(() =>
  result.value?.cards.find(
    (c): c is RegionalMirror => c.id === "regional_mirror",
  ),
);
const lastStep = computed(() => step.value === questions.value.length - 1);
const canContinue = computed(
  () =>
    current.value &&
    (!current.value.required || answers.value[current.value.id] !== null),
);
const metric = computed(() =>
  card.value?.metric ? metricPresentation(card.value.metric) : null,
);
const isReal = computed(
  () => (result.value?.data_kind ?? dataset.value?.data_kind) === "insee",
);
const isPublic = computed(() => dataset.value?.public_release_allowed === true);
const referenceYear = computed(
  () => result.value?.reference_year ?? dataset.value?.reference_year,
);
const circumference = 2 * Math.PI * 58;
const ringOffset = computed(
  () => circumference * (1 - (card.value?.metric?.value ?? 0) / 100),
);

async function focusHeading() {
  await nextTick();
  const title = heading.value;
  if (!title) return;
  title.focus({ preventScroll: true });
  // Keep the new question and its progress visible, including after a tall step.
  const card = title.closest<HTMLElement>(".question-card, .result-card");
  if (!card) return;
  const bounds = card.getBoundingClientRect();
  if (bounds.top < 16 || bounds.bottom > window.innerHeight - 16)
    card.scrollIntoView({ block: "start", behavior: "instant" });
}
async function initialize() {
  error.value = "";
  try {
    const [questions, metadata] = await Promise.all([
      loadQuestionnaire(),
      loadDataset(),
    ]);
    questionnaire.value = questions;
    dataset.value = metadata;
  } catch {
    error.value =
      "Le questionnaire ne répond pas pour le moment. Réessayez dans un instant.";
  }
}
function storeChoice(value: string) {
  if (current.value && !busy.value && !advancing.value)
    answers.value = choose(answers.value, current.value.id, value);
}
function select(value: string) {
  if (!current.value || busy.value || advancing.value) return;
  storeChoice(value);
  const questionId = current.value.id;
  advancing.value = true;
  advanceTimer = setTimeout(() => {
    cancelAdvance();
    if (current.value?.id === questionId) void next();
  }, 160);
}
async function submit() {
  cancelAdvance();
  if (!questionnaire.value || !answers.value.age_band) return;
  busy.value = true;
  error.value = "";
  try {
    analysis.value = false;
    result.value = await getPortrait(
      answers.value,
      questionnaire.value.version,
    );
    await focusHeading();
  } catch (failure) {
    error.value =
      failure instanceof Error
        ? failure.message
        : "Le calcul a échoué. Réessayez.";
  } finally {
    busy.value = false;
  }
}
async function next() {
  if (!canContinue.value || busy.value) return;
  if (lastStep.value) await submit();
  else {
    step.value += 1;
    error.value = "";
    await focusHeading();
  }
}
async function skip() {
  if (!current.value || current.value.required) return;
  cancelAdvance();
  answers.value = choose(answers.value, current.value.id, null);
  await next();
}
async function back() {
  cancelAdvance();
  step.value = Math.max(0, step.value - 1);
  error.value = "";
  await focusHeading();
}
async function edit() {
  cancelAdvance();
  result.value = null;
  step.value = 0;
  await focusHeading();
}
async function restart() {
  cancelAdvance();
  answers.value = emptyAnswers();
  result.value = null;
  step.value = 0;
  error.value = "";
  await focusHeading();
}
async function example() {
  if (busy.value) return;
  answers.value = exampleAnswers();
  await submit();
}
async function ageOnly() {
  answers.value = { ...emptyAnswers(), age_band: answers.value.age_band };
  await submit();
}
onMounted(initialize);
</script>

<template>
  <div
    class="page-shell"
    @pointermove="followPointer"
    @pointerleave="resetPointer"
  >
    <header class="topbar">
      <a class="wordmark" :href="homeUrl" aria-label="Mon Double, accueil"
        ><svg class="brand-mark" viewBox="0 0 52 48" aria-hidden="true">
          <rect
            x="3"
            y="12"
            width="27"
            height="32"
            rx="13"
            fill="#2e63cf"
            transform="rotate(-8 3 12)"
          />
          <rect
            x="22"
            y="4"
            width="26"
            height="34"
            rx="13"
            fill="#f5d774"
            transform="rotate(7 22 4)"
          />
          <path
            d="M10 24v3m10-4v3m-10 5q6 6 12 0"
            fill="none"
            stroke="white"
            stroke-width="2.3"
            stroke-linecap="round"
          />
          <path
            d="M29 17v3m10-2v3m-11 5q6 6 12 0"
            fill="none"
            stroke="#253755"
            stroke-width="2.3"
            stroke-linecap="round"
          /></svg
        >mon double<span class="brand-period">.</span></a
      >
      <div class="header-actions">
        <span class="demo-tag">{{
          !dataset && !result
            ? "Chargement…"
            : isReal
              ? `INSEE · ${referenceYear}`
              : "Démo synthétique"
        }}</span><button
          class="text-button how-button"
          @click="methodDialog?.showModal()"
        >
          Comment ça marche ?
        </button>
      </div>
    </header>

    <main
      class="main-layout"
      :class="{ 'story-layout': result && isPublic && !analysis }"
    >
      <section
        v-if="!result || !isPublic || analysis"
        class="intro"
        aria-labelledby="intro-title"
      >
        <p class="eyebrow">Un petit portrait statistique</p>
        <h1 id="intro-title">
          Unique.<br />Mais à quel
          <span class="accent-word">point<span class="word-dot">?</span></span>
        </h1>
        <p class="intro-copy">
          Des points communs, des petites différences.<br />Et si on regardait
          où vous vous situez ?
        </p>
        <DoubleIllustration :signal="portraitSignal" />
        <div class="intro-bottom">
          <span class="mini-stack" aria-hidden="true"
            ><i></i><i></i><i></i
          ></span>
          <p>
            Quelques questions.<br /><strong>Un portrait à explorer.</strong>
          </p>
        </div>
        <p class="scope-note">
          Adultes en logement ordinaire, en France hors Mayotte.
          <button @click="methodDialog?.showModal()">
            Mon cas est différent
          </button>
        </p>
      </section>

      <section
        v-if="!result"
        class="question-card"
        :aria-busy="busy"
        aria-label="Créer mon portrait"
      >
        <template v-if="questionnaire && current">
          <div class="progress-header">
            <span>Une réponse, puis la suite.</span
            ><span class="step-count" aria-live="polite"
              >{{ step + 1 }} <span>/ {{ questions.length }}</span></span
            >
          </div>
          <div
            class="step-track"
            role="progressbar"
            :aria-valuenow="step + 1"
            :aria-valuemax="questions.length"
            aria-valuemin="0"
            aria-label="Progression du questionnaire"
          >
            <span
              v-for="(_, index) in questions"
              :key="index"
              :class="{ filled: index <= step }"
            ></span>
          </div>
          <form @submit.prevent>
            <div :key="current.id" class="question-content">
              <span class="question-category">{{ current.short_label }}</span>
              <h2 id="question-title" ref="heading" tabindex="-1">
                {{ current.title }}
              </h2>
              <p id="question-hint" class="question-hint">{{ current.hint }}</p>
              <fieldset
                class="option-grid"
                :class="{
                  'age-options': current.id === 'age_band',
                  'housing-options': current.id === 'housing',
                }"
                aria-labelledby="question-title"
                aria-describedby="question-hint"
              >
                <label
                  v-for="option in current.options"
                  :key="option.value"
                  class="option"
                  :class="{ selected: answers[current.id] === option.value }"
                >
                  <input
                    type="radio"
                    :name="current.id"
                    :value="option.value"
                    :checked="answers[current.id] === option.value"
                    :required="current.required"
                    :disabled="busy || advancing"
                    @change="storeChoice(option.value)"
                    @click="select(option.value)"
                    @keydown.enter.prevent="
                      !$event.repeat && select(option.value)
                    "
                  />
                  <span class="option-copy"
                    ><span class="option-label">{{ option.label }}</span
                    ><span v-if="option.detail" class="option-detail">{{
                      option.detail
                    }}</span></span
                  >
                  <span class="choice-indicator" aria-hidden="true"
                    ><svg
                      v-if="answers[current.id] === option.value"
                      viewBox="0 0 16 16"
                    >
                      <path d="m4 8 3 3 5-6" /></svg
                  ></span>
                </label>
              </fieldset>
            </div>
            <p v-if="error" class="error-message" role="alert">{{ error }}</p>
            <div v-if="step > 0 || !current.required" class="question-actions">
              <button
                v-if="step > 0"
                type="button"
                class="text-button back-button"
                :disabled="busy"
                @click="back"
              >
                Retour</button
              ><button
                v-if="!current.required"
                type="button"
                class="primary-button"
                :disabled="busy || advancing"
                @click="skip"
              >
                <span
                  v-if="busy"
                  class="button-spinner"
                  aria-hidden="true"
                ></span
                >{{
                  busy
                    ? "Calcul en cours…"
                    : lastStep
                      ? "Terminer sans cette réponse"
                      : "Passer cette question"
                }}
              </button>
            </div>
            <div v-if="current.required" class="under-actions">
              <button
                type="button"
                class="text-button example-button"
                :disabled="busy"
                @click="example"
              >
                Ou voir un profil d’exemple
              </button>
            </div>
          </form>
          <p class="card-footnote">
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <rect x="4" y="9" width="12" height="8" rx="2" />
              <path d="M6 9V6a4 4 0 0 1 8 0v3" /></svg
            >Pas de compte. Vos réponses ne sont pas enregistrées.
          </p>
        </template>
        <div v-else class="loading-panel">
          <span v-if="!error" class="loading-mark" aria-hidden="true"></span>
          <h2>{{ error ? "Une petite pause technique." : "Un instant…" }}</h2>
          <p>{{ error || "Le questionnaire se prépare." }}</p>
          <button v-if="error" class="primary-button" @click="initialize">
            Réessayer
          </button>
        </div>
      </section>

      <ResultStory
        v-if="result && card && isPublic"
        v-show="!analysis"
        :key="card.evidence_id"
        :active="!analysis"
        :portrait="result"
        :card="card"
        :age="ageComparison"
        @summary="openAnalysis"
        @edit="edit"
      />
      <section
        v-if="result && card && (!isPublic || analysis)"
        class="result-card"
        :aria-busy="busy"
        :aria-label="
          isReal
            ? 'Votre portrait statistique INSEE'
            : 'Votre portrait synthétique'
        "
      >
        <button v-if="isPublic" class="text-button" @click="analysis = false">
          ← Retour au récit
        </button>
        <div class="result-topline">
          <span class="result-tag">Votre portrait</span
          ><button class="text-button" :disabled="busy" @click="restart">
            Recommencer
          </button>
        </div>
        <div class="fiction-notice">
          {{
            isReal
              ? `${isPublic ? "INSEE" : "Aperçu local"} · RP${referenceYear} · France hors Mayotte`
              : "Données fictives · aucune estimation de la population française"
          }}
        </div>
        <h2 ref="heading" tabindex="-1">{{ card.headline }}</h2>
        <template v-if="card.status === 'ready' && card.metric">
          <div class="metric-row">
            <div>
              <p v-if="metric?.bound" class="metric-bound" aria-hidden="true">
                {{ metric.bound }}
              </p>
              <div class="percentage" role="img" :aria-label="metric?.spoken">
                {{ metric?.number }}<span>%</span>
              </div>
              <p class="metric-caption">
                des {{ card.denominator_label.toLocaleLowerCase("fr-FR") }}
                partagent ces critères.
              </p>
            </div>
            <div class="ring">
              <svg viewBox="0 0 140 140" role="img" aria-hidden="true">
                <circle cx="70" cy="70" r="58" class="ring-track" />
                <circle
                  v-if="card.metric.operator === 'eq'"
                  cx="70"
                  cy="70"
                  r="58"
                  class="ring-value"
                  :stroke-dasharray="circumference"
                  :stroke-dashoffset="ringOffset"
                />
                <path d="M58 62v6m24-6v6M57 81q13 13 26 0" class="ring-face" />
              </svg>
            </div>
          </div>
        </template>
        <div v-else class="suppressed-message">
          <span class="no-number" aria-hidden="true">?</span>
          <p>
            {{
              card.message
                ? card.message
                : isReal
                  ? "Pas assez de données pour afficher un pourcentage fiable. Cela ne signifie pas que ce profil n’existe pas."
                  : "Pas assez de soutien dans cet échantillon fictif pour afficher un pourcentage. Cela ne dit rien de votre rareté réelle."
            }}
          </p>
        </div>
        <div class="criteria-heading">
          <span
            >Comparaison sur {{ card.criteria_used.length }}
            {{ card.criteria_used.length > 1 ? "critères" : "critère" }}</span
          ><button class="text-button" :disabled="busy" @click="edit">
            Modifier
          </button>
        </div>
        <div class="criteria-chips">
          <span v-for="criterion in card.criteria_used" :key="criterion.id">{{
            criterion.label
          }}</span>
        </div>
        <p v-if="error" class="error-message" role="alert">{{ error }}</p>
        <div
          v-if="card.status === 'suppressed' || card.status === 'incomplete'"
          class="broaden"
        >
          <p>Pour élargir, on peut retirer toutes les réponses sauf l’âge.</p>
          <button class="primary-button" :disabled="busy" @click="ageOnly">
            {{ busy ? "Calcul en cours…" : "Comparer sur l’âge uniquement" }}
          </button>
        </div>
        <details class="evidence">
          <summary>
            Comprendre ce résultat<span aria-hidden="true">+</span>
          </summary>
          <div class="evidence-content">
            <p>
              On additionne les poids des profils correspondant à vos choix,
              puis on divise par les poids de la population comparable.
            </p>
            <p>
              <strong>Population comparée :</strong>
              {{ card.denominator_label }}.
            </p>
            <p>
              {{
                metric?.bound
                  ? "Le taux est présenté comme une borne."
                  : "Le pourcentage est arrondi à une décimale."
              }}
              Un résultat insuffisamment soutenu reste masqué. Aucun critère
              n’est retiré automatiquement.
            </p>
            <p v-if="isReal">{{ card.caveat }}</p>
            <p class="technical-proof">
              Jeu : {{ result.release_id }}<br />Preuve : {{ card.evidence_id }}
            </p>
          </div>
        </details>
        <p v-if="isReal" class="result-bottom-note">
          <a :href="result.source_url" target="_blank" rel="noopener noreferrer"
            >Source : Insee, RP{{ referenceYear }}</a
          ><br />
          Une estimation statistique, aucun « double » identifié.
        </p>
        <p v-else class="result-bottom-note">
          Un calcul réel, sur un échantillon inventé.<br />Les portraits INSEE
          ne sont pas encore activés.
        </p>
      </section>
    </main>

    <FranceMap
      v-if="(!isPublic || analysis) && result?.regional_map && result?.age_map"
      :full="result.regional_map"
      :age="result.age_map"
    />

    <ComparisonCards
      v-if="result && (!isPublic || analysis)"
      :age="ageComparison"
      :regional="regionalMirror"
      :distribution="result.age_distribution"
    />

    <footer class="footer">
      <p>Un peu de recul sur ce qui nous ressemble.</p>
      <div>
        <button class="text-button" @click="methodDialog?.showModal()">
          La méthode</button
        ><a
          href="https://github.com/NourMedjedel/mon-double"
          target="_blank"
          rel="noopener noreferrer"
          >Le code</a
        >
      </div>
    </footer>

    <dialog
      ref="methodDialog"
      class="method-dialog"
      aria-labelledby="method-title"
      @click="
        (event) => {
          if (event.target === methodDialog) methodDialog?.close();
        }
      "
    >
      <div class="dialog-header">
        <span class="eyebrow">La méthode</span
        ><button
          class="close-button"
          aria-label="Fermer"
          @click="methodDialog?.close()"
        >
          ×
        </button>
      </div>
      <h2 id="method-title">Des profils.<br />Pas des personnes.</h2>
      <p>
        Mon Double compare des caractéristiques regroupées, sans chercher de
        personne identifiable.
      </p>
      <h3>
        {{
          isReal
            ? `Des données INSEE de ${referenceYear}.`
            : "Cette démo est fictive."
        }}
      </h3>
      <p v-if="isReal">
        Vos réponses sont comparées au recensement de {{ referenceYear }}, pas à
        la population actuelle. Le calcul conserve les poids statistiques et
        utilise
        {{
          isPublic
            ? "des cartes statistiques pré-calculées"
            : "un petit agrégat local"
        }}. Les profils insuffisamment soutenus restent masqués. Les taux sous
        0,1 % sont affichés « moins de 0,1 % ». Les situations contradictoires
        dans les données sont exclues des comparaisons.
      </p>
      <p v-if="isPublic">
        La version publique propose les profils complets, l’âge seul et chaque
        caractéristique séparément. Elle ne calcule pas librement tous les
        croisements de réponses partielles. Aucun critère n’est retiré sans
        votre choix explicite. La carte place des repères de régions, pas des
        personnes.
      </p>
      <p v-if="!isReal">
        Les pourcentages viennent d’un jeu d’essai synthétique. Ils servent à
        montrer le fonctionnement du calcul et ne décrivent pas la France.
      </p>
      <h3>Un périmètre précis.</h3>
      <p>
        Le projet vise les adultes en logement ordinaire, en France hors
        Mayotte. Les mineurs, les personnes vivant en communauté et les autres
        situations hors de ce cadre ne sont pas représentés par ce
        questionnaire.
      </p>
      <h3>Vous gardez la main.</h3>
      <p>
        Seul l’âge est obligatoire. Une réponse passée n’est pas devinée. Les
        autres réponses peuvent être modifiées, et restent en mémoire uniquement
        tant que cette page est ouverte.
      </p>
      <button class="primary-button" @click="methodDialog?.close()">
        C’est compris
      </button>
    </dialog>
  </div>
</template>
