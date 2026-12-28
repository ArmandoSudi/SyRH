<script setup lang="ts">
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Tag from 'primevue/tag'
import { RouterLink } from 'vue-router'

import type { EnFormation } from '@/features/formation/api/sessions'
import { formatDate } from '@/shared/utils/dates'

/** The agents in training, now or soon: not absent without reason (training and absences D6). */
defineProps<{ agents: EnFormation[] }>()
</script>

<template>
  <p class="sy-muted note">
    Ces jours ne comptent ni comme une absence, ni pour la paie. Le service Formation les saisit.
  </p>
  <DataTable
    :value="agents"
    data-key="id"
    paginator
    :rows="25"
    :always-show-paginator="false"
    class="liste"
    data-test="en-formation"
  >
    <Column header="Agent">
      <template #body="{ data }">
        <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent } }" class="lien">
          <span class="sy-num">{{ data.matricule }}</span> {{ data.agent_nom }}
        </RouterLink>
        <span v-if="data.unite" class="sy-muted bloc">{{ data.unite }}</span>
      </template>
    </Column>
    <Column header="Formation">
      <template #body="{ data }">
        {{ data.formation }}
        <span class="sy-muted bloc">{{ data.lieu }}</span>
      </template>
    </Column>
    <Column header="Période">
      <template #body="{ data }">
        <span class="sy-num nowrap">
          {{ formatDate(data.date_debut) }} → {{ formatDate(data.date_fin) }}
        </span>
      </template>
    </Column>
    <Column header="État">
      <template #body="{ data }">
        <Tag
          :value="data.en_cours ? 'En cours' : 'À venir'"
          :severity="data.en_cours ? 'success' : 'info'"
        />
      </template>
    </Column>
  </DataTable>
</template>

<style scoped>
.note {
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

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
</style>
