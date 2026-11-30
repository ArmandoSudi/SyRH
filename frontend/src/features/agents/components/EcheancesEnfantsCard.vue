<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Tag from 'primevue/tag'

import { fetchEcheancesEnfants, type EcheanceEnfant } from '@/features/agents/api/agents'
import { nomComplet } from '@/features/agents/components/fiche'
import { formatDate } from '@/shared/utils/dates'

/**
 * The children who reach the age limit within 90 days, soonest first (end of dependant
 * status D14, ADM-16): they stop being dependants that day, whatever the reason.
 */
const JOURS = 90

const rows = ref<EcheanceEnfant[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

function quand(jours: number): string {
  if (jours <= 1) return 'Demain'
  return `Dans ${jours} jours`
}

onMounted(async () => {
  try {
    rows.value = await fetchEcheancesEnfants(JOURS)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <article class="sy-card" data-test="echeances-enfants">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-hourglass" aria-hidden="true" /></span>
        Enfants atteignant 25 ans
      </h2>
      <span class="sy-muted">{{ JOURS }} prochains jours</span>
    </div>
    <p v-if="loading" class="sy-muted">Chargement…</p>
    <p v-else-if="error" class="sy-muted" data-test="echeances-enfants-erreur">{{ error }}</p>
    <p v-else-if="!rows.length" class="sy-muted" data-test="echeances-enfants-vide">
      Aucun enfant n'atteint la limite d'âge dans les {{ JOURS }} prochains jours.
    </p>
    <ul v-else class="deadlines">
      <li v-for="row in rows" :key="row.id" data-test="echeance-enfant">
        <div>
          <strong>{{ nomComplet(row) }}</strong>
          <span class="sy-muted">
            {{ row.sexe === 'F' ? 'Fille' : 'Fils' }} de
            <RouterLink :to="`/agents/${row.agent.id}`">{{ row.agent.nom }}</RouterLink>
            ({{ row.agent.matricule }}) — 25 ans le {{ formatDate(row.date_limite) }}
          </span>
        </div>
        <Tag severity="info" :value="quand(row.jours_restants)" />
      </li>
    </ul>
  </article>
</template>

<style scoped>
.deadlines {
  margin: 0;
  padding: 0;
  list-style: none;
}

.deadlines li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-3);
  padding: 0.7rem 0;
}

.deadlines li + li {
  border-top: 1px solid var(--sy-border);
}

.deadlines div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.deadlines strong {
  font-weight: 600;
}

.deadlines span {
  font-size: 0.85rem;
}
</style>
