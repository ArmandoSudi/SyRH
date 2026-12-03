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
  fetchTypesDistinction,
  fetchTypesSanction,
  type PeriodeOptions,
  type TypeDistinction,
  type TypeSanction,
} from '@/features/referentiels/api/referentiels'
import { filterByCodeAndName } from '@/features/referentiels/components/lists'
import ActionsLigne from '@/features/referentiels/components/edition/ActionsLigne.vue'
import EditionDialog from '@/features/referentiels/components/edition/EditionDialog.vue'
import { useEdition } from '@/features/referentiels/components/edition/useEdition'
import { useReferentielsStore } from '@/features/referentiels/stores/referentiels'
import { formatDate, localDate } from '@/shared/utils/dates'

// Sanction and distinction types (sanctions and distinctions D1, D2): both lists share the
// tab's date and filter, each has its editors and dialog.
const store = useReferentielsStore()
const state = store.sanctions

/** One list of the tab: its rows, loading and error, loaded on its own. */
function liste<T>(fetch: (options: PeriodeOptions) => Promise<T[]>) {
  const rows = ref<T[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  let latest = 0

  async function load() {
    const call = ++latest
    loading.value = true
    error.value = null
    try {
      const result = await fetch({ date: localDate(state.date) })
      if (call !== latest) return
      rows.value = result
    } catch (e) {
      if (call !== latest) return
      error.value = e instanceof Error ? e.message : String(e)
      rows.value = []
    } finally {
      if (call === latest) loading.value = false
    }
  }

  return { rows, loading, error, load }
}

const {
  rows: sanctionsRows,
  loading: sanctionsLoading,
  error: sanctionsError,
  load: loadSanctions,
} = liste<TypeSanction>(fetchTypesSanction)
const {
  rows: distinctionsRows,
  loading: distinctionsLoading,
  error: distinctionsError,
  load: loadDistinctions,
} = liste<TypeDistinction>(fetchTypesDistinction)

const sanctionsVisibles = computed(() => filterByCodeAndName(sanctionsRows.value, state.texte))
const distinctionsVisibles = computed(() =>
  filterByCodeAndName(distinctionsRows.value, state.texte),
)
const filtering = computed(() => state.texte.trim() !== '')

function load() {
  void loadSanctions()
  void loadDistinctions()
}

watch(() => state.date, load)
onMounted(load)

const sanctions = useEdition('types-sanction', loadSanctions)
const distinctions = useEdition('types-distinction', loadDistinctions)
const {
  droits: droitsSanctions,
  visible: dialogueSanctions,
  mode: modeSanctions,
  ligne: ligneSanctions,
  ouvrir: ouvrirSanctions,
} = sanctions
const {
  droits: droitsDistinctions,
  visible: dialogueDistinctions,
  mode: modeDistinctions,
  ligne: ligneDistinctions,
  ouvrir: ouvrirDistinctions,
} = distinctions
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les sanctions et les distinctions">
    <label class="field">
      <span class="sy-muted">Au</span>
      <DatePicker
        v-model="state.date"
        :manual-input="false"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        aria-label="Sanctions et distinctions au"
        data-test="sanctions-date"
      />
    </label>
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="state.texte"
        placeholder="Code, nom ou pièce"
        aria-label="Rechercher une sanction ou une distinction"
        data-test="sanctions-search"
      />
    </IconField>
  </div>

  <div class="section">
    <h3 class="section-title">Types de sanction</h3>
    <Button
      v-if="droitsSanctions.ajouter"
      label="Ajouter"
      icon="pi pi-plus"
      size="small"
      data-test="types-sanction-ajouter"
      @click="ouvrirSanctions('ajouter')"
    />
  </div>
  <Message
    v-if="sanctionsError"
    severity="error"
    :closable="false"
    data-test="types-sanction-error"
  >
    Les types de sanction n'ont pas pu être chargés : {{ sanctionsError }}
  </Message>
  <DataTable
    :value="sanctionsVisibles"
    :loading="sanctionsLoading"
    data-key="id"
    class="liste"
    data-test="types-sanction"
  >
    <template #empty>
      <p class="sy-muted empty">
        {{
          filtering
            ? 'Aucun type ne correspond à cette recherche.'
            : 'Aucun type de sanction à cette date.'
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
          <Tag v-if="data.retenue" value="Retenue" severity="warn" />
          <Tag v-if="data.datee" value="Avec période" severity="secondary" />
        </span>
      </template>
    </Column>
    <Column header="Pièce exigée" field="type_document_libelle" />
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
    <Column v-if="droitsSanctions.modifier" class="actions-col">
      <template #body="{ data }">
        <ActionsLigne
          :ferme="data.date_fermeture !== null"
          :peut-modifier="droitsSanctions.modifier"
          :peut-remplacer="droitsSanctions.remplacer"
          :libelle="data.code"
          @action="(m) => ouvrirSanctions(m, data)"
        />
      </template>
    </Column>
  </DataTable>

  <div class="section">
    <h3 class="section-title">Types de distinction</h3>
    <Button
      v-if="droitsDistinctions.ajouter"
      label="Ajouter"
      icon="pi pi-plus"
      size="small"
      data-test="types-distinction-ajouter"
      @click="ouvrirDistinctions('ajouter')"
    />
  </div>
  <Message
    v-if="distinctionsError"
    severity="error"
    :closable="false"
    data-test="types-distinction-error"
  >
    Les types de distinction n'ont pas pu être chargés : {{ distinctionsError }}
  </Message>
  <DataTable
    :value="distinctionsVisibles"
    :loading="distinctionsLoading"
    data-key="id"
    class="liste"
    data-test="types-distinction"
  >
    <template #empty>
      <p class="sy-muted empty">
        {{
          filtering
            ? 'Aucun type ne correspond à cette recherche.'
            : 'Aucun type de distinction à cette date.'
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
          <Tag v-if="data.montant" value="Avec montant" severity="info" />
        </span>
      </template>
    </Column>
    <Column header="Pièce exigée" field="type_document_libelle" />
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
    <Column v-if="droitsDistinctions.modifier" class="actions-col">
      <template #body="{ data }">
        <ActionsLigne
          :ferme="data.date_fermeture !== null"
          :peut-modifier="droitsDistinctions.modifier"
          :peut-remplacer="droitsDistinctions.remplacer"
          :libelle="data.code"
          @action="(m) => ouvrirDistinctions(m, data)"
        />
      </template>
    </Column>
  </DataTable>

  <EditionDialog
    v-model:visible="dialogueSanctions"
    :edition="sanctions.edition"
    :mode="modeSanctions"
    :ligne="ligneSanctions"
    @enregistre="sanctions.enregistre"
  />
  <EditionDialog
    v-model:visible="dialogueDistinctions"
    :edition="distinctions.edition"
    :mode="modeDistinctions"
    :ligne="ligneDistinctions"
    @enregistre="distinctions.enregistre"
  />
</template>

<style scoped>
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

.section {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-2);
  margin: var(--sy-space-4) 0 var(--sy-space-2);
}

.section .section-title {
  margin: 0;
}

.actions-col {
  width: 3rem;
}

.section-title {
  margin: var(--sy-space-4) 0 var(--sy-space-2);
  font-size: 1rem;
  font-weight: 600;
}

.nom {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

/* Narrow screens: each table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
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
