<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'

import {
  BASES,
  MODES_CALCUL,
  NATURES,
  ORGANISMES,
  ROLES,
  fetchRubriques,
  libelleDe,
  type RubriquePaie,
} from '@/features/paie/api/rubriques'
import ActionsLigne from '@/features/referentiels/components/edition/ActionsLigne.vue'
import EditionDialog from '@/features/referentiels/components/edition/EditionDialog.vue'
import { useEdition } from '@/features/referentiels/components/edition/useEdition'
import { normalise } from '@/features/referentiels/components/tree'
import { formatDate, localDate } from '@/shared/utils/dates'

// The pay items open on a date, in payslip order (pay items D7, D10). Rémunération and its
// chef add, correct, replace and close them; the Direction RH reads them (D11).
const filtres = reactive({ date: new Date(), texte: '', nature: null as string | null })

const rubriques = ref<RubriquePaie[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

let latest = 0

async function load() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const rows = await fetchRubriques({
      date: localDate(filtres.date),
      nature: filtres.nature ?? undefined,
    })
    if (call !== latest) return // a newer request superseded this one
    rubriques.value = rows
  } catch (e) {
    if (call !== latest) return
    error.value = e instanceof Error ? e.message : String(e)
    rubriques.value = []
  } finally {
    if (call === latest) loading.value = false
  }
}

const visible = computed(() => {
  const texte = normalise(filtres.texte.trim())
  if (!texte) return rubriques.value
  return rubriques.value.filter((r) =>
    normalise(`${r.code} ${r.libelle} ${r.libelle_en}`).includes(texte),
  )
})

const filtering = computed(() => filtres.texte.trim() !== '' || filtres.nature !== null)

/** How the item is computed, then what SyRH computes or the base of the rate (D4). */
function calcul(r: RubriquePaie): string {
  return libelleDe(MODES_CALCUL, r.mode_calcul)
}

function precision(r: RubriquePaie): string {
  if (r.role) return libelleDe(ROLES, r.role)
  if (r.base) return `Base : ${libelleDe(BASES, r.base).toLowerCase()}`
  return ''
}

watch(
  () => [filtres.date, filtres.nature],
  () => void load(),
)
onMounted(load)

const {
  edition,
  droits,
  visible: dialogue,
  mode,
  ligne,
  initial,
  ouvrir,
  enregistre,
} = useEdition('rubriques-paie', load)
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les rubriques">
    <label class="field">
      <span class="sy-muted">Rubriques au</span>
      <DatePicker
        v-model="filtres.date"
        :manual-input="false"
        date-format="dd/mm/yy"
        show-icon
        icon-display="input"
        aria-label="Rubriques au"
        data-test="rubriques-date"
      />
    </label>
    <label class="field">
      <span class="sy-muted">Nature</span>
      <Select
        v-model="filtres.nature"
        :options="NATURES"
        option-label="label"
        option-value="value"
        show-clear
        placeholder="Toutes"
        aria-label="Nature"
        data-test="rubriques-nature"
      />
    </label>
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="filtres.texte"
        placeholder="Code ou libellé"
        aria-label="Rechercher une rubrique"
        data-test="rubriques-search"
      />
    </IconField>
    <Button
      v-if="droits.ajouter"
      label="Ajouter"
      icon="pi pi-plus"
      class="ajouter"
      data-test="rubriques-ajouter"
      @click="ouvrir('ajouter')"
    />
  </div>

  <Message v-if="error" severity="error" :closable="false" data-test="rubriques-error">
    Les rubriques n'ont pas pu être chargées : {{ error }}
  </Message>

  <DataTable
    :value="visible"
    :loading="loading"
    data-key="id"
    class="rubriques"
    data-test="rubriques"
  >
    <template #empty>
      <p class="sy-muted empty">
        {{
          filtering
            ? 'Aucune rubrique ne correspond à ces filtres.'
            : 'Aucune rubrique à cette date.'
        }}
      </p>
    </template>
    <Column header="Code">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ data.code }}</span>
      </template>
    </Column>
    <Column header="Libellé">
      <template #body="{ data }">
        <div>{{ data.libelle }}</div>
        <div class="sy-muted en" lang="en">{{ data.libelle_en }}</div>
      </template>
    </Column>
    <Column header="Nature">
      <template #body="{ data }">
        <span class="nowrap">{{ libelleDe(NATURES, data.nature) }}</span>
      </template>
    </Column>
    <Column header="Calcul">
      <template #body="{ data }">
        <div class="nowrap" data-test="calcul">{{ calcul(data) }}</div>
        <div v-if="precision(data)" class="sy-muted petit" data-test="precision">
          {{ precision(data) }}
        </div>
        <div v-if="data.organisme" class="sy-muted petit" data-test="organisme">
          Déclarée à : {{ libelleDe(ORGANISMES, data.organisme) }}
        </div>
      </template>
    </Column>
    <Column header="Assiettes">
      <template #body="{ data }">
        <span class="tags" data-test="assiettes">
          <Tag v-if="data.imposable" value="Imposable" severity="info" />
          <Tag v-if="data.cotisable" value="Cotisable" severity="secondary" />
        </span>
      </template>
    </Column>
    <Column header="Ordre">
      <template #body="{ data }">
        <span class="sy-num">{{ data.ordre }}</span>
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

.rubriques :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.en,
.petit {
  font-size: 0.85rem;
}

.tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: var(--sy-space-1);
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
