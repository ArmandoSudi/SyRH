<script setup lang="ts">
import type { BonOperation } from '@/features/validations/api/validations'
import { formatDate } from '@/shared/utils/dates'

/** An emergency's care voucher to validate (care vouchers D15, D20). */
defineProps<{ bon: BonOperation }>()
</script>

<template>
  <span class="bon-saisi" data-test="bon-saisi">
    <span>
      <span class="sy-num">{{ bon.numero }}</span> : {{ bon.type_soin }} chez {{ bon.prestataire }},
      soins du <span class="sy-num">{{ formatDate(bon.date_soins) }}</span>
    </span>
    <span>Bénéficiaire : {{ bon.beneficiaire }} ({{ bon.lien_libelle.toLowerCase() }})</span>
    <span class="sy-muted">« {{ bon.motif }} »</span>
  </span>
</template>

<style scoped>
.bon-saisi {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
