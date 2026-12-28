<script setup lang="ts">
import { computed } from 'vue'
import Tag from 'primevue/tag'

import type { Facture } from '@/features/social/api/factures'
import { statutOperationSeverity } from '@/features/validations/components/statuts'

const props = defineProps<{ facture: Facture }>()
const couleur = computed(() => {
  const { etat } = props.facture
  if (etat === 'annulee') return 'danger'
  return etat === 'saisie' ? 'secondary' : statutOperationSeverity(etat)
})
</script>

<template>
  <Tag :value="facture.etat_libelle" :severity="couleur" data-test="facture-etat" />
</template>
