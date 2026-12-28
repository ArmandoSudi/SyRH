<script setup lang="ts">
import type { InscriptionOperation } from '@/features/validations/api/validations'
import { formatDate } from '@/shared/utils/dates'

/** The session an agent is enrolled in (training sessions D6). */
defineProps<{ inscription: InscriptionOperation }>()
</script>

<template>
  <span class="inscription-saisie" data-test="inscription-saisie">
    <span>{{ inscription.formation }}, {{ inscription.organisme }}</span>
    <span>
      Du {{ formatDate(inscription.date_debut) }} au {{ formatDate(inscription.date_fin) }}
    </span>
    <span class="sy-muted">{{ inscription.lieu }}</span>
  </span>
</template>

<style scoped>
.inscription-saisie {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
