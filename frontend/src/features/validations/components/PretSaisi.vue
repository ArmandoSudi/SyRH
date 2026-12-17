<script setup lang="ts">
import { montant } from '@/features/paie/api/calcul'
import type { PretOperation } from '@/features/validations/api/validations'
import { deMois, formatDate } from '@/shared/utils/dates'

/** A loan to validate, or the change of one (advances and loans D6, D19). */
defineProps<{ pret: PretOperation }>()

const mois = (iso: string) => deMois(iso.slice(0, 7))
</script>

<template>
  <span class="pret-saisi" data-test="pret-saisi">
    <template v-if="pret.changement">
      <span>
        {{ pret.changement.genre_libelle
        }}<template v-if="pret.changement.montant">
          : <strong class="sy-num">{{ montant(pret.changement.montant) }} USD</strong>, reçus le
          {{ formatDate(pret.changement.recu_le) }}</template
        ><template v-else-if="pret.changement.premier_mois">
          : {{ pret.changement.nombre_mois }} mois à partir
          {{ mois(pret.changement.premier_mois) }}</template
        >
      </span>
      <span class="sy-muted">
        {{ pret.nature_libelle }} de <span class="sy-num">{{ montant(pret.montant) }} USD</span>, il
        reste <span class="sy-num">{{ montant(pret.reste) }} USD</span>. «
        {{ pret.changement.motif }} »
      </span>
    </template>
    <template v-else>
      <span>
        {{ pret.nature_libelle }} de
        <strong class="sy-num">{{ montant(pret.montant) }} USD</strong> :
        <span class="sy-num">{{ montant(pret.mensualite) }} USD</span> par mois,
        {{ pret.nombre_mois }} mois à partir {{ mois(pret.premier_mois) }}
      </span>
      <span class="sy-muted">
        « {{ pret.motif }} »<template v-if="pret.dernier_net">
          Net à payer {{ deMois(pret.dernier_net.mois) }} :
          <span class="sy-num">{{ montant(pret.dernier_net.net) }} USD</span></template
        >
      </span>
    </template>
  </span>
</template>

<style scoped>
.pret-saisi {
  display: flex;
  flex-direction: column;
  font-size: 0.9rem;
}
</style>
