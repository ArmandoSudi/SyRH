<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'

import { formatDuree } from '@/features/agents/api/absences'
import { fetchAbsencesPaie, type MoisPaie } from '@/features/agents/api/maladies'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { formatDate } from '@/shared/utils/dates'

/**
 * The « Maladie et maternité » page (maternity and sickness D11, D12, D20): for a month and a
 * service, each validated sick or maternity leave with its days in that month and its effect
 * on pay. The list is live: a leave shortened or cancelled later changes it.
 */
const donnees = ref<MoisPaie | null>(null)
const mois = ref<string | null>(null)
const unite = ref<number | null>(null)
const unites = ref<NoeudUnite[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchAbsencesPaie(mois.value, unite.value)
    if (call !== latest) return
    donnees.value = data
    mois.value = data.mois
  } catch (e) {
    if (call === latest) error.value = e instanceof Error ? e.message : String(e)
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

const uniteSelection = computed({
  get: () => (unite.value ? { [String(unite.value)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : null
    unite.value = key ? Number(key) : null
    void charger()
  },
})

function decaler(pas: number) {
  if (!mois.value) return
  const [annee, m] = mois.value.split('-').map(Number) as [number, number]
  const d = new Date(annee, m - 1 + pas, 1)
  mois.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
  void charger()
}

const titreMois = computed(() => {
  if (!donnees.value) return ''
  const [annee, m] = donnees.value.mois.split('-').map(Number) as [number, number]
  return new Date(annee, m - 1, 1).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
})
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Choisir le service et le mois">
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Tous les services"
        aria-label="Service"
        show-clear
        filter
        class="filtre"
        data-test="paie-unite"
      />
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          data-test="paie-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="paie-mois">{{ titreMois }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          data-test="paie-suivant"
          @click="decaler(1)"
        />
      </div>
    </div>
    <p class="sy-muted note">
      Congés validés, en jours calendaires. Un congé raccourci ou annulé plus tard change la liste.
    </p>

    <Message v-if="error" severity="error" :closable="false" data-test="paie-erreur">
      La liste n'a pas pu être chargée : {{ error }}
    </Message>
    <div v-else class="sy-card">
      <DataTable
        :value="donnees?.absences ?? []"
        :loading="loading"
        data-key="id"
        class="liste"
        data-test="paie-liste"
      >
        <template #empty>
          <p class="sy-muted">Aucun congé de maladie ou de maternité ce mois-ci.</p>
        </template>
        <Column header="Agent">
          <template #body="{ data }">
            <RouterLink
              :to="{ name: 'agents-fiche', params: { id: data.agent }, hash: '#absences' }"
              data-test="paie-agent"
            >
              {{ data.agent_nom }}
            </RouterLink>
            <span class="sy-muted sous-ligne">
              {{ data.matricule }}<template v-if="data.unite_nom"> · {{ data.unite_nom }}</template>
            </span>
          </template>
        </Column>
        <Column header="Type" field="type_nom" />
        <Column header="Congé">
          <template #body="{ data }">
            <span class="sy-num nowrap">
              {{ formatDate(data.date_debut) }} – {{ formatDate(data.fin_effective) }}
            </span>
          </template>
        </Column>
        <Column header="Dans le mois">
          <template #body="{ data }">
            <span class="sy-num nowrap" data-test="paie-jours">
              <strong>{{ formatDuree(data.jours) }}</strong>
            </span>
            <span class="sy-muted sy-num nowrap sous-ligne">
              du {{ formatDate(data.du) }} au {{ formatDate(data.au) }}
            </span>
          </template>
        </Column>
        <Column header="Effet sur la paie">
          <template #body="{ data }">
            <Tag
              :value="data.effet_paie_libelle"
              class="nowrap"
              :severity="data.effet_paie === 'remuneree' ? 'success' : 'warn'"
              data-test="paie-effet"
            />
          </template>
        </Column>
      </DataTable>
    </div>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.toolbar,
.mois {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
}

.mois {
  flex-wrap: nowrap;
  gap: var(--sy-space-1);
}

.filtre {
  min-width: 11rem;
  max-width: 18rem;
}

.titre-mois {
  min-width: 9rem;
  text-align: center;
  font-weight: 600;
  text-transform: capitalize;
}

.note {
  margin: 0;
}

.sous-ligne {
  display: block;
  font-size: 0.8rem;
}

.nowrap {
  white-space: nowrap;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
</style>
