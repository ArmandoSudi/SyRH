<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable, { type DataTablePageEvent } from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import SelectButton from 'primevue/selectbutton'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'

import {
  STATUTS_ABSENCE,
  fetchAbsences,
  formatDuree,
  type AbsenceListe,
  type FiltresAbsences,
  type StatutAbsence,
} from '@/features/agents/api/absences'
import EnFormationListe from '@/features/agents/components/EnFormation.vue'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { fetchEnFormation, type EnFormation } from '@/features/formation/api/sessions'
import {
  fetchTypesAbsence,
  fetchUnites,
  type TypeAbsence,
} from '@/features/referentiels/api/referentiels'
import { statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate, localDate } from '@/shared/utils/dates'

/**
 * The « Absences » page (absences D17): every absence, newest first, filtered by agent,
 * type, service, period and status, 25 a page; a row opens the agent's fiche at its
 * absences. Read by every agent reader; absences are entered on the fiche.
 */
const TAILLE = 25

const filtres = ref<FiltresAbsences>({ page: 1 })
const texte = ref('')
const du = ref<Date | null>(null)
const au = ref<Date | null>(null)
const rows = ref<AbsenceListe[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const types = ref<TypeAbsence[]>([])
const unites = ref<NoeudUnite[]>([])

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchAbsences({ ...filtres.value, taille: TAILLE })
    if (call !== latest) return
    rows.value = data.results
    total.value = data.count
  } catch (e) {
    if (call !== latest) return
    rows.value = []
    total.value = 0
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    if (call === latest) loading.value = false
  }
}

// The agents in training, a plus: without it the absences still show.
const enFormation = ref<EnFormation[]>([])
const vue = ref<'absences' | 'formation'>('absences')
const vues = computed(() => [
  { value: 'absences', label: 'Absences' },
  { value: 'formation', label: `En formation (${enFormation.value.length})` },
])

onMounted(async () => {
  void charger()
  fetchEnFormation()
    .then((lues) => (enFormation.value = lues))
    .catch(() => {})
  const [t, u] = await Promise.allSettled([fetchTypesAbsence({ toutes: true }), fetchUnites()])
  types.value = t.status === 'fulfilled' ? t.value : []
  unites.value = u.status === 'fulfilled' ? arbreUnites(u.value) : []
})

function appliquer(changes: Partial<FiltresAbsences>) {
  filtres.value = { ...filtres.value, ...changes, page: changes.page ?? 1 }
}
watch(filtres, () => void charger(), { deep: true })

let timer: ReturnType<typeof setTimeout> | undefined
watch(texte, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => appliquer({ q: value.trim() || undefined }), 300)
})
watch(du, (value) => appliquer({ du: value ? localDate(value) : undefined }))
watch(au, (value) => appliquer({ au: value ? localDate(value) : undefined }))

/** One entry per code: a type replaced at a date keeps its code (the filter reads it). */
const typeOptions = computed(() => {
  const parCode = new Map<string, TypeAbsence>()
  for (const t of types.value) {
    const vu = parCode.get(t.code)
    if (!vu || vu.date_ouverture < t.date_ouverture) parCode.set(t.code, t)
  }
  return [...parCode.values()].sort((a, b) => a.nom.localeCompare(b.nom, 'fr'))
})

