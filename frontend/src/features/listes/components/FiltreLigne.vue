<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'

import {
  fetchValeurs,
  OPERATEURS,
  type Filtre,
  type Quand,
  type Source,
} from '@/features/listes/api/listes'
import { localDate, parseDate } from '@/shared/utils/dates'

/** One filter: a column, how it is compared, with what (list builder D5). */
const props = defineProps<{ source: Source; quand: Quand }>()
const filtre = defineModel<Filtre>({ required: true })
const emit = defineEmits<{ retirer: [] }>()

const colonne = computed(() => props.source.colonnes.find((c) => c.cle === filtre.value.colonne))
const nature = computed(() => colonne.value?.nature ?? 'texte')
const operateurs = computed(() => OPERATEURS[nature.value])
const sansValeur = computed(() => ['vide', 'rempli'].includes(filtre.value.operateur))

function choisir(cle: string) {
  const choisie = props.source.colonnes.find((c) => c.cle === cle)
  if (!choisie) return
  filtre.value = {
    colonne: cle,
    operateur: OPERATEURS[choisie.nature][0]!.value,
    valeur: { texte: '', choix: [], date: [null, null], nombre: [null, null] }[choisie.nature],
  }
}

const bornes = computed(() =>
  Array.isArray(filtre.value.valeur) ? filtre.value.valeur : [null, null],
)
function borner(rang: 0 | 1, valeur: string | number | null) {
  const lues = [bornes.value[0] ?? null, bornes.value[1] ?? null]
  lues[rang] = valeur
  filtre.value = { ...filtre.value, valeur: lues }
}
const borneDate = (rang: 0 | 1) => parseDate(bornes.value[rang] as string | null)
const borneNombre = (rang: 0 | 1) => {
  const lue = bornes.value[rang]
  return lue === null || lue === undefined ? null : Number(lue)
}

const valeurs = ref<{ value: string; label: string }[]>([])
const erreur = ref(false)
watch(
  () => [props.source.cle, filtre.value.colonne, nature.value, props.quand] as const,
  async ([source, cle, genre, quand]) => {
    if (genre !== 'choix' || !cle) return
    erreur.value = false
    try {
      const lues = await fetchValeurs(source, cle, quand)
      if (cle !== filtre.value.colonne) return
      // What was chosen stays, even if no row has it on that day.
      const choisies = Array.isArray(filtre.value.valeur) ? (filtre.value.valeur as string[]) : []
      valeurs.value = [...new Set([...lues, ...choisies])].map((value) => ({
        value,
        label: value || 'Non renseigné',
      }))
    } catch {
      erreur.value = true
    }
  },
  { immediate: true, deep: true },
)
</script>

<template>
  <div class="filtre-ligne" role="group" aria-label="Filtre" data-test="filtre">
    <Select
      :model-value="filtre.colonne || null"
      :options="source.colonnes"
      option-label="libelle"
      option-value="cle"
      filter
      placeholder="Colonne"
      aria-label="Colonne du filtre"
      class="part"
      data-test="filtre-colonne"
      @update:model-value="choisir"
    />
    <template v-if="colonne">
      <Select
        v-model="filtre.operateur"
        :options="operateurs"
        option-label="label"
        option-value="value"
        aria-label="Comparaison"
        class="operateur"
        data-test="filtre-operateur"
      />
      <template v-if="!sansValeur">
        <InputText
          v-if="nature === 'texte'"
          :model-value="String(filtre.valeur ?? '')"
          maxlength="200"
          aria-label="Texte cherché"
          class="part"
          data-test="filtre-texte"
          @update:model-value="filtre = { ...filtre, valeur: $event ?? '' }"
        />
        <MultiSelect
          v-else-if="nature === 'choix'"
          :model-value="filtre.valeur"
          :options="valeurs"
          option-label="label"
          option-value="value"
          filter
          :max-selected-labels="2"
          selected-items-label="{0} choix"
          :placeholder="erreur ? 'Choix indisponibles' : 'Choisir'"
          aria-label="Valeurs"
          class="part"
          data-test="filtre-valeurs"
          @update:model-value="filtre = { ...filtre, valeur: $event ?? [] }"
        />
        <span v-else class="bornes">
          <template v-for="rang in [0, 1] as const" :key="rang">
            <span v-if="rang">et</span>
            <DatePicker
              v-if="nature === 'date'"
              :model-value="borneDate(rang)"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              :input-props="{ 'aria-label': rang ? 'Au plus tard' : 'Au plus tôt' }"
              @update:model-value="borner(rang, $event ? localDate($event as Date) : null)"
            />
            <InputNumber
              v-else
              :model-value="borneNombre(rang)"
              :max-fraction-digits="2"
              :aria-label="rang ? 'Au plus' : 'Au moins'"
              :input-style="{ width: '6rem' }"
              @update:model-value="borner(rang, $event ?? null)"
            />
          </template>
        </span>
      </template>
    </template>
    <Button
      icon="pi pi-times"
      severity="secondary"
      text
      rounded
      aria-label="Retirer ce filtre"
      data-test="filtre-retirer"
      @click="emit('retirer')"
    />
  </div>
</template>

<style scoped>
.filtre-ligne,
.bornes {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.part {
  flex: 0 1 16rem;
  min-width: 0;
}

.operateur {
  flex: 0 1 9rem;
}

.bornes :deep(.p-datepicker) {
  width: 10rem;
}

@media (max-width: 640px) {
  .part {
    flex: 1 1 100%;
  }
}
</style>
