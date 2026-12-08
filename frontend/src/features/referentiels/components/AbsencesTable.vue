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
import Tag from 'primevue/tag'

import {
  fetchTypesAbsence,
  type EffetPaie,
  type TypeAbsence,
} from '@/features/referentiels/api/referentiels'
import { filterByCodeAndName } from '@/features/referentiels/components/lists'
import ActionsLigne from '@/features/referentiels/components/edition/ActionsLigne.vue'
import EditionDialog from '@/features/referentiels/components/edition/EditionDialog.vue'
import { useEdition } from '@/features/referentiels/components/edition/useEdition'
import { useReferentielsStore } from '@/features/referentiels/stores/referentiels'
import { formatDate, localDate } from '@/shared/utils/dates'

// Absence types (absence types D1 to D11): the kinds of absence and leave with their effect on
// pay and the rules their entries follow from phase 5.2. The reference editors change them.
const store = useReferentielsStore()
const state = store.absences

const types = ref<TypeAbsence[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

let latest = 0

async function load() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const rows = await fetchTypesAbsence({ date: localDate(state.date) })
    if (call !== latest) return
    types.value = rows
  } catch (e) {
    if (call !== latest) return
    error.value = e instanceof Error ? e.message : String(e)
    types.value = []
  } finally {
    if (call === latest) loading.value = false
  }
}

const visible = computed(() => filterByCodeAndName(types.value, state.texte))
const filtering = computed(() => state.texte.trim() !== '')

watch(
  () => state.date,
  () => void load(),
)
onMounted(load)

const SEVERITES: Record<EffetPaie, string> = {
  remuneree: 'success',
  transport_retenu: 'warn',
  retenue_salaire: 'warn',
  non_remuneree: 'danger',
}

// What the database defaults to (D2, D6): a new type is paid and validated until said otherwise.
const NOUVEAU = { nature: 'ordinaire', effet_paie: 'remuneree', avec_validation: true }

function duree(row: TypeAbsence): string {
  return row.duree_max === null ? '—' : `${row.duree_max} ${row.unite_duree}`
}

const {
  edition,
  droits,
  visible: dialogue,
  mode,
  ligne,
  initial,
  ouvrir,
  enregistre,
} = useEdition('types-absence', load)
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les types d'absence">
    <label class="field">
      <span class="sy-muted">Types d'absence au</span>
      <DatePicker
        v-model="state.date"
        :manual-input="false"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        aria-label="Types d'absence au"
        data-test="absences-date"
      />
    </label>
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="state.texte"
        placeholder="Code ou nom"
        aria-label="Rechercher un type d'absence"
        data-test="absences-search"
      />
    </IconField>
    <Button
      v-if="droits.ajouter"
      label="Ajouter"
      icon="pi pi-plus"
      class="ajouter"
      data-test="absences-ajouter"
      @click="ouvrir('ajouter', null, NOUVEAU)"
    />
  </div>

  <Message v-if="error" severity="error" :closable="false" data-test="absences-error">
    Les types d'absence n'ont pas pu être chargés : {{ error }}
  </Message>

  <DataTable
    :value="visible"
    :loading="loading"
    data-key="id"
    class="absences"
    data-test="absences"
  >
    <template #empty>
      <p class="sy-muted empty">
        {{
          filtering
            ? 'Aucun type ne correspond à cette recherche.'
            : "Aucun type d'absence à cette date."
        }}
      </p>
    </template>
    <Column header="Code">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ data.code }}</span>
      </template>
    </Column>
    <Column header="Nom">
      <template #body="{ data }">
        <span class="nom">
          {{ data.nom }}
          <Tag
            v-if="data.nature !== 'ordinaire'"
            :value="`Nature : ${data.nature_libelle.toLowerCase()}`"
            severity="info"
            data-test="absences-nature"
          />
          <Tag v-if="data.compte_conge" value="Compte sur le congé" severity="info" />
          <Tag
            v-if="data.compte_absenteisme"
            value="Absentéisme"
            severity="warn"
            data-test="absences-absenteisme"
          />
          <Tag v-if="!data.avec_validation" value="Sans validation" severity="secondary" />
        </span>
      </template>
    </Column>
    <Column header="Effet sur la paie">
      <template #body="{ data }">
        <Tag
          :value="data.effet_paie_libelle"
          :severity="SEVERITES[data.effet_paie as EffetPaie]"
          data-test="absences-effet"
        />
      </template>
    </Column>
    <Column header="Pièce exigée">
      <template #body="{ data }">{{ data.type_document_libelle ?? '—' }}</template>
    </Column>
    <Column header="Durée maximale">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ duree(data) }}</span>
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
          :libelle="data.code"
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

.nom {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.absences :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.nowrap {
  white-space: nowrap;
}
</style>
