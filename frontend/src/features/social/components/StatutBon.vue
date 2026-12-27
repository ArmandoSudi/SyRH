<script setup lang="ts">
import Tag from 'primevue/tag'

import type { Bon } from '@/features/social/api/bons'
import { statutOperationSeverity } from '@/features/validations/components/statuts'

// « Émis », or an emergency and its step in the circuit.
defineProps<{ bon: Bon }>()
</script>

<template>
  <span class="statut" data-test="bon-statut">
    <template v-if="bon.validation">
      <Tag value="Urgence" severity="warn" />
      <Tag
        :value="bon.validation.statut_libelle"
        :severity="statutOperationSeverity(bon.validation.statut)"
      />
    </template>
    <Tag v-else value="Émis" severity="success" />
  </span>
</template>

<style scoped>
.statut {
  display: inline-flex;
  flex-wrap: wrap;
  gap: var(--sy-space-1);
}
</style>
