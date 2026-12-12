<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import type { AgeComparison, Metric, RegionalMirror } from "../types";
import { metricPresentation } from "../presentation";

const props = defineProps<{
  age?: AgeComparison;
  regional?: RegionalMirror;
  distribution?: { label: string; selected: boolean; metric: Metric }[];
}>();
const active = ref(0);
watch(
  () => props.age?.features,
  (features) => {
    active.value = Math.max(
      0,
      features?.findIndex((feature) => feature.status === "ready") ?? 0,
    );
  },
  { immediate: true },
);
const feature = computed(() => props.age?.features[active.value]);
const delta = computed(() => {
  const value = feature.value?.delta_points;
  return value == null
    ? null
    : new Intl.NumberFormat("fr-FR", {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
        signDisplay: "exceptZero",
      }).format(value);
});
function rate(metric: Metric) {
  const formatted = metricPresentation(metric);
  return `${formatted.bound ? formatted.bound + " " : ""}${formatted.number} %`;
}
async function moveTab(event: KeyboardEvent, index: number) {
  const count = props.age?.features.length ?? 0;
  if (!count || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key))
    return;
  event.preventDefault();
  active.value =
    event.key === "Home"
      ? 0
      : event.key === "End"
        ? count - 1
        : (index + (event.key === "ArrowRight" ? 1 : -1) + count) % count;
  const buttons = (
    event.currentTarget as HTMLButtonElement
  ).parentElement?.querySelectorAll<HTMLButtonElement>("button");
  await nextTick();
  buttons?.[active.value]?.focus();
}
</script>

