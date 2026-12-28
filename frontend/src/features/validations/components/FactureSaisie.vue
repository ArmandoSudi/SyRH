<script setup lang="ts">
import { montant } from '@/features/paie/api/calcul'
import type { FactureOperation } from '@/features/validations/api/validations'
import { nomMois } from '@/shared/utils/dates'

/** A provider's invoice to validate (dispute statement D9). */
defineProps<{ facture: FactureOperation }>()
</script>

<template>
  <span class="facture-saisie" data-test="facture-saisie">
    <RouterLink :to="{ name: 'social', query: { facture: facture.id } }" data-test="facture-lien">
      Facture {{ facture.numero }}, {{ facture.prestataire }}
    </RouterLink>
    <span>
      Soins de {{ nomMois(facture.mois) }}, {{ facture.lignes }} ligne{{
        facture.lignes > 1 ? 's' : ''
      }}
    </span>
    <strong>{{ montant(facture.a_payer) }} {{ facture.devise }} à payer</strong>
    <span class="sy-muted">
      {{ montant(facture.total_annonce) }} facturés, {{ montant(facture.conteste) }} contestés
    </span>
  </span>
</template>

<style scoped>
.facture-saisie {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
