<script setup lang="ts">
import { RouterLink } from 'vue-router'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import type { LigneHeures } from '@/features/agents/api/absencesPaie'
import { formatMinutes } from '@/features/agents/api/heuresSup'
import { TRANCHES } from '@/features/referentiels/components/tranches'
import { nomMois } from '@/shared/utils/dates'

/** Overtime per agent and band (overtime D17); signed, with its month, for corrections. */
const props = defineProps<{ lignes: LigneHeures[]; vide: string; correction?: boolean }>()

const duree = (minutes: number) =>
  `${props.correction && minutes > 0 ? '+' : ''}${formatMinutes(minutes)}`
</script>

<template>
  <DataTable :value="lignes" :row-hover="false" class="liste">
    <template #empty>
      <p class="sy-muted">{{ vide }}</p>
    </template>
    <Column header="Agent" class="agent">
      <template #body="{ data }">
        <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent }, hash: '#heures-sup' }">
          {{ data.agent_nom }}
        </RouterLink>
        <span class="sy-muted sous-ligne">
          {{ data.matricule }}<template v-if="data.unite_nom"> · {{ data.unite_nom }}</template>
        </span>
      </template>
    </Column>
    <Column v-if="correction" header="Mois">
      <template #body="{ data }">
        <span class="nowrap">{{ nomMois(data.mois) }}</span>
      </template>
    </Column>
    <Column v-for="t in TRANCHES" :key="t.tranche" :header="t.libelle">
      <template #body="{ data }">
        <strong
          v-if="data.tranches[t.tranche]"
          class="sy-num nowrap"
          :data-test="`paie-heures-${t.tranche}`"
        >
          {{ duree(data.tranches[t.tranche]) }}
        </strong>
        <span v-else class="sy-muted">—</span>
      </template>
    </Column>
    <Column header="Total">
      <template #body="{ data }">
        <span class="sy-num nowrap">{{ duree(data.minutes) }}</span>
      </template>
    </Column>
  </DataTable>
</template>

<style scoped>
.sous-ligne {
  display: block;
  font-size: 0.8rem;
}

.nowrap {
  white-space: nowrap;
}

.liste :deep(td.agent) {
  min-width: 14rem;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
</style>
