<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import Tag from 'primevue/tag'

import {
  echeanceEnMots,
  fetchAlertes,
  personne,
  urgence,
  type Alerte,
} from '@/features/alertes/api/alertes'
import { useAlertesStore } from '@/features/alertes/stores/alertes'
import { formatDate } from '@/shared/utils/dates'

/**
 * Dashboard card « Mes alertes » (notifications D7): the count of the user's unseen open
 * alerts and the five soonest open ones, with a link to the « Alertes » page. Shown to the
 * users who receive alerts.
 */
const NOMBRE = 5

const store = useAlertesStore()
const rows = ref<Alerte[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

async function charger() {
  error.value = null
  try {
    rows.value = (await fetchAlertes({ etat: 'ouverte', type: null, page: 1 })).results.slice(
      0,
      NOMBRE,
    )
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

onMounted(charger)
watch(
  () => store.version,
  () => void charger(),
)
</script>

<template>
  <article class="sy-card" data-test="mes-alertes">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-bell" aria-hidden="true" /></span>
        Mes alertes
      </h2>
      <span class="sy-muted" data-test="mes-alertes-nouvelles">
        {{
          store.nouvelles === 0
            ? 'Aucune nouvelle'
            : store.nouvelles === 1
              ? '1 nouvelle'
              : `${store.nouvelles} nouvelles`
        }}
      </span>
    </div>
    <p v-if="loading" class="sy-muted">Chargement…</p>
    <p v-else-if="error" class="sy-muted" data-test="mes-alertes-erreur">
      Les alertes n'ont pas pu être chargées : {{ error }}
    </p>
    <p v-else-if="!rows.length" class="sy-muted" data-test="mes-alertes-vide">
      Aucune alerte ouverte.
    </p>
    <ul v-else class="deadlines">
      <li v-for="row in rows" :key="row.id" data-test="mes-alertes-ligne">
        <div>
          <strong
            >{{ row.type_nom }}
            <Tag v-if="row.nouvelle" value="Nouvelle" severity="info" class="nouvelle"
          /></strong>
          <span class="sy-muted">
            <RouterLink :to="personne(row).to">{{ personne(row).nom }}</RouterLink>
            ({{ personne(row).numero }}) — {{ row.objet_libelle }}
          </span>
          <span class="sy-muted">Échéance le {{ formatDate(row.echeance) }}</span>
        </div>
        <Tag :severity="urgence(row.jours_restants)" :value="echeanceEnMots(row.jours_restants)" />
      </li>
    </ul>
    <RouterLink to="/alertes" class="tout" data-test="mes-alertes-tout">
      Voir toutes les alertes
    </RouterLink>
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

.nouvelle {
  margin-left: var(--sy-space-1);
  font-size: 0.7rem;
}

.tout {
  display: inline-block;
  margin-top: var(--sy-space-2);
  color: inherit;
}
</style>
