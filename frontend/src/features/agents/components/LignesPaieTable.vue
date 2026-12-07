<script setup lang="ts">
import { RouterLink } from 'vue-router'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import { EFFETS, type LignePaie } from '@/features/agents/api/absencesPaie'
import { formatDate, nomMois } from '@/shared/utils/dates'

/** Days of absence per agent and effect on pay; signed, with their month, for corrections. */
const props = defineProps<{ lignes: LignePaie[]; vide: string; correction?: boolean }>()

function nombre(n: number): string {
  if (!n) return '—'
  if (!props.correction) return String(n)
  return n > 0 ? `+${n}` : `−${-n}`
}
</script>

<template>
  <DataTable :value="lignes" :row-hover="false" class="liste">
    <template #empty>
      <p class="sy-muted">{{ vide }}</p>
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
    <Column v-if="correction" header="Mois">
      <template #body="{ data }">
        <span class="nowrap" data-test="paie-mois-corrige">{{ nomMois(data.mois) }}</span>
      </template>
    </Column>
    <Column v-for="e in EFFETS" :key="e.cle" :header="e.libelle">
      <template #body="{ data }">
        <strong v-if="data.jours[e.cle]" class="sy-num" :data-test="`paie-${e.cle}`">
          {{ nombre(data.jours[e.cle]) }}
        </strong>
        <span v-else class="sy-muted">—</span>
      </template>
    </Column>
    <Column header="Jours calendaires">
      <template #body="{ data }">
        <span class="sy-num">{{ nombre(data.calendaires) }}</span>
      </template>
    </Column>
    <Column :header="correction ? 'Absences à ce jour' : 'Absences'">
      <template #body="{ data }">
        <span
          v-for="a in data.absences"
          :key="a.du"
          class="absence nowrap"
          :title="a.effet_paie_libelle"
        >
          {{ a.type_nom }}
          <span class="sy-muted sy-num">
            {{
              a.du === a.au
                ? `le ${formatDate(a.du)}`
                : `du ${formatDate(a.du)} au ${formatDate(a.au)}`
            }}
          </span>
        </span>
        <span v-if="!data.absences.length" class="sy-muted">Aucune</span>
      </template>
    </Column>
  </DataTable>
</template>

<style scoped>
.sous-ligne,
.absence {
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
