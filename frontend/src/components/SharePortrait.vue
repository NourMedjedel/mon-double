<script setup lang="ts">
import { computed, ref, watch, onMounted } from "vue";
import type { Card } from "../types";
import { displayRate } from "../story";
const props = defineProps<{ card: Card; year: number }>();
const formats = { Portrait: 1350, Carré: 1080, Story: 1920 };
const format = ref<keyof typeof formats>("Portrait");
const selected = ref<string[]>([]);
const canvas = ref<HTMLCanvasElement>();
const failure = ref("");
const picked = computed(() =>
  props.card.criteria_used.filter((c) => selected.value.includes(c.id)),
);
const complete = computed(
  () =>
    picked.value.length === props.card.criteria_used.length &&
    props.card.status === "ready" &&
    !!props.card.metric,
);
const caption = computed(() =>
  complete.value
    ? displayRate(props.card.metric!) +
      " des " +
      props.card.denominator_label.toLowerCase() +
      " réunissent ces critères."
    : "Mon portrait en quelques repères.",
);
function draw() {
  const el = canvas.value;
  if (!el) return;
  const ctx = el.getContext("2d");
  if (!ctx) return;
  const h = formats[format.value];
  el.width = 1080;
  el.height = h;
  ctx.fillStyle = "#fff6df";
  ctx.fillRect(0, 0, 1080, h);
  const line = (
    s: string,
    x: number,
    y: number,
    size: number,
    color = "#172740",
    heading = false,
  ) => {
    ctx.fillStyle = color;
    ctx.font =
      (heading ? "700 " : "500 ") +
      size +
      'px "' +
      (heading ? "Bricolage Grotesque Variable" : "DM Sans Variable") +
      '"';
    ctx.fillText(s, x, y, 935);
  };
  line("mon double.", 64, 108, 68, "#244bc6", true);
  const face = (x: number, y: number, color: string, ink: string) => {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.roundRect(x, y, 115, 130, 54);
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 7;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(x + 36, y + 42);
    ctx.lineTo(x + 36, y + 50);
    ctx.moveTo(x + 79, y + 42);
    ctx.lineTo(x + 79, y + 50);
    ctx.moveTo(x + 39, y + 72);
    ctx.quadraticCurveTo(x + 57, y + 94, x + 77, y + 72);
    ctx.stroke();
  };
  face(770, 45, "#244bc6", "white");
  face(865, 75, "#ffce48", "#172740");
  line("Mon portrait", 64, h * 0.28, 109, "#172740", true);
  line("statistique.", 64, h * 0.28 + 100, 109, "#244bc6", true);
  let y = h * 0.28 + 176;
  for (const criterion of picked.value) {
    line(criterion.label, 72, y, 40);
    y += 52;
  }
  if (complete.value) {
    line(
      displayRate(props.card.metric!) + " réunissent ces critères",
      72,
      y + 12,
      44,
      "#244bc6",
      true,
    );
    line(props.card.denominator_label, 72, y + 60, 36);
  }
  ctx.fillStyle = "#172740";
  ctx.fillRect(0, h - 137, 1080, 137);
  line(
    "INSEE · Recensement " + props.year + " · France hors Mayotte",
    64,
    h - 78,
    33,
    "white",
  );
  line(
    "Adultes en logement ordinaire · Estimations arrondies",
    64,
    h - 33,
    29,
    "white",
  );
}
onMounted(async () => {
  draw();
  await document.fonts.ready;
  draw();
});
watch([format, selected], draw, { deep: true, flush: "post" });
function download() {
  failure.value = "";
  draw();
  canvas.value?.toBlob((blob) => {
    if (!blob) {
      failure.value = "Impossible de créer l’image. Réessayez.";
      return;
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "mon-double-" + format.value.toLowerCase() + ".png";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }, "image/png");
}
</script>
<template>
  <div class="share-layout">
    <div>
      <fieldset>
        <legend>Réponses à afficher</legend>
        <label v-for="c in card.criteria_used" :key="c.id"
          ><input type="checkbox" v-model="selected" :value="c.id" />
          {{ c.label }}</label
        >
      </fieldset>
      <p class="hint">
        Le taux du profil apparaît si tous ses critères sont visibles et son
        estimation publiée.
      </p>
      <label
        >Format
        <select v-model="format">
          <option v-for="(_, name) in formats" :key="name">{{ name }}</option>
        </select></label
      ><button class="primary-button" @click="download">
        Télécharger le PNG
      </button>
      <p v-if="failure" role="alert">{{ failure }}</p>
    </div>
    <canvas
      ref="canvas"
      role="img"
      :aria-label="
        [
          caption,
          ...picked.map((c) => c.label),
          'INSEE ' + year + ', France hors Mayotte',
        ].join(' · ')
      "
    ></canvas>
  </div>
</template>
<style scoped>
.share-layout {
  display: grid;
  grid-template-columns: 1fr minmax(100px, 0.65fr);
  gap: 1.5rem;
  align-items: start;
}
.share-layout fieldset {
  margin: 0;
  padding: 0;
  border: 0;
}
.share-layout legend {
  font-weight: 750;
  margin-bottom: 0.5rem;
}
.share-layout label {
  display: block;
  padding: 0.27rem 0;
}
.share-layout canvas {
  width: 100%;
  height: auto;
  border-radius: 12px;
  border: 1px solid #9a8f7a;
}
.share-layout select {
  font: inherit;
  padding: 0.45rem;
}
.share-layout button {
  margin-top: 1rem;
}
.hint {
  margin: 0.65rem 0;
  font-size: 0.9rem;
}
@media (max-width: 600px) {
  .share-layout {
    grid-template-columns: 1fr;
  }
  .share-layout canvas {
    width: 180px;
  }
}
</style>
