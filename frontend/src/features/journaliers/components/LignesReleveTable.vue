<script setup lang="ts">
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import type { LigneReleve } from '@/features/journaliers/api/journaliers'
import { formatUsd } from '@/features/registres/api/registres'
import { nomMois } from '@/shared/utils/dates'

/** The lines of the day labourers' statement (day labourers D11); with `correction`, the month
 * each one corrects and a sign on its days (D13). */
const props = defineProps<{ lignes: LigneReleve[]; correction?: boolean }>()

const signe = (n: number) => (props.correction && n > 0 ? `+${n}` : String(n).replace('-', '−'))
</script>

<template>
  <DataTable
    :value="lignes"
    :data-key="(l: LigneReleve) => `${l.engagement}|${l.mois}`"
    size="small"
    class="lignes"
  >
    <template #empty><p class="sy-muted vide">Aucun jour presté ce mois-ci.</p></template>
    <Column header="Journalier">
      <template #body="{ data }">
        <strong>{{ data.nom }}</strong>
        <span class="sy-muted bloc">{{ data.tache }}, {{ data.service }}</span>
      </template>
    </Column>
    <Column v-if="correction" header="Mois">
      <template #body="{ data }"
        ><span class="capitale">{{ nomMois(data.mois) }}</span></template
      >
    </Column>
    <Column header="Jours">
      <template #body="{ data }"
        ><span class="sy-num">{{ signe(data.jours) }}</span></template
      >
    </Column>
    <Column header="Taux">
      <template #body="{ data }"
        ><span class="sy-num nowrap">{{ formatUsd(data.taux) }}</span></template
      >
    </Column>
    <Column header="Montant">
      <template #body="{ data }"
        ><strong class="sy-num nowrap">{{ formatUsd(data.montant) }}</strong></template
      >
    </Column>
  </DataTable>
</template>

<style scoped>
.vide {
  margin: 0;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.nowrap {
  white-space: nowrap;
}

.capitale {
  text-transform: capitalize;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.lignes :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
</style>
