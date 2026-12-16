<script setup lang="ts">
import { montant } from '@/features/paie/api/calcul'
import type { ChiffresPaie } from '@/features/paie/api/periodes'

// The four figures of a month of pay: before its closing is submitted, then as saved with it
// (payroll run D22, D23).
defineProps<{ chiffres: ChiffresPaie }>()
</script>

<template>
  <dl class="chiffres-mois" data-test="chiffres-mois">
    <div>
      <dt class="sy-muted">Agents payés</dt>
      <dd class="sy-num">{{ chiffres.agents }}</dd>
    </div>
    <div>
      <dt class="sy-muted">Total brut</dt>
      <dd class="sy-num">{{ montant(chiffres.total_brut) }} USD</dd>
    </div>
    <div>
      <dt class="sy-muted">Retenues</dt>
      <dd class="sy-num">{{ montant(chiffres.total_retenues) }} USD</dd>
    </div>
    <div>
      <dt class="sy-muted">Net à payer</dt>
      <dd class="sy-num">{{ montant(chiffres.net) }} USD</dd>
    </div>
  </dl>
</template>

<style scoped>
.chiffres-mois {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3) var(--sy-space-5, 2rem);
  margin: 0;
}

dt {
  font-size: 0.85rem;
}

dd {
  margin: 0;
  font-weight: 600;
  white-space: nowrap;
}
</style>
