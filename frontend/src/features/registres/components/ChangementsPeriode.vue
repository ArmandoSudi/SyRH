<script setup lang="ts">
import Button from 'primevue/button'
import Tag from 'primevue/tag'

import { useAuthStore } from '@/features/auth/stores/auth'
import type { Changement, PeriodeFiche } from '@/features/registres/api/registres'
import { statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

/** The new last days asked for an internship or engagement (interns D6). */
const props = defineProps<{
  periode: PeriodeFiche
  /** The period may still change. */
  modifiable: boolean
}>()
const emit = defineEmits<{ corriger: [changement: Changement] }>()

const auth = useAuthStore()
/** Only the last one, rejected, by its author (D6). */
const peutReprendre = (c: Changement) =>
  props.modifiable &&
  c.id === props.periode.changements[props.periode.changements.length - 1]?.id &&
  c.operation?.statut === 'rejetee' &&
  c.operation.auteur === auth.user?.id
</script>

<template>
  <ul v-if="periode.changements.length" class="changements">
    <li class="sy-muted">Dernier jour prévu à l'origine : {{ formatDate(periode.date_fin) }}</li>
    <li v-for="c in periode.changements" :key="c.id" data-test="changement">
      <div class="entete">
        <span class="sy-num">Dernier jour au {{ formatDate(c.date_fin) }}</span>
        <Tag
          v-if="c.operation"
          :value="c.operation.statut_libelle"
          :severity="statutOperationSeverity(c.operation.statut)"
        />
        <Button
          v-if="peutReprendre(c)"
          label="Corriger et soumettre"
          icon="pi pi-pencil"
          size="small"
          text
          data-test="changement-corriger"
          @click="emit('corriger', c)"
        />
      </div>
      <div class="sy-muted">{{ c.motif }}</div>
      <div v-if="c.operation?.dernier_motif" class="motif">
        Rejetée : « {{ c.operation.dernier_motif }} »
      </div>
    </li>
  </ul>
</template>

<style scoped>
.changements {
  list-style: none;
  margin: var(--sy-space-2) 0 0;
  padding: 0 0 0 var(--sy-space-3);
  display: flex;
  flex-direction: column;
  border-left: 2px solid var(--sy-border);
  gap: var(--sy-space-2);
}

.changements li {
  min-width: 0;
  overflow-wrap: break-word;
}

.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.motif {
  color: var(--sy-danger);
}
</style>
