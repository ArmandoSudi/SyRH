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
  fetchDerniereExecution,
  fetchTypesRecus,
  urgence,
  type Alerte,
  type Execution,
  type FiltresAlertes,
  type FiltreEtat,
  type TypeRecu,
} from '@/features/alertes/api/alertes'
import { formatDate, localDate } from '@/shared/utils/dates'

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
const execution = ref<Execution | null>(null)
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
  const [recus, derniere] = await Promise.allSettled([fetchTypesRecus(), fetchDerniereExecution()])
  if (recus.status === 'fulfilled') types.value = recus.value
  if (derniere.status === 'fulfilled') execution.value = derniere.value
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

/** The last run, in words; a failed or skipped run, or none today, is flagged (D17). */
type Severite = 'warn' | 'error' | 'info' | 'secondary'
const calcul = computed((): { texte: string; severity: Severite } => {
  const e = execution.value
  if (!e) return { texte: 'Aucun calcul des alertes n’a encore eu lieu.', severity: 'warn' }
  const quand = `Dernier calcul le ${formatDate(e.jour)}`
  if (e.etat === 'echouee') return { texte: `${quand} : échoué.`, severity: 'error' }
  if (e.etat === 'en_cours') return { texte: `${quand} : en cours.`, severity: 'info' }
  const t = e.totaux
  const bilan = `${t.ouvertes} ouverte(s), ${t.echues} échue(s), ${t.resolues} résolue(s)`
  const ancien = e.jour < localDate(new Date())
  if (ancien) return { texte: `${quand}, pas encore aujourd’hui (${bilan}).`, severity: 'warn' }
  return { texte: `${quand} (${bilan}).`, severity: 'secondary' }
})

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

    <Message
      :severity="calcul.severity"
      :closable="false"
      class="calcul"
      data-test="alertes-calcul"
    >
      <span>{{ calcul.texte }}</span>
      <pre v-if="execution?.erreur" class="erreur" data-test="alertes-erreur">{{
        execution.erreur
      }}</pre>
      <ul v-if="execution?.avertissements.length" class="avertissements">
        <li v-for="message in execution.avertissements" :key="message">{{ message }}</li>
      </ul>
    </Message>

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
          <span class="sy-num">{{ data.delai_jours }} j</span>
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

.calcul :deep(.p-message-text) {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.erreur {
  margin: 0;
  max-height: 12rem;
  overflow: auto;
  font-size: 0.8rem;
  white-space: pre-wrap;
}

.avertissements {
  margin: 0;
  padding-left: 1.2rem;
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
</style>