const uniteSelection = computed({
  get: () => (filtres.value.unite ? { [String(filtres.value.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : undefined
    appliquer({ unite: key ? Number(key) : undefined })
  },
})

const filtre = computed(
  () =>
    !!(
      filtres.value.q ||
      filtres.value.type ||
      filtres.value.unite ||
      filtres.value.du ||
      filtres.value.au ||
      filtres.value.statut
    ),
)
const compte = computed(() =>
  total.value === 1 ? '1 absence' : `${total.value.toLocaleString('fr-FR')} absences`,
)

function effacer() {
  texte.value = ''
  du.value = null
  au.value = null
  filtres.value = { page: 1 }
}

function page(event: DataTablePageEvent) {
  if (total.value === 0) return
  appliquer({ page: event.page + 1 })
}

function lien(row: AbsenceListe) {
  return { name: 'agents-fiche', params: { id: String(row.agent) }, hash: '#absences' }
}

function severity(statut: StatutAbsence): string {
  return statut === 'annulee' ? 'secondary' : statutOperationSeverity(statut)
}
</script>

<template>
  <div class="page">
    <SelectButton
      v-if="enFormation.length"
      v-model="vue"
      :options="vues"
      option-label="label"
      option-value="value"
      :allow-empty="false"
      aria-label="Présentation"
      data-test="absences-vue"
    />
    <EnFormationListe v-if="vue === 'formation'" :agents="enFormation" />
    <template v-else>
      <div class="toolbar" role="search" aria-label="Filtrer les absences">
        <IconField class="search">
          <InputIcon class="pi pi-search" />
          <InputText
            v-model="texte"
            placeholder="Matricule ou nom"
            aria-label="Matricule ou nom"
            data-test="absences-q"
          />
        </IconField>
        <Select
          :model-value="filtres.type ?? null"
          :options="typeOptions"
          option-label="nom"
          option-value="id"
          placeholder="Type"
          aria-label="Type d'absence"
          show-clear
          class="filtre"
          data-test="absences-type"
          @update:model-value="(v: number | null) => appliquer({ type: v ?? undefined })"
        />
        <TreeSelect
          v-model="uniteSelection"
          :options="unites"
          selection-mode="single"
          placeholder="Service"
          aria-label="Service"
          show-clear
          filter
          class="filtre"
          data-test="absences-unite"
        />
        <DatePicker
          v-model="du"
          date-format="dd/mm/yy"
          placeholder="Du"
          aria-label="Du"
          show-icon
          icon-display="input"
          show-button-bar
          class="date"
          data-test="absences-du"
        />
        <DatePicker
          v-model="au"
          date-format="dd/mm/yy"
          placeholder="Au"
          aria-label="Au"
          show-icon
          icon-display="input"
          show-button-bar
          :min-date="du ?? undefined"
          class="date"
          data-test="absences-au"
        />
        <Select
          :model-value="filtres.statut ?? null"
          :options="STATUTS_ABSENCE"
          option-label="label"
          option-value="value"
          placeholder="Statut"
          aria-label="Statut"
          show-clear
          class="filtre"
          data-test="absences-statut"
          @update:model-value="(v: StatutAbsence | null) => appliquer({ statut: v ?? undefined })"
        />
        <Button
          v-if="filtre"
          label="Effacer les filtres"
          icon="pi pi-filter-slash"
          severity="secondary"
          text
          data-test="absences-effacer"
          @click="effacer"
        />
      </div>

      <p class="sy-muted resume" data-test="absences-compte">
        {{ compte }}. Les absences se saisissent sur la fiche de l'agent.
      </p>

      <Message v-if="error" severity="error" :closable="false" data-test="absences-error">
        Les absences n'ont pas pu être chargées : {{ error }}
      </Message>

      <DataTable
        :value="rows"
        :loading="loading"
        data-key="id"
        lazy
        paginator
        :rows="TAILLE"
        :total-records="total"
        :first="((filtres.page ?? 1) - 1) * TAILLE"
        class="absences"
        data-test="absences"
        @page="page"
      >
        <template #empty>
          <p class="sy-muted empty">
            {{ filtre ? 'Aucune absence ne correspond à ces filtres.' : 'Aucune absence.' }}
          </p>
        </template>
        <Column header="Agent">
          <template #body="{ data }">
            <RouterLink :to="lien(data)" class="lien" data-test="absences-agent">
              <span class="sy-num">{{ data.matricule }}</span> {{ data.agent_nom }}
            </RouterLink>
            <span v-if="data.unite_nom" class="sy-muted bloc">{{ data.unite_nom }}</span>
          </template>
        </Column>
        <Column header="Type">
          <template #body="{ data }">{{ data.type_nom }}</template>
        </Column>
        <Column header="Période">
          <template #body="{ data }">
            <span class="sy-num nowrap">
              {{ formatDate(data.date_debut) }} → {{ formatDate(data.fin_effective) }}
            </span>
            <span v-if="data.date_fin_reelle" class="sy-muted bloc">
              prévue au {{ formatDate(data.date_fin) }}
            </span>
          </template>
        </Column>
        <Column header="Durée">
          <template #body="{ data }">
            <span class="sy-num nowrap">{{ formatDuree(data.duree) }}</span>
          </template>
        </Column>
        <Column header="Statut">
          <template #body="{ data }">
            <Tag
              :value="data.statut_libelle"
              :severity="severity(data.statut)"
              data-test="absences-statut-tag"
            />
          </template>
        </Column>
      </DataTable>
    </template>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
}

.search {
  flex: 1 1 14rem;
  max-width: 22rem;
}

.search :deep(input) {
  width: 100%;
}

.filtre {
  min-width: 10rem;
  max-width: 16rem;
}

.date {
  width: 10rem;
}

.resume {
  margin: 0;
}

.lien {
  color: inherit;
  font-weight: 600;
  text-decoration: none;
}

.lien:hover {
  text-decoration: underline;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.nowrap {
  white-space: nowrap;
}

.empty {
  margin: 0;
}

@media (max-width: 640px) {
  .search,
  .filtre,
  .date {
    max-width: none;
    width: 100%;
    flex: 1 1 100%;
  }
}
</style>
