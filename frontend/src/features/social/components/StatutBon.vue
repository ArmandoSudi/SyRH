<script setup lang="ts">
import Tag from 'primevue/tag'

import type { Bon, StatutBon } from '@/features/social/api/bons'
import { statutOperationSeverity } from '@/features/validations/components/statuts'

// Where the voucher stands, or an emergency's step in the circuit until it counts.
defineProps<{ bon: Bon }>()

const COULEURS: Record<StatutBon, string> = {
  emis: 'success',
  utilise: 'info',
  facture: 'contrast',
  expire: 'secondary',
  annule: 'danger',
}
</script>

<template>
  <span class="statut" data-test="bon-statut">
    <Tag v-if="bon.urgence" value="Urgence" severity="warn" />
    <Tag v-if="bon.statut" :value="bon.statut_libelle" :severity="COULEURS[bon.statut]" />
    <Tag
      v-else-if="bon.validation"
      :value="bon.validation.statut_libelle"
      :severity="statutOperationSeverity(bon.validation.statut)"
    />
  </span>
</template>

<style scoped>
.statut {
  display: inline-flex;
  flex-wrap: wrap;
  gap: var(--sy-space-1);
}
</style>
