<script setup lang="ts">
import { computed, ref } from 'vue'

import { nomMois } from '@/shared/utils/dates'

/** A figure month by month. The month pointed at, or the last one, is written above; a screen
 * reader gets them all as a table. */
export interface Mois {
  /** « 2026-12 » */
  mois: string
  /** Null: nothing to measure that month. */
  valeur: number | null
}
const props = defineProps<{ mois: Mois[]; label: string; ecrire: (valeur: number) => string }>()

const plus = computed(() => Math.max(0, ...props.mois.map((m) => m.valeur ?? 0)) || 1)
const pointe = ref<number | null>(null)
const lu = computed(() => props.mois[pointe.value ?? props.mois.length - 1])
const texte = (m: Mois) => (m.valeur === null ? 'Sans donnée' : props.ecrire(m.valeur))
const initiale = (m: Mois) => nomMois(m.mois).slice(0, 1).toUpperCase()
</script>

<template>
  <div>
    <p v-if="lu" class="lu" aria-hidden="true">
      <strong class="sy-num">{{ texte(lu) }}</strong>
      <span class="sy-muted">{{ nomMois(lu.mois) }}</span>
    </p>
    <div class="colonnes" aria-hidden="true" @mouseleave="pointe = null">
      <div
        v-for="(m, rang) in mois"
        :key="m.mois"
        class="mois"
        :class="{ pointe: rang === pointe }"
        data-test="colonne-mois"
        @mouseenter="pointe = rang"
        @click="pointe = rang"
      >
        <span class="piste">
          <span class="colonne" :style="{ height: `${((m.valeur ?? 0) / plus) * 100}%` }" />
        </span>
        <span class="initiale">{{ initiale(m) }}</span>
      </div>
    </div>
    <table class="lecteur">
      <caption>
        {{
          label
        }}
      </caption>
      <tbody>
        <tr v-for="m in mois" :key="m.mois">
          <th scope="row">{{ nomMois(m.mois) }}</th>
          <td>{{ texte(m) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.lu {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--sy-space-1) var(--sy-space-2);
  margin: 0 0 var(--sy-space-3);
}

.lu strong {
  font-size: 1.4rem;
}

.colonnes {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  height: 8rem;
}

.mois {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--sy-space-1);
  min-width: 0;
}

.piste {
  display: flex;
  flex: 1;
  align-items: flex-end;
  width: calc(100% - 2px);
  max-width: 1.5rem;
  min-height: 0;
  border-bottom: 1px solid var(--sy-border);
}

.colonne {
  width: 100%;
  border-radius: 4px 4px 0 0;
  background: var(--sy-violet);
}

.colonnes:hover .mois:not(.pointe) .colonne {
  opacity: 0.45;
}

.initiale {
  color: var(--sy-muted);
  font-size: 0.75rem;
}

.lecteur {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
</style>