<template>
  <section
    v-if="age || regional || distribution?.length"
    class="insights-grid"
    aria-label="Explorer les comparaisons"
  >
    <article
      v-if="age"
      class="insight-card age-insight"
      aria-labelledby="age-card-title"
    >
      <div class="insight-topline">
        <span class="insight-tag">Entre générations</span
        ><span class="edition-tag">{{ age.age_label }}</span>
      </div>
      <h2 id="age-card-title">{{ age.headline }}</h2>
      <p class="insight-intro">{{ age.caveat }}</p>
      <template v-if="age.features.length">
        <div
          class="feature-tabs"
          role="tablist"
          aria-label="Caractéristique à comparer"
        >
          <button
            v-for="(item, index) in age.features"
            :id="`feature-tab-${index}`"
            :key="item.criterion.id"
            type="button"
            role="tab"
            :aria-selected="active === index"
            aria-controls="age-panel"
            :tabindex="active === index ? 0 : -1"
            @click="active = index"
            @keydown="moveTab($event, index)"
          >
            {{ item.category_label }}
          </button>
        </div>
        <div
          v-if="feature"
          id="age-panel"
          role="tabpanel"
          :aria-labelledby="`feature-tab-${active}`"
          tabindex="0"
          class="age-panel"
        >
          <h3>{{ feature.criterion.label }}</h3>
          <template
            v-if="
              feature.status === 'ready' &&
              feature.cohort_metric &&
              feature.comparator_metric
            "
          >
            <div class="bar-row">
              <span>{{ age.age_label }}</span><strong>{{
                rate(feature.cohort_metric)
              }}</strong>
            </div>
            <div
              v-if="feature.cohort_metric.operator === 'eq'"
              class="bar-track"
              aria-hidden="true"
            >
              <span
                :style="{ width: `${feature.cohort_metric.value}%` }"
              ></span>
            </div>
            <div class="bar-row comparator-row">
              <span>Tous les âges</span
              ><strong>{{ rate(feature.comparator_metric) }}</strong>
            </div>
            <div
              v-if="feature.comparator_metric.operator === 'eq'"
              class="bar-track comparator-track"
              aria-hidden="true"
            >
              <span
                :style="{ width: `${feature.comparator_metric.value}%` }"
              ></span>
            </div>
            <p v-if="delta !== null" class="delta-line">
              <span class="delta-badge"
                >{{ delta }} point{{
                  Math.abs(feature.delta_points ?? 0) === 1 ? "" : "s"
                }}</span
              ><span>par rapport à tous les âges</span>
            </p>
          </template>
          <p v-else class="insight-unavailable">
            Pas assez de données pour comparer ce critère sans donner une
            précision trompeuse.
          </p>
        </div>
      </template>
      <p v-else class="insight-unavailable">
        Ajoutez une réponse en plus de l’âge pour découvrir cette comparaison.
      </p>
      <p class="population-note">{{ age.population_label }} · RP2023</p>
      <details class="insight-method">
        <summary>Lire cette comparaison</summary>
        <p>
          {{ age.denominator_label }}. Référence : {{ age.comparator_label }}.
          {{ age.caveat }} L’écart en points est calculé à partir des deux taux
          arrondis affichés.
        </p>
      </details>
    </article>

    <article
      v-if="distribution?.length"
      class="insight-card distribution-insight"
      aria-labelledby="distribution-title"
    >
      <div class="insight-topline">
        <span class="insight-tag">Vue d’ensemble</span
        ><span class="edition-tag">RP2023</span>
      </div>
      <h2 id="distribution-title">Les générations, en un coup d’œil.</h2>
      <p class="insight-intro">
        La répartition des adultes par tranche d’âge. Votre génération est mise
        en lumière.
      </p>
      <div
        class="distribution-chart"
        role="img"
        :aria-label="
          distribution
            .map(
              (item) =>
                `${item.label} : ${rate(item.metric)}${item.selected ? ', votre tranche d’âge' : ''}`,
            )
            .join('; ')
        "
      >
        <div
          v-for="item in distribution"
          :key="item.label"
          :class="['distribution-row', { 'my-age': item.selected }]"
          aria-hidden="true"
        >
          <div>
            <span>{{ item.label }} <i v-if="item.selected">vous</i></span
            ><strong>{{ rate(item.metric) }}</strong>
          </div>
          <b
            ><span
              :style="{ width: `${(item.metric.value / 30) * 100}%` }"
            ></span
          ></b>
        </div>
      </div>
      <div class="distribution-axis" aria-hidden="true">
        <span>0 %</span><span>30 %</span>
      </div>
      <p class="population-note">
        Adultes de tous âges en logement ordinaire · France hors Mayotte ·
        Source : INSEE, RP2023. Pas de restriction aux personnes en emploi.
      </p>
    </article>

    <article
      v-if="regional"
      class="insight-card region-insight"
      aria-labelledby="region-card-title"
    >
      <div class="insight-topline">
        <span class="insight-tag region-tag">L’écho régional</span
        ><span class="edition-tag">RP2023</span>
      </div>
      <h2 id="region-card-title">{{ regional.headline }}</h2>
      <template
        v-if="
          regional.status === 'ready' &&
          regional.metric &&
          regional.national_metric
        "
      >
        <div class="region-destination">
          <h3>{{ regional.region_label }}</h3>
          <svg viewBox="0 0 80 80" aria-hidden="true">
            <circle cx="40" cy="40" r="34" />
            <circle cx="40" cy="40" r="28" />
            <path
              d="M29 30c-7 0-12 5-12 12s5 12 12 12 12-5 12-12-5-12-12-12Z"
            />
            <path
              d="M47 25c-8 0-14 6-14 14s6 14 14 14 14-6 14-14-6-14-14-14Z"
            />
            <path
              d="M24 39v3m10-3v3m-10 5q5 5 10 0M43 35v3m10-3v3m-10 5q5 5 10 0"
            />
          </svg>
        </div>
        <p class="region-definition">
          {{ regional.denominator_label }}. Vos réponses ensemble, âge compris.
        </p>
        <div class="region-metrics">
          <div>
            <span>Dans cette région</span
            ><strong>{{ rate(regional.metric) }}</strong>
          </div>
          <div class="national-tile">
            <span>France hors Mayotte</span
            ><strong
              :class="{
                'bounded-value': regional.national_metric.operator !== 'eq',
              }"
              >{{ rate(regional.national_metric) }}</strong
            >
          </div>
        </div>
        <p class="coverage-note">{{ regional.message }}</p>
      </template>
      <p v-else class="insight-unavailable regional-unavailable">
        {{ regional.message }}
      </p>
      <details class="insight-method">
        <summary>Lire cette comparaison</summary>
        <p>
          {{ regional.denominator_label }}. On compare des proportions, pas des
          nombres de personnes. Au moins trois régions doivent être suffisamment
          soutenues ; des taux trop proches ne sont pas départagés. Il s’agit
          d’une fréquence statistique, pas d’une affinité personnelle.
        </p>
      </details>
    </article>
  </section>
