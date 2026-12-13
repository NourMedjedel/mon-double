<script setup lang="ts">
import { ref } from "vue";
import data from "../data/public-dwelling.json";
import { metricPresentation } from "../presentation";
const labels = {
  house: "Maison",
  flat: "Appartement",
  other: "Autre logement ordinaire",
};
const selected = ref("");
const options = Object.entries(labels).flatMap(([key, label]) => {
  const rate = (data.rates as Record<string, (number | string)[]>)[key];
  if (!rate) return [];
  const [value, operator] = rate;
  if (typeof value !== "number") throw Error("Invalid dwelling percentage");
  if (operator !== "eq" && operator !== "lt" && operator !== "gt")
    throw Error("Invalid dwelling rate");
  const text = metricPresentation({
    value,
    operator,
    unit: "percent",
    rounding: "one_decimal_half_up",
  });
  return [
    {
      key,
      label,
      value,
      operator,
      rate: [text.bound, text.number, "%"].filter(Boolean).join(" "),
    },
  ];
});
</script>
<template>
  <div class="dwelling">
    <p>
      En {{ data.source_year }}, dans quel type de logement vivaient les adultes
      en France hors Mayotte ?
    </p>
    <template v-if="options.length"
      ><fieldset>
        <legend>Sélectionnez votre type de logement pour le repérer.</legend>
        <label
          v-for="o in options"
          :key="o.key"
          :class="{ picked: selected === o.key }"
        >
          <input
            type="radio"
            name="dwelling"
            :value="o.key"
            v-model="selected"
          />
          <span class="name">{{ o.label }}</span><strong>{{ o.rate }}</strong>
          <span v-if="o.operator === 'eq'" class="track" aria-hidden="true"
            ><i :style="{ width: o.value + '%' }"></i
          ></span>
        </label>
      </fieldset>
      <p class="note">
        Population comparée : tous les adultes en logement ordinaire. Chaque
        personne compte dans la répartition, y compris lorsqu’elle partage son
        logement. Les arrondis peuvent donner un total différent de 100 %.
      </p>
      <details>
        <summary>Quels sont les autres logements ?</summary>
        <p>
          Logement-foyer, chambre d’hôtel, habitation de fortune ou pièce
          indépendante ayant sa propre entrée.
        </p>
      </details>
    </template>
    <p v-else>Cette répartition est indisponible pour cette édition.</p>
  </div>
</template>
<style scoped>
.dwelling {
  max-width: 38rem;
}
.dwelling fieldset {
  margin: 1rem 0;
  padding: 0;
  border: 0;
}
.dwelling legend,
.note,
details {
  font-size: 0.92rem;
}
.dwelling legend {
  margin-bottom: 0.55rem;
}
.dwelling label {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 0.45rem 0.65rem;
  background: white;
  border: 1px solid #d5ccba;
  border-radius: 12px;
  padding: 0.7rem 1rem;
  margin: 0.4rem 0;
  cursor: pointer;
}
.dwelling label.picked {
  border-color: #254bc8;
  background: #edf2ff;
}
.dwelling input {
  accent-color: #254bc8;
}
.track {
  height: 5px;
  border-radius: 4px;
  background: #e2e7f2;
  grid-column: 2/4;
}
.track i {
  display: block;
  height: 100%;
  border-radius: 4px;
  background: #254bc8;
}
.dwelling strong {
  color: #254bc8;
}
.dwelling details {
  margin: 0.75rem 0;
}
.dwelling summary {
  cursor: pointer;
}
</style>
