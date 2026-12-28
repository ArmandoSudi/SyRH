<script setup lang="ts">
import { computed } from 'vue'

/** Quantities compared by length, each written beside its bar: one hue, no legend needed. */
const props = defineProps<{
  parts: { nom: string; nombre: number }[]
  /** What the shares are of. */
  total: number
  label: string
}>()

const plus = computed(() => Math.max(1, ...props.parts.map((p) => p.nombre)))
const part = (nombre: number) => Math.round((nombre / props.total) * 100)
</script>

<template>
  <ul class="barres" :aria-label="label">
    <li v-for="p in parts" :key="p.nom">
      <span class="nom">{{ p.nom }}</span>
      <span class="chiffre sy-num">
        <strong>{{ p.nombre }}</strong> <span class="sy-muted">{{ part(p.nombre) }} %</span>
      </span>
      <span class="piste" aria-hidden="true">
        <span class="barre" :style="{ width: `${(p.nombre / plus) * 100}%` }" />
      </span>
    </li>
  </ul>
</template>

<style scoped>
.barres {
  display: grid;
  gap: var(--sy-space-3);
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--sy-space-1) var(--sy-space-3);
  font-size: 0.88rem;
}

.nom {
  min-width: 0;
  overflow-wrap: anywhere;
}

.chiffre {
  white-space: nowrap;
}

.piste {
  grid-column: 1 / -1;
  height: 0.5rem;
}

.barre {
  display: block;
  height: 100%;
  min-width: 2px;
  border-radius: 0 4px 4px 0;
  background: var(--sy-violet);
}
</style>
