<script setup lang="ts">
import { montant } from '@/features/paie/api/calcul'
import type { PlanOperation } from '@/features/validations/api/validations'

/** A year's training plan to validate or approve (training plan D5). */
defineProps<{ plan: PlanOperation }>()
</script>

<template>
  <span class="plan-saisie" data-test="plan-saisie">
    <RouterLink :to="{ name: 'formation', query: { onglet: 'plan' } }">
      Plan {{ plan.annee }}, version {{ plan.numero }}
    </RouterLink>
    <span>{{ plan.formations }} {{ plan.formations > 1 ? 'formations' : 'formation' }}</span>
    <strong>{{ montant(plan.budget) }} USD</strong>
    <span v-if="plan.budget_en_vigueur !== null" class="sy-muted">
      Budget actuel : {{ montant(plan.budget_en_vigueur) }} USD
    </span>
  </span>
</template>

<style scoped>
.plan-saisie {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
