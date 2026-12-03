<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Column from 'primevue/column'
import DataTable, { type DataTablePageEvent } from 'primevue/datatable'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'

import {
  echeanceEnMots,
  ETATS,
  fetchAlertes,
  fetchTypesRecus,
  urgence,
  type Alerte,
  type FiltresAlertes,
  type FiltreEtat,
  type TypeRecu,
} from '@/features/alertes/api/alertes'
import DernierCalcul from '@/features/alertes/components/DernierCalcul.vue'
import { formatDate } from '@/shared/utils/dates'

/**
 * « Alertes » (alert engine D17, D18): the deadlines the engine found for the alert types
 * the user receives, open ones soonest first, and the state of the last daily run. Read
 * only: notifications and « vue » come in phase 4.4.
 */
const TAILLE = 50

const filtres = ref<FiltresAlertes>({ etat: 'ouverte', type: null, page: 1 })
const alertes = ref<Alerte[]>([])
const total = ref(0)
const types = ref<TypeRecu[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const page = await fetchAlertes(filtres.value)
    if (call !== latest) return
    alertes.value = page.results
    total.value = page.count
  } catch (e) {
    if (call !== latest) return
    alertes.value = []
    total.value = 0
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    if (call === latest) loading.value = false
  }
}

onMounted(async () => {
  void charger()
  try {
    types.value = await fetchTypesRecus()
  } catch {
    types.value = []
  }
})
watch(filtres, () => void charger(), { deep: true })

function appliquer(changes: Partial<FiltresAlertes>) {
  filtres.value = { ...filtres.value, page: 1, ...changes }
}

function page(event: DataTablePageEvent) {
  if (total.value === 0) return
  filtres.value = { ...filtres.value, page: event.page + 1 }
}

const ouvertes = computed(() => filtres.value.etat === 'ouverte')

function vide(): string {
  if (filtres.value.etat === 'ouverte') return 'Aucune alerte ouverte.'
  return 'Aucune alerte fermée ces 90 derniers jours.'
}
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Filtrer les alertes">
      <Select
        :model-value="filtres.etat"
        :options="ETATS"
        option-label="label"
        option-value="value"
        aria-label="État"
        class="filtre"
        data-test="alertes-etat"
        @update:model-value="(v: FiltreEtat) => appliquer({ etat: v })"
      />
      <Select
        :model-value="filtres.type"
        :options="types"
        option-label="nom"
        option-value="id"
        placeholder="Type d'alerte"
        aria-label="Type d'alerte"
        show-clear
        class="filtre"
        data-test="alertes-type"
        @update:model-value="(v: number | null) => appliquer({ type: v ?? null })"
      />
    </div>

    <DernierCalcul />

    <Message v-if="error" severity="error" :closable="false" data-test="alertes-error">
      Les alertes n'ont pas pu être chargées : {{ error }}
    </Message>

    <DataTable
      :value="alertes"
      :loading="loading"
      data-key="id"
      lazy
      paginator
      :rows="TAILLE"
      :total-records="total"
      :first="((filtres.page ?? 1) - 1) * TAILLE"
      :always-show-paginator="false"
      class="alertes"
      data-test="alertes"
      @page="page"
    >
      <template #empty>
        <p class="sy-muted empty" data-test="alertes-vide">{{ vide() }}</p>
      </template>
      <Column header="Échéance">
        <template #body="{ data }">
          <div class="echeance">
            <span class="sy-num">{{ formatDate(data.echeance) }}</span>
            <Tag
              v-if="ouvertes"
              :value="echeanceEnMots(data.jours_restants)"
              :severity="urgence(data.jours_restants)"
            />
          </div>
        </template>
      </Column>
      <Column header="Agent">
        <template #body="{ data }">
          <RouterLink
            :to="{ name: 'agents-fiche', params: { id: String(data.agent.id) } }"
            class="lien"
          >
            <span class="sy-num">{{ data.agent.matricule }}</span> {{ data.agent.nom }}
          </RouterLink>
        </template>
      </Column>
      <Column header="Objet" field="objet_libelle" />
      <Column header="Type" field="type_nom" />
      <Column header="Délai atteint">
        <template #body="{ data }">
          <span class="sy-num"
            ><span class="libelle-mobile">Délai atteint : </span>{{ data.delai_jours }} j</span
          >
        </template>
      </Column>
      <Column v-if="!ouvertes" header="État">
        <template #body="{ data }">
          <Tag :value="data.etat_libelle" severity="secondary" />
          <span class="sy-muted fermee">le {{ formatDate(data.fermee_le) }}</span>
        </template>
      </Column>
    </DataTable>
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
  gap: var(--sy-space-3);
}

.filtre {
  min-width: 12rem;
  max-width: 20rem;
}

.echeance {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.fermee {
  margin-left: var(--sy-space-1);
}

.empty {
  margin: 0;
}

.lien {
  color: inherit;
}

.libelle-mobile {
  display: none;
}

/* Phone width: each alert as a stacked card rather than a table row too wide to read. */
@media (max-width: 760px) {
  .alertes :deep(thead) {
    display: none;
  }

  .alertes :deep(tbody tr) {
    display: flex;
    flex-direction: column;
    gap: var(--sy-space-1);
    padding: var(--sy-space-2) var(--sy-space-3);
    border-bottom: 1px solid var(--p-content-border-color);
  }

  .alertes :deep(tbody td) {
    border: none;
    padding: 0;
  }

  .libelle-mobile {
    display: inline;
  }
}
</style>
