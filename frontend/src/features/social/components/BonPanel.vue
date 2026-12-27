<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'

import type { Bon } from '@/features/social/api/bons'
import { formatDate } from '@/shared/utils/dates'

import StatutBon from './StatutBon.vue'

// All that a voucher carries and, for an emergency, where it stands (care vouchers D26).
const props = defineProps<{ bon: Bon }>()
defineEmits<{ corriger: [] }>()

const lignes = computed(() => {
  const b = props.bon
  return [
    ['Bénéficiaire', b.beneficiaire_nom],
    ['Lien avec l’agent', b.lien_libelle],
    ['Date de naissance', formatDate(b.beneficiaire_naissance)],
    ['Agent', `${b.agent_nom} (${b.agent_matricule})`],
    ['Prestataire', b.prestataire_nom],
    ['Type de soin', b.type_soin_nom],
    ...(b.urgence
      ? [
          ['Jour des soins', formatDate(b.date_soins)],
          ['Motif de l’urgence', b.motif],
          ['Enregistré le', formatDate(b.date_emission)],
        ]
      : [
          ['Émis le', formatDate(b.date_emission)],
          ['Valable jusqu’au', formatDate(b.date_fin)],
        ]),
    [b.urgence ? 'Enregistré par' : 'Émis par', b.emetteur],
  ]
})
</script>

<template>
  <div class="fiche" data-test="bon-fiche">
    <StatutBon :bon="bon" />
    <Message
      v-if="bon.validation && bon.validation.statut !== 'validee'"
      :severity="bon.validation.statut === 'rejetee' ? 'error' : 'info'"
      :closable="false"
      data-test="bon-attente"
    >
      <template v-if="bon.validation.statut === 'rejetee'">
        Rejeté : « {{ bon.validation.dernier_motif }} »
      </template>
      <template v-else>Ce bon ne compte pas tant qu'il n'est pas validé.</template>
    </Message>
    <dl>
      <div v-for="[libelle, valeur] in lignes" :key="libelle!">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd>{{ valeur || '—' }}</dd>
      </div>
    </dl>
    <Button
      v-if="bon.validation?.peut_corriger"
      label="Corriger et soumettre"
      icon="pi pi-pencil"
      data-test="bon-corriger"
      @click="$emit('corriger')"
    />
  </div>
</template>

<style scoped>
.fiche {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sy-space-4);
}

dl {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
  margin: 0;
}

dt {
  font-size: 0.85rem;
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
