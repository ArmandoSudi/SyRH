<script setup lang="ts">
import { montant } from '@/features/paie/api/calcul'
import type { DecompteOperation } from '@/features/validations/api/validations'
import { deMois, formatDate } from '@/shared/utils/dates'

/** A final settlement to validate (final settlement D20). */
defineProps<{ decompte: DecompteOperation }>()

const jours = (n: number) => `${n.toLocaleString('fr-FR')} jour${Math.abs(n) >= 2 ? 's' : ''}`
</script>

<template>
  <span class="decompte-saisi" data-test="decompte-saisi">
    <span>
      <strong>{{ jours(decompte.jours_conge) }}</strong> de congé à payer<template
        v-if="decompte.motif_conge"
      >
        (solde :
        {{ decompte.solde_conge === null ? 'inconnu' : jours(decompte.solde_conge) }}). «
        {{ decompte.motif_conge }} »</template
      >
    </span>
    <span v-for="l in decompte.lignes" :key="l.rubrique">
      {{ l.libelle }}{{ l.nature === 'retenue' ? ' (retenue)' : '' }} :
      <strong class="sy-num">{{ montant(l.montant) }} USD</strong>
      <span class="sy-muted"> « {{ l.motif }} »</span>
    </span>
    <span class="sy-muted">
      Dernier jour de service le {{ formatDate(decompte.sortie) }}.<template
        v-if="decompte.dernier_net"
      >
        Net à payer {{ deMois(decompte.dernier_net.mois) }} :
        <span class="sy-num">{{ montant(decompte.dernier_net.net) }} USD</span></template
      >
    </span>
  </span>
</template>

<style scoped>
.decompte-saisi {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
