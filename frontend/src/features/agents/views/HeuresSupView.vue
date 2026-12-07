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
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'
import { useToast } from 'primevue/usetoast'

import { STATUTS_ABSENCE, type StatutAbsence } from '@/features/agents/api/absences'
import {
  fetchHeures,
  formatMinutes,
  horaire,
  repartition,
  type FiltresHeures,
  type HeuresSup,
} from '@/features/agents/api/heuresSup'
import HeuresSupDialog from '@/features/agents/components/HeuresSupDialog.vue'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate, localDate } from '@/shared/utils/dates'

/**
 * The « Heures supplémentaires » page (overtime D12): every entry, newest first, filtered by
 * agent, month, service and status, 25 a page; a row opens the agent's fiche at its overtime.
 * « Ajouter des heures » enters the same work for several agents (D13).
 */
const TAILLE = 25

const auth = useAuthStore()
const toast = useToast()
const validations = useValidationsStore()

const filtres = ref<FiltresHeures>({ page: 1 })
const texte = ref('')
const mois = ref<Date | null>(null)
const rows = ref<HeuresSup[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const unites = ref<NoeudUnite[]>([])
const dialogue = ref(false)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchHeures({ ...filtres.value, taille: TAILLE })
    if (call !== latest) return
    rows.value = data.results
    total.value = data.count
  } catch (e) {
    if (call !== latest) return
    rows.value = []
    total.value = 0
    error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}

onMounted(async () => {
  void charger()
  try {
    unites.value = arbreUnites(await fetchUnites())
  } catch {
    unites.value = []
  }
})

function appliquer(changes: Partial<FiltresHeures>) {
  filtres.value = { ...filtres.value, ...changes, page: changes.page ?? 1 }
}
watch(filtres, () => void charger(), { deep: true })

let timer: ReturnType<typeof setTimeout> | undefined
watch(texte, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => appliquer({ q: value.trim() || undefined }), 300)
})
watch(mois, (value) => appliquer({ mois: value ? localDate(value).slice(0, 7) : undefined }))

const uniteSelection = computed({
  get: () => (filtres.value.unite ? { [String(filtres.value.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : undefined
    appliquer({ unite: key ? Number(key) : undefined })
  },
})

const filtre = computed(
  () => !!(filtres.value.q || filtres.value.mois || filtres.value.unite || filtres.value.statut),
)
const compte = computed(() =>
  total.value === 1 ? '1 saisie' : `${total.value.toLocaleString('fr-FR')} saisies`,
)

function effacer() {
  texte.value = ''
  mois.value = null
  filtres.value = { page: 1 }
}

function page(event: DataTablePageEvent) {
  if (total.value === 0) return
  appliquer({ page: event.page + 1 })
}

function enregistrees(nombre: number) {
  const s = nombre > 1 ? 's' : ''
  toast.add({
    severity: 'success',
    summary: `${nombre} saisie${s} soumise${s} à validation.`,
    life: 4000,
  })
  void validations.rafraichir()
  void charger()
}

function lien(row: HeuresSup) {
  return { name: 'agents-fiche', params: { id: String(row.agent) }, hash: '#heures-sup' }
}

function severity(statut: StatutAbsence): string {
  return statut === 'annulee' ? 'secondary' : statutOperationSeverity(statut)
}
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Filtrer les heures supplémentaires">
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Matricule ou nom"
          aria-label="Matricule ou nom"
          data-test="heures-q"
        />
      </IconField>
      <DatePicker
        v-model="mois"
        view="month"
        date-format="mm/yy"
        placeholder="Mois"
        aria-label="Mois"
        show-icon
        icon-display="input"
        show-button-bar
        class="date"
        data-test="heures-mois"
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
        data-test="heures-unite"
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
        data-test="heures-statut"
        @update:model-value="(v: StatutAbsence | null) => appliquer({ statut: v ?? undefined })"
      />
      <Button
        v-if="filtre"
        label="Effacer les filtres"
        icon="pi pi-filter-slash"
        severity="secondary"
        text
        data-test="heures-effacer"
        @click="effacer"
      />
      <Button
        v-if="auth.can('agents.add_heuressup')"
        label="Ajouter des heures"
        icon="pi pi-plus"
        class="ajouter"
        data-test="heures-ajouter"
        @click="dialogue = true"
      />
    </div>

    <p class="sy-muted resume" data-test="heures-compte">{{ compte }}</p>

    <Message v-if="error" severity="error" :closable="false" data-test="heures-error">
      Les heures supplémentaires n'ont pas pu être chargées : {{ error }}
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
      data-test="heures"
      @page="page"
    >
      <template #empty>
        <p class="sy-muted empty">
          {{
            filtre ? 'Aucune saisie ne correspond à ces filtres.' : 'Aucune heure supplémentaire.'
          }}
        </p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <RouterLink :to="lien(data)" class="lien" data-test="heures-agent">
            <span class="sy-num">{{ data.matricule }}</span> {{ data.agent_nom }}
          </RouterLink>
          <span v-if="data.unite_nom" class="sy-muted bloc">{{ data.unite_nom }}</span>
        </template>
      </Column>
      <Column header="Date">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{ formatDate(data.date) }}</span>
          <span class="sy-muted sy-num nowrap bloc">{{ horaire(data) }}</span>
        </template>
      </Column>
      <Column header="Heures">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{ formatMinutes(data.minutes) }}</span>
          <span class="sy-muted sy-num bloc">{{ repartition(data.tranches) }}</span>
        </template>
      </Column>
      <Column header="Travail effectué" field="travail" />
      <Column header="Statut">
        <template #body="{ data }">
          <Tag :value="data.statut_libelle" :severity="severity(data.statut)" class="statut" />
        </template>
      </Column>
    </DataTable>

    <HeuresSupDialog
      v-if="auth.can('agents.add_heuressup')"
      v-model:visible="dialogue"
      @enregistre="enregistrees"
    />
  </div>
</template>

<style scoped>
.statut {
  white-space: nowrap;
}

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

.ajouter {
  margin-left: auto;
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
