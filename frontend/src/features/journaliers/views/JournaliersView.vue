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
  fetchEngagements,
  type Engagement,
  type FiltresEngagements,
  type Journalier,
} from '@/features/journaliers/api/journaliers'
import JournalierDialog from '@/features/journaliers/components/JournalierDialog.vue'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import {
  formatUsd,
  STATUTS_PERIODE,
  statutPeriodeSeverity,
  type StatutPeriode,
} from '@/features/registres/api/registres'
import { messagesErreur } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate } from '@/shared/utils/dates'

/**
 * The « Journaliers » page (day labourers D17): every engagement, newest first, filtered by
 * name, task, service and status, 25 a page; a row opens the day labourer's page.
 */
const TAILLE = 25

const auth = useAuthStore()
const router = useRouter()
const toast = useToast()
const validations = useValidationsStore()

const filtres = ref<FiltresEngagements>({ page: 1 })
const texte = ref('')
const texteTache = ref('')
const rows = ref<Engagement[]>([])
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
    const data = await fetchEngagements({ ...filtres.value, taille: TAILLE })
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
    // The other filters still work.
  }
})

function appliquer(changes: Partial<FiltresEngagements>) {
  filtres.value = { ...filtres.value, ...changes, page: changes.page ?? 1 }
}
watch(filtres, () => void charger(), { deep: true })

let timer: ReturnType<typeof setTimeout> | undefined
watch([texte, texteTache], ([q, tache]) => {
  clearTimeout(timer)
  timer = setTimeout(
    () => appliquer({ q: q.trim() || undefined, tache: tache.trim() || undefined }),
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
  const { q, tache, unite, statut } = filtres.value
  return !!(q || tache || unite || statut)
})
const compte = computed(() => `${total.value} engagement${total.value > 1 ? 's' : ''}`)

function effacer() {
  texte.value = ''
  texteTache.value = ''
  filtres.value = { page: 1 }
}

function page(event: DataTablePageEvent) {
  if (total.value === 0) return
  appliquer({ page: event.page + 1 })
}

const fiche = (id: number) => ({ name: 'journaliers-fiche', params: { id: String(id) } })

function enregistre(journalier: Journalier, soumis: boolean) {
  toast.add({
    severity: 'success',
    summary: soumis ? 'Engagement soumis à validation.' : 'Journalier enregistré en brouillon.',
    life: 4000,
  })
  if (soumis) void validations.rafraichir()
  void router.push(fiche(journalier.id))
}
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Filtrer les engagements">
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Nom du journalier"
          aria-label="Nom du journalier"
          data-test="journaliers-q"
        />
      </IconField>
      <InputText
        v-model="texteTache"
        placeholder="Tâche"
        aria-label="Tâche"
        class="filtre"
        data-test="journaliers-tache"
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
        data-test="journaliers-unite"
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
        data-test="journaliers-statut"
        @update:model-value="(v: StatutPeriode | null) => appliquer({ statut: v ?? undefined })"
      />
      <Button
        v-if="filtre"
        label="Effacer les filtres"
        icon="pi pi-filter-slash"
        severity="secondary"
        text
        data-test="journaliers-effacer"
        @click="effacer"
      />
      <div class="ajouter">
        <Button
          v-if="auth.can('journaliers.view_montants')"
          as="router-link"
          :to="{ name: 'journaliers-jours' }"
          label="Jours prestés"
          icon="pi pi-table"
          severity="secondary"
          outlined
          class="lien-bouton"
          data-test="journaliers-jours"
        />
        <Button
          v-if="auth.can('journaliers.add_journalier')"
          label="Ajouter un journalier"
          icon="pi pi-plus"
          data-test="journaliers-ajouter"
          @click="dialogue = true"
        />
      </div>
    </div>

    <p class="sy-muted resume" data-test="journaliers-compte">{{ compte }}</p>

    <Message v-if="error" severity="error" :closable="false" data-test="journaliers-error">
      Les engagements n'ont pas pu être chargés : {{ error }}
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
      data-test="journaliers"
      @page="page"
    >
      <template #empty>
        <p class="sy-muted empty">
          {{ filtre ? 'Aucun engagement ne correspond à ces filtres.' : 'Aucun engagement.' }}
        </p>
      </template>
      <Column header="Journalier">
        <template #body="{ data }">
          <RouterLink :to="fiche(data.journalier)" class="lien" data-test="journaliers-nom">
            {{ data.journalier_nom }}
          </RouterLink>
          <span class="sy-muted bloc">{{ data.tache }}</span>
        </template>
      </Column>
      <Column header="Service" field="unite_nom" />
      <Column header="Dates">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{ formatDate(data.date_debut) }}</span>
          <span class="sy-num nowrap bloc">au {{ formatDate(data.fin) }}</span>
        </template>
      </Column>
      <Column v-if="auth.can('journaliers.view_montants')" header="Taux journalier">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{ formatUsd(data.taux) }}</span>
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

    <JournalierDialog
      v-if="auth.can('journaliers.add_journalier')"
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
