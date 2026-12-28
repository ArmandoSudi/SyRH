<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import { valider, type Operation } from '@/features/validations/api/validations'
import BonSaisi from '@/features/validations/components/BonSaisi.vue'
import ExclusionSaisie from '@/features/validations/components/ExclusionSaisie.vue'
import FactureSaisie from '@/features/validations/components/FactureSaisie.vue'
import InscriptionSaisie from '@/features/validations/components/InscriptionSaisie.vue'
import PlanSaisie from '@/features/validations/components/PlanSaisie.vue'
import CompteSaisi from '@/features/validations/components/CompteSaisi.vue'
import { objetOperation } from '@/features/validations/components/objet'
import DecompteSaisi from '@/features/validations/components/DecompteSaisi.vue'
import PretSaisi from '@/features/validations/components/PretSaisi.vue'
import { messagesErreur } from '@/features/validations/components/statuts'

/** "Valider" or "Approuver", confirmed first (validation workflow D10, D20). */
const props = defineProps<{ operation: Operation | null }>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ valide: [operation: Operation] }>()

const erreurs = ref<string[]>([])
const sending = ref(false)

const approbation = computed(() => props.operation?.etape === 'approbation')
const titre = computed(() => (approbation.value ? 'Approuver la saisie' : 'Valider la saisie'))

watch(visible, (open) => {
  if (open) erreurs.value = []
})

async function confirmer() {
  if (!props.operation) return
  sending.value = true
  erreurs.value = []
  try {
    const operation = await valider(props.operation.id)
    visible.value = false
    emit('valide', operation)
  } catch (e) {
    erreurs.value = messagesErreur(e)
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :style="{ width: '32rem' }"
    data-test="validation-dialog"
  >
    <div v-if="operation" class="form">
      <p>
        {{ operation.type_libelle }} : <strong>{{ objetOperation(operation) }}</strong
        >, saisie par {{ operation.auteur?.nom ?? '—' }}.
      </p>
      <template v-if="operation.compte">
        <CompteSaisi :compte="operation.compte" />
        <p class="sy-muted">Comparez le numéro avec le document de la banque.</p>
      </template>
      <PretSaisi v-if="operation.pret" :pret="operation.pret" />
      <DecompteSaisi v-if="operation.decompte" :decompte="operation.decompte" />
      <BonSaisi v-if="operation.bon" :bon="operation.bon" />
      <FactureSaisie v-if="operation.facture" :facture="operation.facture" />
      <ExclusionSaisie v-if="operation.exclusion" :exclusion="operation.exclusion" />
      <InscriptionSaisie v-if="operation.inscription" :inscription="operation.inscription" />
      <PlanSaisie v-if="operation.plan" :plan="operation.plan" />
      <p v-if="approbation" class="sy-muted">
        Vous approuvez pour la Direction RH : la saisie entre en vigueur.
      </p>
      <p
        v-else-if="operation.motif_approbation"
        class="sy-muted"
        data-test="validation-dialog-motif"
      >
        {{ operation.motif_approbation }} La saisie doit ensuite être approuvée par le directeur,
        sauf si vous l'êtes.
      </p>
      <p v-else-if="operation.approbation_requise" class="sy-muted">
        Ce type de saisie doit ensuite être approuvé par le directeur, sauf si vous l'êtes.
      </p>
      <p v-else class="sy-muted">La saisie entre en vigueur dès votre validation.</p>
      <Message
        v-for="m in erreurs"
        :key="m"
        severity="error"
        :closable="false"
        data-test="validation-erreur"
      >
        {{ m }}
      </Message>
    </div>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        :label="approbation ? 'Approuver' : 'Valider'"
        icon="pi pi-check"
        :loading="sending"
        data-test="validation-confirmer"
        @click="confirmer"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}
</style>
