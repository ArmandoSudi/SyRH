<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'

import {
  fetchMajorationsHeures,
  type MajorationHeures,
} from '@/features/referentiels/api/referentiels'
import { TRANCHES } from '@/features/referentiels/components/tranches'
import ActionsLigne from '@/features/referentiels/components/edition/ActionsLigne.vue'
import EditionDialog from '@/features/referentiels/components/edition/EditionDialog.vue'
import { useEdition } from '@/features/referentiels/components/edition/useEdition'
import { useReferentielsStore } from '@/features/referentiels/stores/referentiels'
import { formatDate, localDate } from '@/shared/utils/dates'

/**
 * The « Heures supplémentaires » tab (overtime D3): the rate of each band at a date, with
 * "Non renseigné" when it has none. Pay applies the rates in Milestone 6.
 */
const store = useReferentielsStore()
const state = store.majorations

const rows = ref<MajorationHeures[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

let latest = 0

async function load() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const result = await fetchMajorationsHeures({ date: localDate(state.date) })
    if (call !== latest) return // a newer request superseded this one
    rows.value = result
  } catch (e) {
    if (call !== latest) return
    error.value = e instanceof Error ? e.message : String(e)
    rows.value = []
  } finally {
    if (call === latest) loading.value = false
  }
}

// Nothing to list when the values could not be loaded: "Non renseigné" would mislead.
const lignes = computed(() =>
  error.value
    ? []
    : TRANCHES.map((t) => ({
        ...t,
        majoration: rows.value.find((row) => row.tranche === t.tranche) ?? null,
      })),
)

watch(
  () => state.date,
  () => void load(),
)
onMounted(load)

// Editors correct, replace and close rates, and add one for a band with none at the
// date (reference data screens D10 to D13).
const {
  edition,
  droits,
  visible: dialogue,
  mode,
  ligne,
  initial,
  ouvrir,
  enregistre,
} = useEdition('majorations-heures', load)
</script>

<template>
  <div class="toolbar" role="search" aria-label="Choisir la date des majorations">
    <label class="field">
      <span class="sy-muted">Majorations au</span>
      <DatePicker
        v-model="state.date"
        :manual-input="false"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        aria-label="Majorations au"
        data-test="majorations-date"
      />
    </label>
  </div>

  <p class="sy-muted aide">
    Le pourcentage ajouté au taux horaire. Les heures sont classées par tranche même sans majoration
    ; les heures de la nuit et le plafond mensuel sont dans « Paramètres ».
  </p>

  <Message v-if="error" severity="error" :closable="false" data-test="majorations-error">
    Les majorations n'ont pas pu être chargées : {{ error }}
  </Message>

  <DataTable
    :value="lignes"
    :loading="loading"
    data-key="tranche"
    class="majorations"
    data-test="majorations"
  >
    <template #empty>
      <p class="sy-muted empty">Aucune majoration à afficher.</p>
    </template>
    <Column header="Tranche" field="libelle" />
    <Column header="Heures concernées" field="quand" />
    <Column header="Majoration">
      <template #body="{ data }">
        <span :class="data.majoration ? 'sy-num nowrap' : 'sy-muted'">
          {{ data.majoration ? `${data.majoration.taux} %` : 'Non renseigné' }}
        </span>
      </template>
    </Column>
    <Column header="Ouverture">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{
          data.majoration ? formatDate(data.majoration.date_ouverture) : ''
        }}</span>
      </template>
    </Column>
    <Column header="Fermeture">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{
          data.majoration ? formatDate(data.majoration.date_fermeture) : ''
        }}</span>
      </template>
    </Column>
    <Column v-if="droits.modifier || droits.ajouter" class="actions-col">
      <template #body="{ data }">
        <ActionsLigne
          v-if="data.majoration"
          :ferme="data.majoration.date_fermeture !== null"
          :peut-modifier="droits.modifier"
          :peut-remplacer="droits.remplacer"
          :libelle="data.libelle"
          @action="(m) => ouvrir(m, data.majoration)"
        />
        <Button
          v-else-if="droits.ajouter"
          icon="pi pi-plus"
          text
          rounded
          size="small"
          :aria-label="`Ajouter une majoration pour ${data.libelle}`"
          :data-test="`ajouter-${data.tranche}`"
          @click="ouvrir('ajouter', null, { tranche: data.tranche })"
        />
      </template>
    </Column>
  </DataTable>

  <EditionDialog
    v-model:visible="dialogue"
    :edition="edition"
    :mode="mode"
    :ligne="ligne"
    :initial="initial"
    @enregistre="enregistre"
  />
</template>

<style scoped>
.actions-col {
  width: 3rem;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-4);
}

.aide {
  margin: 0 0 var(--sy-space-4);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  font-size: 0.85rem;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.majorations :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.nowrap {
  white-space: nowrap;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

@media (max-width: 640px) {
  .field {
    flex: 1 1 100%;
    min-width: 0;
  }
}
</style>
