<script setup lang="ts">
import type { CompteOperation } from '@/features/validations/api/validations'
import { formatDate } from '@/shared/utils/dates'

/** A bank account to validate and the one it replaces (bank transfer D7). */
defineProps<{ compte: CompteOperation }>()
</script>

<template>
  <span class="compte-saisi" data-test="compte-saisi">
    <span>
      {{ compte.banque_nom }} <strong class="sy-num">{{ compte.numero }}</strong
      >, à partir du {{ formatDate(compte.date_effet) }}
    </span>
    <span class="sy-muted">
      <template v-if="compte.remplace">
        Remplace {{ compte.remplace.banque_nom }}
        <span class="sy-num">{{ compte.remplace.numero }}</span>
      </template>
      <template v-else>Premier compte de l'agent</template>
    </span>
  </span>
</template>

<style scoped>
.compte-saisi {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
