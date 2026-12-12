<script setup lang="ts">
import { computed, ref, watch } from "vue";
import geography from "../data/france-map.json";
import type { Metric, RegionalMap } from "../types";
import { metricPresentation } from "../presentation";

const props = defineProps<{ full: RegionalMap; age: RegionalMap }>();
const view = ref<"full" | "age">("full");
const ownRegion = ref("");
const selected = ref("");
const current = computed(() => (view.value === "age" ? props.age : props.full));
const regions = computed(() =>
  geography.regions.map((shape) => ({
    ...shape,
    metric: current.value.regions.find((r) => r.code === shape.code)?.metric,
  })),
);
const displayed = computed(() => regions.value.filter((r) => r.metric));
const active = computed(() =>
  regions.value.find((r) => r.code === selected.value),
);
const own = computed(() =>
  regions.value.find((r) => r.code === ownRegion.value),
);
const largest = computed(() =>
  Math.max(1, ...displayed.value.map((r) => r.metric!.value)),
);
const bars = computed(() =>
  [...displayed.value].sort((a, b) => b.metric!.value - a.metric!.value),
);
const radius = (m?: Metric) =>
  m ? 8 + Math.sqrt(m.value / largest.value) * 20 : 4;
const rate = (m?: Metric) => {
  if (!m) return "Non affiché";
  const formatted = metricPresentation(m);
  return `${formatted.bound ? formatted.bound + " " : ""}${formatted.number} %`;
};
watch(current, () => {
  selected.value = "";
});
</script>

