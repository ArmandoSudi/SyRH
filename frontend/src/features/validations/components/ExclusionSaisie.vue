<script setup lang="ts">
import type { ExclusionOperation } from '@/features/validations/api/validations'
import { formatDate } from '@/shared/utils/dates'

/** Somebody to exclude from medical cover (exclusions D3). */
defineProps<{ exclusion: ExclusionOperation }>()
</script>

<template>
  <span class="exclusion-saisie" data-test="exclusion-saisie">
    <span>Exclu : {{ exclusion.personne }}</span>
    <span v-if="exclusion.date_fin">
      Du {{ formatDate(exclusion.date_debut) }} au {{ formatDate(exclusion.date_fin) }}
    </span>
    <span v-else>À partir du {{ formatDate(exclusion.date_debut) }}, sans fin</span>
    <span class="sy-muted">« {{ exclusion.motif }} »</span>
  </span>
</template>

<style scoped>
.exclusion-saisie {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
