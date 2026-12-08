<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { fetchJoursFeries, type JourFerie } from '@/features/referentiels/api/referentiels'
import { normalise } from '@/features/referentiels/components/tree'
import ActionsLigne from '@/features/referentiels/components/edition/ActionsLigne.vue'
import EditionDialog from '@/features/referentiels/components/edition/EditionDialog.vue'
import { useEdition } from '@/features/referentiels/components/edition/useEdition'
import { useReferentielsStore } from '@/features/referentiels/stores/referentiels'
import { formatDate, localDate } from '@/shared/utils/dates'

/**
 * The « Jours fériés » tab (annual leave D1): the public holidays open at a date, in calendar
 * order, those of every year and those of one year only; leave days skip them (D3).
 */
const store = useReferentielsStore()
const state = store.feries

const feries = ref<JourFerie[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

let latest = 0

async function load() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const rows = await fetchJoursFeries({ date: localDate(state.date) })
    if (call !== latest) return // a newer request superseded this one
    feries.value = rows
  } catch (e) {
    if (call !== latest) return
    error.value = e instanceof Error ? e.message : String(e)
    feries.value = []
  } finally {
    if (call === latest) loading.value = false
  }
}

const visible = computed(() => {
  const texte = normalise(state.texte.trim())
  if (!texte) return feries.value
  return feries.value.filter((f) => normalise(`${f.nom} ${f.mois_libelle}`).includes(texte))
})

const quand = (f: JourFerie) => `${f.jour} ${f.mois_libelle}`

const filtering = computed(() => state.texte.trim() !== '')

watch(
  () => state.date,
  () => void load(),
)
onMounted(load)

// Editors add, correct, replace and close rows here (reference data screens D10 to D13).
const {
  edition,
  droits,
  visible: dialogue,
  mode,
  ligne,
  initial,
  ouvrir,
  enregistre,
} = useEdition('jours-feries', load)
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les jours fériés">
    <label class="field">
      <span class="sy-muted">Jours fériés au</span>
      <DatePicker
        v-model="state.date"
        :manual-input="false"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        aria-label="Jours fériés au"
        data-test="feries-date"
      />
    </label>
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="state.texte"
        placeholder="Nom ou mois"
        aria-label="Rechercher un jour férié"
        data-test="feries-search"
      />
    </IconField>
    <Button
      v-if="droits.ajouter"
      label="Ajouter"
      icon="pi pi-plus"
      class="ajouter"
      data-test="feries-ajouter"
      @click="ouvrir('ajouter')"
    />
  </div>

  <Message v-if="error" severity="error" :closable="false" data-test="feries-error">
    Les jours fériés n'ont pas pu être chargés : {{ error }}
  </Message>

  <DataTable :value="visible" :loading="loading" data-key="id" class="feries" data-test="feries">
    <template #empty>
      <p class="sy-muted empty">
        {{
          filtering
            ? 'Aucun jour férié ne correspond à cette recherche.'
            : 'Aucun jour férié à cette date.'
        }}
      </p>
    </template>
    <Column header="Date">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ quand(data) }}</span>
      </template>
    </Column>
    <Column header="Nom" field="nom" />
    <Column header="Année">
      <template #body="{ data }">
        <span v-if="data.annee" class="sy-num">{{ data.annee }}</span>
        <span v-else class="sy-muted">Chaque année</span>
      </template>
    </Column>
    <Column header="Ouverture">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ formatDate(data.date_ouverture) }}</span>
      </template>
    </Column>
    <Column header="Fermeture">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ formatDate(data.date_fermeture) }}</span>
      </template>
    </Column>
    <Column v-if="droits.modifier" class="actions-col">
      <template #body="{ data }">
        <ActionsLigne
          :ferme="data.date_fermeture !== null"
          :peut-modifier="droits.modifier"
          :peut-remplacer="droits.remplacer"
          :libelle="data.nom"
          @action="(m) => ouvrir(m, data)"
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
.ajouter {
  margin-left: auto;
}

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

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  font-size: 0.85rem;
}

.search {
  min-width: 16rem;
}

.search :deep(input) {
  width: 100%;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.feries :deep(.p-datatable-table-container) {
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
  .field,
  .search {
    flex: 1 1 100%;
    min-width: 0;
  }
}
</style>