</template>

<style scoped>
.insights-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 24px;
  margin: 0 0 60px;
}
.insight-card {
  min-width: 0;
  border: 1px solid var(--line);
  background: var(--surface);
  border-radius: 30px;
  padding: 30px 32px;
  box-shadow: none;
}
.age-insight {
  background: #fff9e8;
  border-color: #eee2bd;
}
.region-insight {
  background: #edf5ff;
  border-color: #d3e4f8;
}
.distribution-insight {
  background: #f0f5ff;
  border-color: #d3e1f8;
}
.distribution-chart {
  margin-top: 26px;
}
.distribution-axis {
  display: flex;
  justify-content: space-between;
  font-size: 0.875rem;
  color: var(--muted);
}
.distribution-row {
  margin: 0 0 18px;
}
.distribution-row > div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 0.875rem;
  color: var(--muted);
  align-items: center;
}
.distribution-row strong {
  color: #647d9f;
  font-size: 1.05rem;
}
.distribution-row > b {
  display: block;
  height: 9px;
  border-radius: 10px;
  background: #e2eafa;
  overflow: hidden;
  margin-top: 9px;
}
.distribution-row > b > span {
  display: block;
  height: 100%;
  background: #a4bae4;
  border-radius: 10px;
}
.distribution-row.my-age strong {
  color: var(--accent);
}
.distribution-row.my-age > b > span {
  background: var(--accent);
}
.distribution-row i {
  font-style: normal;
  font-size: 0.875rem;
  background: var(--sun);
  border-radius: 12px;
  padding: 3px 8px;
  color: var(--ink);
  margin-left: 5px;
}
.insight-topline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 22px;
}
.insight-tag {
  background: #e4edff;
  color: var(--accent);
  padding: 7px 12px;
  border-radius: 20px;
  font-size: 0.875rem;
  font-weight: 600;
}
.region-tag {
  background: var(--coral-soft);
  color: #925031;
}
.edition-tag {
  font-size: 0.875rem;
  color: var(--muted);
}
.insight-card h2 {
  font-family: var(--heading);
  font-weight: 600;
  font-size: 2rem;
  letter-spacing: -0.045em;
  line-height: 1.13;
  margin: 0;
}
.insight-intro {
  color: var(--muted);
  line-height: 1.55;
  margin: 14px 0 21px;
}
.feature-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin: 0 0 24px;
}
.feature-tabs button {
  font: inherit;
  font-size: 0.875rem;
  border: 1px solid #d7e1f1;
  padding: 10px 11px;
  min-height: 42px;
  border-radius: 18px;
  color: var(--muted);
  background: #ffffffa6;
  cursor: pointer;
}
.feature-tabs button[aria-selected="true"] {
  background: var(--accent-soft);
  border-color: var(--accent);
  color: var(--accent);
}
.feature-tabs button:focus-visible,
.age-panel:focus-visible {
  outline: 3px solid #386ed5;
  outline-offset: 3px;
}
.age-panel {
  min-height: 212px;
  border-radius: 12px;
}
.age-panel h3 {
  font-family: var(--heading);
  font-size: 1.25rem;
  letter-spacing: -0.02em;
  margin: 0 0 22px;
}
.bar-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  font-size: 1rem;
  line-height: 1.5;
}
.bar-row strong {
  font-family: var(--heading);
  font-size: 1.45rem;
  color: var(--accent);
  white-space: nowrap;
}
.bar-track {
  height: 9px;
  border-radius: 10px;
  background: #e6ecf7;
  overflow: hidden;
  margin: 9px 0 20px;
}
.bar-track span {
  display: block;
  height: 100%;
  min-width: 0;
  border-radius: 10px;
  background: var(--accent);
  transition: width 0.4s ease;
}
.comparator-row {
  color: var(--muted);
}
.comparator-row strong {
  color: #6a7c9b;
}
.comparator-track span {
  background: #dca482;
}
.delta-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 9px;
  color: var(--muted);
  font-size: 0.875rem;
  margin: 22px 0 0;
}
.delta-badge {
  padding: 7px 10px;
  background: #fff0b8;
  border-radius: 12px;
  color: var(--accent);
  font-weight: 600;
}
.insight-method {
  border-top: 1px solid #dce4f1;
  padding-top: 18px;
  margin-top: 24px;
  color: var(--muted);
  font-size: 0.875rem;
  line-height: 1.6;
}
.insight-method summary {
  cursor: pointer;
  color: #253755;
}
.insight-method p {
  margin: 12px 0 0;
}
.population-note {
  font-size: 0.875rem;
  line-height: 1.55;
  color: var(--muted);
  margin: 22px 0 0;
}
.region-destination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  margin: 25px 0 8px;
}
.region-destination h3 {
  font-family: var(--heading);
  font-size: 2.1rem;
  font-weight: 600;
  letter-spacing: -0.045em;
  line-height: 1.1;
  color: var(--accent);
  margin: 0;
}
.region-destination svg {
  width: 80px;
  flex: none;
  transform: rotate(12deg);
  fill: none;
  stroke: #8caadd;
  stroke-width: 1.2;
}
.region-destination svg path:nth-of-type(1) {
  fill: #fff0b8;
  stroke: #dca482;
}
.region-destination svg path:nth-of-type(2) {
  fill: #ffe2ce;
}
.region-destination svg path:last-child {
  stroke: #45648b;
  stroke-width: 1.7;
  stroke-linecap: round;
}
.region-definition {
  margin: 0 0 24px;
  color: var(--muted);
  line-height: 1.5;
}
.region-metrics {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 12px;
  margin: 24px 0 0;
}
.region-metrics > div {
  background: #fff;
  padding: 18px 16px;
  border-radius: 20px;
  min-width: 0;
}
.region-metrics span {
  display: block;
  font-size: 0.875rem;
  line-height: 1.45;
  color: var(--muted);
}
.region-metrics strong {
  display: block;
  margin-top: 9px;
  font-family: var(--heading);
  font-size: 2.5rem;
  letter-spacing: -0.04em;
  font-weight: 600;
  color: var(--accent);
  line-height: 1.2;
}
.region-metrics .national-tile {
  background: #edf2fb;
}
.national-tile strong {
  color: #6a7c9b;
}
.region-metrics .bounded-value {
  font-size: 1.5rem;
  letter-spacing: -0.02em;
}
.coverage-note {
  font-size: 0.875rem;
  line-height: 1.6;
  color: var(--muted);
  margin: 22px 0 0;
}
.insight-unavailable {
  background: #f3f6fc;
  border: 1px dashed #d7e1f1;
  border-radius: 18px;
  padding: 22px;
  color: var(--muted);
  font-size: 1rem;
  line-height: 1.65;
}
.regional-unavailable {
  margin-top: 25px;
  min-height: 210px;
  display: flex;
  align-items: center;
}
@media (max-width: 1000px) {
  .insight-card {
    padding: 27px 24px;
  }
  .insight-card h2 {
    font-size: 1.85rem;
  }
  .region-destination h3 {
    font-size: 1.85rem;
  }
  .region-destination svg {
    width: 64px;
  }
}
@media (max-width: 740px) {
  .insights-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 20px;
    margin-bottom: 35px;
  }
  .insight-card {
    padding: 24px 22px;
    border-radius: 24px;
  }
  .age-panel {
    min-height: 0;
  }
  .regional-unavailable {
    min-height: 130px;
  }
}
</style>