<template>
  <section class="map-card" aria-labelledby="map-title">
    <div class="map-header">
      <div>
        <p class="map-eyebrow">DES POINTS COMMUNS, UN PEU PARTOUT</p>
        <h2 id="map-title">Un air de famille sur la carte.</h2>
      </div>
      <div class="map-switch" role="group" aria-label="Critères de la carte">
        <button
          type="button"
          :aria-pressed="view === 'full'"
          @click="view = 'full'"
        >
          {{ full.mode === "age_only" ? "Mon âge" : "Mes réponses" }}
        </button>
        <button
          v-if="full.mode !== 'age_only'"
          type="button"
          :aria-pressed="view === 'age'"
          @click="view = 'age'"
        >
          Même âge seulement
        </button>
      </div>
    </div>
    <p class="map-intro">
      {{
        current.mode === "age_only"
          ? "Des personnes dans votre tranche d’âge, sans les autres critères."
          : "Vos réponses ensemble. Les points indiquent la fréquence de ce profil dans chaque région."
      }}
      Un point représente une région, jamais la position d’une personne.
    </p>
    <div class="map-criteria">
      <span v-for="criterion in current.criteria_used" :key="criterion.id">{{
        criterion.label
      }}</span>
    </div>
    <div class="map-layout">
      <div class="map-canvas">
        <svg
          viewBox="0 0 600 640"
          role="group"
          aria-label="Carte des régions françaises, hors Mayotte"
        >
          <defs>
            <pattern
              id="map-dots"
              width="17"
              height="17"
              patternUnits="userSpaceOnUse"
            >
              <circle cx="1" cy="1" r=".8" fill="#d5deef" />
            </pattern>
          </defs>
          <rect x="0" y="0" width="600" height="640" fill="url(#map-dots)" />
          <rect
            v-for="index in 4"
            :key="`inset-${index}`"
            :x="28 + (index - 1) * 116"
            y="502"
            width="108"
            height="101"
            rx="12"
            fill="#f1f5fd"
            stroke="#d7e1f1"
            stroke-dasharray="3 4"
          />
          <g v-for="region in regions" :key="region.code">
            <path
              :d="region.path"
              :class="[
                'region-shape',
                { 'region-active': selected === region.code },
              ]"
            />
          </g>
          <text x="28" y="493" class="inset-label">
            OUTRE-MER · ENCADRÉS À ÉCHELLES DISTINCTES
          </text>
          <g
            v-for="region in regions"
            :key="`point-${region.code}`"
            role="button"
            tabindex="0"
            :aria-label="`${region.label} : ${rate(region.metric)}`"
            :aria-pressed="selected === region.code"
            class="map-point"
            @click="selected = region.code"
            @keydown.enter.space.prevent="selected = region.code"
            @mouseenter="selected = region.code"
            @focus="selected = region.code"
          >
            <title>{{ region.label }} : {{ rate(region.metric) }}</title>
            <circle
              :cx="region.x"
              :cy="region.y"
              :r="Math.max(24, radius(region.metric) + 4)"
              fill="transparent"
            />
            <circle
              :cx="region.x"
              :cy="region.y"
              :r="radius(region.metric)"
              :class="region.metric ? 'stat-bubble' : 'unavailable-point'"
            />
            <circle
              v-if="region.metric"
              :cx="region.x - 3"
              :cy="region.y - 4"
              r="2"
              fill="white"
              opacity=".8"
            />
            <text
              v-if="region.overseas"
              :x="region.x"
              y="615"
              text-anchor="middle"
              class="inset-name"
            >
              {{ region.label }}
            </text>
          </g>
          <g
            v-if="own"
            :transform="`translate(${own.x + 23},${own.y - 23})`"
            aria-hidden="true"
            class="own-marker"
          >
            <path d="M-23 23L0 0" class="marker-connector" />
            <circle r="24" class="own-halo" />
            <circle r="17" fill="#f5d774" stroke="#253755" stroke-width="2" />
            <path
              d="M-5-4v3m10-3v3M-6 5q6 6 12 0"
              stroke="#253755"
              fill="none"
              stroke-width="2"
              stroke-linecap="round"
            />
          </g>
        </svg>
        <div class="map-legend">
          <span><i class="blue-dot"></i>Fréquence du profil</span
          ><span><i class="yellow-dot"></i>Votre repère</span
          ><span><i class="grey-dot"></i>Taux non affiché</span>
        </div>
      </div>
      <aside class="map-panel" aria-label="Lire les résultats régionaux">
        <label class="own-label" for="own-region"
          >Et vous, votre coin ? <span>facultatif</span></label
        >
        <div class="region-select-wrap">
          <select id="own-region" v-model="ownRegion">
            <option value="">Ajouter mon repère</option>
            <option
              v-for="region in regions"
              :key="region.code"
              :value="region.code"
            >
              {{ region.label }}
            </option></select
          ><svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="m4 6 4 4 4-4" />
          </svg>
        </div>
        <p class="own-note">
          {{
            own
              ? "Votre repère est placé au centre de la région choisie, pas à votre adresse."
              : "Un repère de région uniquement. Aucune géolocalisation, aucune position enregistrée."
          }}
        </p>
        <div v-if="active" class="region-readout" aria-live="polite">
          <span>{{ active.label }}</span><strong>{{
            rate(active.metric)
          }}</strong>
          <p>
            {{
              active.metric
                ? "des adultes de la population comparée dans cette région."
                : "Le catalogue ne publie pas de taux pour ce profil ici. Cela ne veut pas dire qu’il n’y existe pas."
            }}
          </p>
        </div>
        <div v-else class="map-instruction">
          <span class="mini-map-dot" aria-hidden="true"></span>
          <p>Touchez un point<br /><strong>pour explorer la région.</strong></p>
        </div>
        <h3>
          {{ displayed.length }} régions affichées
          <span>/ {{ regions.length }}</span>
        </h3>
        <p v-if="!displayed.length" class="empty-map">
          Ce profil complet n’a pas de résultat régional publiable. Vous pouvez
          explorer l’âge seul avec le bouton au-dessus.
        </p>
        <div v-else class="regional-bars">
          <button
            v-for="region in bars"
            :key="region.code"
            type="button"
            @click="selected = region.code"
          >
            <span>{{ region.label }}</span><strong>{{
              rate(region.metric)
            }}</strong
            ><i aria-hidden="true"
              ><b
                :style="{ width: `${(region.metric!.value / largest) * 100}%` }"
              ></b
            ></i>
          </button>
        </div>
      </aside>
    </div>
    <details class="map-method">
      <summary>Lire la carte et ses limites</summary>
      <p>
        {{ current.denominator_label }}. Taille des bulles : fréquence arrondie
        du profil, pas nombre de personnes. Les centres des régions sont des
        repères graphiques. Les encadrés d’outre-mer sont déplacés et ne
        partagent pas l’échelle de la métropole. Les régions sans taux restent
        sans estimation ; elles ne sont pas classées. Source :
        <a
          href="https://www.insee.fr/fr/statistiques/9004831"
          target="_blank"
          rel="noopener noreferrer"
          >INSEE, RP2023</a
        >.
        <a :href="geography.source" target="_blank" rel="noopener noreferrer">{{
          geography.attribution
        }}</a>
      </p>
    </details>
  </section>
