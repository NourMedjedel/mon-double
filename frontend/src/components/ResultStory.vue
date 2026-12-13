<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import type { Portrait, Card, AgeComparison } from "../types";
import { displayRate, extreme } from "../story";
import DoubleIllustration from "./DoubleIllustration.vue";
import DwellingChapter from "./DwellingChapter.vue";
import SharePortrait from "./SharePortrait.vue";
const props = defineProps<{
  active: boolean;
  portrait: Portrait;
  card: Card;
  age?: AgeComparison;
}>();
defineEmits<{ summary: []; edit: [] }>();
const chapters = [
  "Le portrait",
  "Le détail discret",
  "Le point commun",
  "Les générations",
  "Les régions",
  "La carte à garder",
];
const titles = [
  "Votre vie, en proportion.",
  "Ce qui se retrouve le moins.",
  "Ce qui revient le plus.",
  "Et les autres générations ?",
  "D’une région à l’autre.",
  "À vous de composer.",
];
const dwelling = ref(false);
function showDwelling(open: boolean) {
  dwelling.value = open;
  void focus();
}
const page = ref(0),
  title = ref<HTMLElement>(),
  featureIndex = ref(0),
  region = ref("");
const ranked = computed(() => extreme(props.age, page.value === 2));
const features = computed(() => props.age?.features ?? []);
const feature = computed(() => features.value[featureIndex.value]);
const map = computed(() => props.portrait.regional_map);
const available = computed(
  () => map.value?.regions.filter((r) => r.metric) ?? [],
);
const chosen = computed(() =>
  map.value?.regions.find(
    (r) => r.code === (region.value || available.value[0]?.code),
  ),
);
const year = computed(() => props.portrait.reference_year!);
async function focus() {
  await nextTick();
  title.value?.focus({ preventScroll: true });
  title.value?.closest(".story")?.scrollIntoView({ block: "start" });
}
function go(n: number) {
  dwelling.value = false;
  page.value = n;
  void focus();
}
onMounted(focus);
watch(
  () => props.active,
  (active) => {
    if (active) void focus();
  },
);
</script>
<template>
  <section
    class="story"
    :data-chapter="page"
    aria-label="Votre portrait en six chapitres"
  >
    <div class="story-meta">
      <span>MON DOUBLE <b>/</b> ÉDITION {{ year }}</span
      ><button class="story-link" @click="$emit('summary')">
        Vue analytique
      </button>
    </div>
    <div class="story-track" aria-hidden="true">
      <i v-for="(_, i) in chapters" :key="i" :class="{ lit: i <= page }"></i>
    </div>
    <article class="story-spread">
      <div class="story-body">
        <p class="story-kicker">
          <template v-if="dwelling"
            >Chapitre facultatif · Habiter en France</template
          ><template v-else
            >{{ String(page + 1).padStart(2, "0") }} / 06 &nbsp;·&nbsp;
            {{ chapters[page] }}</template
          >
        </p>
        <h1 tabindex="-1" ref="title">
          {{ dwelling ? "Votre logement." : titles[page] }}
        </h1>
        <DwellingChapter v-if="dwelling" />
        <template v-else-if="page === 0"
          ><p v-if="card.status === 'ready' && card.metric" class="story-stat">
            {{ displayRate(card.metric) }}
          </p>
          <p>
            {{
              card.metric
                ? "des " +
                  card.denominator_label.toLowerCase() +
                  " partagent " +
                  (card.criteria_used.length === 1
                    ? "votre tranche d’âge."
                    : "l’ensemble de ces réponses.")
                : card.message
            }}
          </p>
          <div class="story-chips">
            <span v-for="c in card.criteria_used" :key="c.id">{{
              c.label
            }}</span>
          </div>
          <button class="housing-link" @click="showDwelling(true)">
            Explorer « Votre logement » →
          </button>
          <button class="story-link" @click="$emit('edit')">
            Modifier mes réponses
          </button></template
        >
        <template v-else-if="page === 1 || page === 2"
          ><p>
            {{ age?.denominator_label }} · parmi vos caractéristiques publiées
          </p>
          <p v-if="ranked.rate" class="story-stat">
            {{ displayRate(ranked.rate) }}
          </p>
          <ul v-if="ranked.labels.length" class="story-labels">
            <li v-for="label in ranked.labels" :key="label">{{ label }}</li>
          </ul>
          <p>{{ ranked.note }}</p></template
        >
        <template v-else-if="page === 3"
          ><template v-if="features.length"
            ><label
              >Caractéristique
              <select v-model="featureIndex">
                <option
                  v-for="(f, i) in features"
                  :key="f.criterion.id"
                  :value="i"
                >
                  {{ f.criterion.label }}
                </option>
              </select></label
            >
            <div
              v-if="
                feature?.status === 'ready' &&
                feature.cohort_metric &&
                feature.comparator_metric
              "
              class="story-pair"
            >
              <p>
                <strong>{{ displayRate(feature.cohort_metric) }}</strong>{{
                  age?.age_label
                }}
              </p>
              <p>
                <strong>{{
                  displayRate(feature.comparator_metric)
                }}</strong>Tous âges confondus
              </p>
            </div>
            <p v-else>Comparaison indisponible pour cette réponse.</p>
            <p>
              {{ age?.population_label }}. Chaque taux porte sur la
              caractéristique choisie.
            </p></template
          >
          <p v-else>
            Vous avez choisi l’âge seul. Ajoutez une caractéristique pour
            comparer sa fréquence entre générations.
          </p></template
        >
        <template v-else-if="page === 4"
          ><p>
            {{
              map?.mode === "age_only"
                ? "Votre tranche d’âge"
                : card.status === "incomplete"
                  ? "Vos critères sélectionnés"
                  : "Votre profil complet"
            }}
            · {{ available.length }} régions avec un taux publié sur
            {{ map?.regions.length }}.
          </p>
          <label
            >Région
            <select v-model="region">
              <option value="">Première région publiée</option>
              <option v-for="r in map?.regions" :key="r.code" :value="r.code">
                {{ r.label }}
              </option>
            </select></label
          ><template v-if="chosen?.metric"
            ><p class="story-stat">{{ displayRate(chosen.metric) }}</p>
            <p>
              <b>{{ chosen.label }}</b> · {{ map?.denominator_label }}.
            </p></template
          >
          <p v-else>
            Estimation régionale indisponible. On ne peut pas en déduire la
            rareté du profil.
          </p>
          <button class="story-link" @click="$emit('summary')">
            Explorer la carte dans la vue analytique ↗
          </button></template
        >
        <SharePortrait v-else :card="card" :year="year" />
      </div>
      <aside v-if="page !== 5" class="story-art" aria-hidden="true">
        <DoubleIllustration :signal="String(page)" />
      </aside>
    </article>
    <div class="story-controls">
      <button
        :disabled="page === 0 && !dwelling"
        @click="dwelling ? showDwelling(false) : go(page - 1)"
      >
        ← Retour</button
      ><button v-if="page < 5" class="forward" @click="go(page + 1)">
        Suite <span aria-hidden="true">→</span></button
      ><button v-else class="forward" @click="go(0)">Revoir le récit</button>
    </div>
    <p class="story-source">
      INSEE · Recensement {{ year }} · France hors Mayotte · Estimations
      arrondies
    </p>
  </section>
