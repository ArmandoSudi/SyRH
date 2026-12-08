<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable, { type DataTablePageEvent } from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'
import { useToast } from 'primevue/usetoast'

import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import {
  fetchTypesStage,
  fetchUnites,
  type TypeStage,
} from '@/features/referentiels/api/referentiels'
import {
  STATUTS_PERIODE,
  statutPeriodeSeverity,
  type StatutPeriode,
} from '@/features/registres/api/registres'
import {
  fetchStages,
  type FiltresStages,
  type Stage,
  type Stagiaire,
} from '@/features/stagiaires/api/stagiaires'
import StagiaireDialog from '@/features/stagiaires/components/StagiaireDialog.vue'
import { messagesErreur } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate } from '@/shared/utils/dates'

/**
 * The « Stagiaires » page (interns D9): every internship, newest first, filtered by name,
 * school, host unit, type and status, 25 a page; a row opens the intern's page.
 */
const TAILLE = 25

const auth = useAuthStore()
const router = useRouter()
const toast = useToast()
const validations = useValidationsStore()

const filtres = ref<FiltresStages>({ page: 1 })
const texte = ref('')
const ecole = ref('')
const rows = ref<Stage[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const unites = ref<NoeudUnite[]>([])
const types = ref<TypeStage[]>([])
const dialogue = ref(false)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchStages({ ...filtres.value, taille: TAILLE })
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
  const [u, t] = await Promise.allSettled([fetchUnites(), fetchTypesStage()])
  if (u.status === 'fulfilled') unites.value = arbreUnites(u.value)
  if (t.status === 'fulfilled') types.value = t.value
})

function appliquer(changes: Partial<FiltresStages>) {
  filtres.value = { ...filtres.value, ...changes, page: changes.page ?? 1 }
}
watch(filtres, () => void charger(), { deep: true })

let timer: ReturnType<typeof setTimeout> | undefined
watch([texte, ecole], ([q, etablissement]) => {
  clearTimeout(timer)
  timer = setTimeout(
    () => appliquer({ q: q.trim() || undefined, etablissement: etablissement.trim() || undefined }),
    300,
  )
})

const uniteSelection = computed({
  get: () => (filtres.value.unite ? { [String(filtres.value.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : undefined
    appliquer({ unite: key ? Number(key) : undefined })
  },
})

const filtre = computed(() => {
  const { q, etablissement, unite, type, statut } = filtres.value
  return !!(q || etablissement || unite || type || statut)
})
const compte = computed(() => (total.value > 1 ? `${total.value} stages` : `${total.value} stage`))

function effacer() {
  texte.value = ''
  ecole.value = ''
  filtres.value = { page: 1 }
}

function page(event: DataTablePageEvent) {
  if (total.value === 0) return
  appliquer({ page: event.page + 1 })
}

const fiche = (id: number) => ({ name: 'stagiaires-fiche', params: { id: String(id) } })

function enregistre(stagiaire: Stagiaire, soumis: boolean) {
  toast.add({
    severity: 'success',
    summary: soumis ? 'Stage soumis à validation.' : 'Stagiaire enregistré en brouillon.',
    life: 4000,
  })
  if (soumis) void validations.rafraichir()
  void router.push(fiche(stagiaire.id))
}
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Filtrer les stages">
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Nom du stagiaire"
          aria-label="Nom du stagiaire"
          data-test="stages-q"
        />
      </IconField>
      <InputText
        v-model="ecole"
        placeholder="Établissement"
        aria-label="Établissement"
        class="filtre"
        data-test="stages-etablissement"
      />
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Unité d'accueil"
        aria-label="Unité d'accueil"
        show-clear
        filter
        class="filtre"
        data-test="stages-unite"
      />
      <Select
        :model-value="filtres.type ?? null"
        :options="types"
        option-label="nom"
        option-value="id"
        placeholder="Type"
        aria-label="Type"
        show-clear
        class="filtre"
        data-test="stages-type"
        @update:model-value="(v: number | null) => appliquer({ type: v ?? undefined })"
      />
      <Select
        :model-value="filtres.statut ?? null"
        :options="STATUTS_PERIODE"
        option-label="label"
        option-value="value"
        placeholder="Statut"
        aria-label="Statut"
        show-clear
        class="filtre"
        data-test="stages-statut"
        @update:model-value="(v: StatutPeriode | null) => appliquer({ statut: v ?? undefined })"
      />
      <Button
        v-if="filtre"
        label="Effacer les filtres"
        icon="pi pi-filter-slash"
        severity="secondary"
        text
        data-test="stages-effacer"
        @click="effacer"
      />
      <div class="ajouter">
        <Button
          v-if="auth.can('stagiaires.view_primes')"
          as="router-link"
          :to="{ name: 'stagiaires-primes' }"
          label="Primes du mois"
          icon="pi pi-dollar"
          severity="secondary"
          outlined
          class="lien-bouton"
          data-test="stages-primes"
        />
        <Button
          v-if="auth.can('stagiaires.add_stagiaire')"
          label="Ajouter un stagiaire"
          icon="pi pi-plus"
          data-test="stages-ajouter"
          @click="dialogue = true"
        />
      </div>
    </div>

    <p class="sy-muted resume" data-test="stages-compte">{{ compte }}</p>

    <Message v-if="error" severity="error" :closable="false" data-test="stages-error">
      Les stages n'ont pas pu être chargés : {{ error }}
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
      data-test="stages"
      @page="page"
    >
      <template #empty>
        <p class="sy-muted empty">
          {{ filtre ? 'Aucun stage ne correspond à ces filtres.' : 'Aucun stage.' }}
        </p>
      </template>
      <Column header="Stagiaire">
        <template #body="{ data }">
          <RouterLink :to="fiche(data.stagiaire)" class="lien" data-test="stages-stagiaire">
            {{ data.stagiaire_nom }}
          </RouterLink>
          <span class="sy-muted bloc">{{ data.etablissement }}</span>
        </template>
      </Column>
      <Column header="Type" field="type_nom" />
      <Column header="Accueil">
        <template #body="{ data }">
          {{ data.unite_nom }}
          <span class="sy-muted bloc">Encadreur : {{ data.encadreur.nom }}</span>
        </template>
      </Column>
      <Column header="Dates">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{ formatDate(data.date_debut) }}</span>
          <span class="sy-num nowrap bloc">au {{ formatDate(data.fin) }}</span>
        </template>
      </Column>
      <Column header="Statut">
        <template #body="{ data }">
          <Tag
            :value="data.statut_libelle"
            :severity="statutPeriodeSeverity(data.statut)"
            class="statut"
          />
        </template>
      </Column>
    </DataTable>

    <StagiaireDialog
      v-if="auth.can('stagiaires.add_stagiaire')"
      v-model:visible="dialogue"
      mode="nouveau"
      @enregistre="enregistre"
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
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3);
  margin-left: auto;
}

.lien-bouton {
  text-decoration: none;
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
  .filtre {
    max-width: none;
    width: 100%;
    flex: 1 1 100%;
  }
}
</style>