</template>

<style scoped>
.map-card {
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 30px;
  padding: 34px;
  margin-bottom: 28px;
  min-width: 0;
}
.map-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
}
.map-eyebrow {
  font-size: 0.875rem;
  letter-spacing: 0.08em;
  color: var(--accent);
  margin: 0 0 12px;
}
.map-card h2 {
  font-family: var(--heading);
  font-size: 2.2rem;
  line-height: 1.1;
  letter-spacing: -0.04em;
  margin: 0;
}
.map-intro {
  max-width: 780px;
  color: var(--muted);
  line-height: 1.65;
  margin: 20px 0 16px;
}
.map-switch {
  display: flex;
  flex: none;
  padding: 5px;
  border-radius: 20px;
  background: #edf2fc;
  gap: 4px;
}
.map-switch button {
  font: inherit;
  font-size: 0.875rem;
  border: 0;
  border-radius: 16px;
  background: transparent;
  color: var(--muted);
  padding: 11px 15px;
  cursor: pointer;
}
.map-switch button[aria-pressed="true"] {
  background: #fff;
  color: var(--accent);
  box-shadow: 0 2px 6px #25375510;
}
.map-criteria {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}
.map-criteria span {
  font-size: 0.875rem;
  border-radius: 20px;
  padding: 6px 11px;
  background: #f3f6fc;
  color: var(--muted);
}
.map-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 0.8fr);
  gap: 35px;
  margin-top: 25px;
}
.map-canvas {
  min-width: 0;
  background: #f9fbff;
  border-radius: 24px;
  padding: 12px;
}
.map-canvas > svg {
  display: block;
  width: 100%;
  height: auto;
}
.region-shape {
  fill: #e8eef9;
  stroke: #fff;
  stroke-width: 2;
}
.region-active {
  fill: #d6e3fc;
}
.map-point {
  cursor: pointer;
  outline: none;
}
.stat-bubble {
  fill: #4276db;
  fill-opacity: 0.82;
  stroke: #fff;
  stroke-width: 2;
  transition: r 0.25s ease;
}
.unavailable-point {
  fill: #bcc9dd;
  stroke: #fff;
  stroke-width: 1.5;
}
.map-point:focus .stat-bubble,
.map-point:focus .unavailable-point {
  stroke: #253755;
  stroke-width: 4;
}
.inset-label {
  font-size: 11px;
  letter-spacing: 1.1px;
  fill: var(--muted);
}
.inset-name {
  font-size: 13px;
  fill: var(--ink);
}
.own-halo {
  fill: #f5d77433;
  animation: pin-breathe 3s ease-in-out infinite;
  transform-origin: center;
  transform-box: fill-box;
}
.own-marker {
  pointer-events: none;
}
.marker-connector {
  stroke: #253755;
  stroke-width: 1.5;
  stroke-dasharray: 3 3;
}
.map-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  padding: 10px;
  font-size: 0.875rem;
  color: var(--muted);
}
.map-legend span {
  display: flex;
  align-items: center;
  gap: 7px;
}
.map-legend i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}
.blue-dot {
  background: #4276db;
}
.yellow-dot {
  background: #f5d774;
  border: 1px solid #253755;
}
.grey-dot {
  background: #bcc9dd;
}
.map-panel {
  min-width: 0;
  padding: 10px 0;
}
.own-label {
  display: block;
  font-weight: 600;
  margin-bottom: 10px;
}
.own-label span {
  font-size: 0.875rem;
  font-weight: 400;
  color: var(--muted);
  margin-left: 7px;
}
.region-select-wrap {
  position: relative;
}
.region-select-wrap select {
  width: 100%;
  appearance: none;
  font: inherit;
  font-size: 1rem;
  border: 1px solid #cbd9ee;
  border-radius: 15px;
  background: #fff;
  padding: 13px 40px 13px 15px;
  color: var(--ink);
  cursor: pointer;
}
.region-select-wrap > svg {
  position: absolute;
  right: 15px;
  top: 17px;
  width: 16px;
  height: 16px;
  fill: none;
  stroke: var(--ink);
  stroke-width: 1.5;
  pointer-events: none;
}
.own-note {
  font-size: 0.875rem;
  color: var(--muted);
  line-height: 1.55;
}
.region-readout {
  border-radius: 22px;
  background: #eaf1ff;
  padding: 22px;
  margin-top: 24px;
  min-height: 148px;
}
.region-readout > span {
  display: block;
  font-weight: 600;
}
.region-readout strong {
  font-family: var(--heading);
  font-size: 2.7rem;
  color: var(--accent);
  letter-spacing: -0.04em;
  display: block;
  margin: 10px 0;
}
.region-readout p {
  font-size: 0.875rem;
  line-height: 1.6;
  color: var(--muted);
  margin: 0;
}
.map-instruction {
  display: flex;
  align-items: center;
  gap: 18px;
  border: 1px dashed #cbd9ee;
  border-radius: 22px;
  min-height: 148px;
  padding: 22px;
  margin-top: 24px;
  color: var(--muted);
  line-height: 1.6;
}
.mini-map-dot {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #4276db;
  box-shadow: 0 0 0 8px #e4edff;
  flex: none;
}
.map-instruction p {
  margin: 0;
}
.map-card h3 {
  font-size: 1rem;
  margin: 26px 0 14px;
}
.map-card h3 span {
  color: var(--muted);
  font-weight: 400;
}
.regional-bars {
  max-height: 270px;
  overflow: auto;
  padding-right: 10px;
  scrollbar-width: thin;
}
.regional-bars button {
  display: grid;
  grid-template-columns: 1fr auto;
  width: 100%;
  border: 0;
  background: transparent;
  text-align: left;
  font: inherit;
  font-size: 0.875rem;
  color: var(--ink);
  padding: 9px 0 11px;
  gap: 8px;
  cursor: pointer;
}
.regional-bars strong {
  color: var(--accent);
  white-space: nowrap;
}
.regional-bars i {
  grid-column: 1/-1;
  background: #e8eef9;
  height: 5px;
  border-radius: 5px;
  overflow: hidden;
}
.regional-bars b {
  display: block;
  height: 100%;
  background: #7297e3;
  border-radius: 5px;
}
.empty-map {
  font-size: 0.875rem;
  line-height: 1.7;
  color: var(--muted);
}
.map-method {
  border-top: 1px solid var(--line);
  padding-top: 20px;
  margin-top: 24px;
  font-size: 0.875rem;
  line-height: 1.7;
  color: var(--muted);
}
.map-method summary {
  cursor: pointer;
  color: var(--ink);
}
.map-method a {
  color: var(--accent);
}
button:focus-visible,
select:focus-visible {
  outline: 3px solid var(--accent);
  outline-offset: 3px;
}
@keyframes pin-breathe {
  50% {
    transform: scale(1.13);
    opacity: 0.5;
  }
}
@media (max-width: 1000px) {
  .map-header {
    align-items: flex-start;
    flex-direction: column;
  }
  .map-layout {
    gap: 20px;
  }
}
@media (max-width: 740px) {
  .map-card {
    padding: 24px 20px;
    border-radius: 24px;
  }
  .map-card h2 {
    font-size: 1.9rem;
  }
  .map-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .map-switch {
    flex-wrap: wrap;
  }
  .map-switch button {
    font-size: 0.875rem;
    padding: 10px;
  }
  .map-canvas {
    padding: 4px;
  }
  .map-panel {
    padding: 0;
  }
  .regional-bars {
    max-height: 200px;
  }
  .map-header {
    gap: 18px;
  }
}
</style>