</template>
<style scoped>
.housing-link {
  display: block;
  margin: 1rem 0 0.25rem;
  padding: 0.65rem 1rem;
  border: 1px solid #254bc8;
  border-radius: 2rem;
  color: #203e95;
  background: #fff0b8;
  font-weight: 650;
}
.story {
  --ink: #172740;
  --blue: #254bc8;
  --tone: #ffda69;
  background: #fffaee;
  color: var(--ink);
  border: 1px solid #d5ccba;
  border-radius: 26px;
  padding: clamp(18px, 4vw, 48px);
  width: 100%;
  scroll-margin: 12px;
}
.story[data-chapter="1"],
.story[data-chapter="4"] {
  --tone: #ffc3b1;
}
.story[data-chapter="2"],
.story[data-chapter="3"] {
  --tone: #cbd9ff;
}
.story-meta,
.story-controls {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.story-meta > span,
.story-kicker {
  font-weight: 750;
  font-size: 0.81rem;
  letter-spacing: 0.08em;
}
.story-meta button {
  white-space: nowrap;
}
.story-meta b {
  color: var(--blue);
}
.story-link {
  color: var(--blue);
  background: transparent;
  border: 0;
  text-decoration: underline;
  text-underline-offset: 4px;
  padding: 10px 0;
  font: inherit;
}
.story-track {
  display: flex;
  gap: 5px;
  margin: 12px 0 0;
}
.story-track i {
  height: 4px;
  flex: 1;
  background: #dedacb;
  border-radius: 2px;
}
.story-track .lit {
  background: var(--blue);
}
.story-spread {
  display: grid;
  grid-template-columns: 1.55fr 1fr;
  gap: 4%;
  align-items: center;
  padding: clamp(25px, 4vw, 55px) 0;
}
.story[data-chapter="5"] .story-spread {
  display: block;
}
.story-body {
  min-width: 0;
}
.story .story-body h1 {
  color: var(--ink);
  font: 730 clamp(2.6rem, 6vw, 5.5rem)/0.97 var(--heading);
  letter-spacing: -0.055em;
  max-width: 16ch;
  margin: 0.2em 0 0.36em;
}
.story-body > p {
  max-width: 56ch;
  line-height: 1.45;
}
.story-body .story-stat {
  font: 740 clamp(3.4rem, 8vw, 7.2rem)/1.07 var(--heading);
  letter-spacing: -0.065em;
  color: var(--blue);
  margin: 0.1em 0;
}
.story-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin: 12px 0 0;
}
.story-chips span {
  background: #efe8d8;
  padding: 4px 10px;
  border-radius: 18px;
  font-size: 0.88rem;
}
.story-art {
  background: var(--tone);
  border-radius: 49% 49% 18% 44%;
  transform: rotate(3deg);
  overflow: hidden;
}
.story-art :deep(.double-art) {
  display: block;
  width: 100%;
  max-width: none;
  margin: 0;
  transform: rotate(-3deg);
}
.story-art :deep(.art-label),
.story-art :deep(.scene-hint) {
  display: none;
}
.story-art :deep(svg > ellipse:first-child) {
  fill: transparent;
}
.story-controls {
  border-top: 1px solid #d5ccba;
  padding-top: 12px;
}
.story-controls button {
  border: 0;
  border-radius: 40px;
  padding: 12px 20px;
  background: #eee7d7;
  color: var(--ink);
  font-weight: 700;
}
.story-controls button:disabled {
  opacity: 0.55;
}
.story-controls .forward {
  background: var(--blue);
  color: white;
}
.story-source {
  font-size: 0.8rem;
  margin-top: 12px;
  color: #4d5663;
}
.story-labels {
  padding-left: 1.3em;
  font-weight: 700;
  margin: 0.5em 0;
}
.story-pair {
  display: flex;
  flex-wrap: wrap;
  gap: 25px;
  margin: 1.2em 0;
}
.story-pair strong {
  display: block;
  color: var(--blue);
  font: 700 2.5rem var(--heading);
}
.story select {
  font: inherit;
  color: var(--ink);
  border: 1px solid #999080;
  border-radius: 8px;
  max-width: 100%;
  padding: 8px;
  background: white;
}
.story-body > label {
  display: block;
  margin: 12px 0;
}
@media (max-width: 680px) {
  .story-spread {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 14px;
  }
  .story-art {
    width: 100px;
    align-self: flex-end;
    margin-top: -5px;
  }
  .story .story-body h1 {
    font-size: clamp(2.5rem, 9vw, 4rem);
  }
  .story-meta > span {
    font-size: 0.71rem;
  }
  .story-link {
    font-size: 0.9rem;
  }
  .story {
    border-radius: 18px;
  }
}
</style>
