<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import {
  justifierEcart,
  retirerJustification,
  type CauseEcart,
  type EcartAgent,
  type Justification,
} from '@/features/paie/api/controle'
import { ApiError, messagesHorsChamps } from '@/shared/utils/http'

// Why an anomaly is accepted (control report D12, D13): written, corrected or withdrawn until the
// closing is submitted.
const props = defineProps<{
  mois: string
  ecart: { agent: EcartAgent; cause: CauseEcart } | null
}>()
const emit = defineEmits<{ close: []; change: [justification: Justification | null] }>()

const motif = ref('')
const erreurs = ref<string[]>([])
const general = ref<string | null>(null)
const sending = ref(false)

watch(
  () => props.ecart,
  (ecart) => {
    motif.value = ecart?.cause.justification?.motif ?? ''
    erreurs.value = []
    general.value = null
  },
  { immediate: true },
)

async function faire(appel: () => Promise<Justification | null>) {
  if (sending.value) return
  sending.value = true
  erreurs.value = []
  general.value = null
  try {
    emit('change', await appel())
  } catch (e) {
    if (e instanceof ApiError) {
      erreurs.value = e.fieldErrors.motif ?? []
      general.value = messagesHorsChamps(e).join(' ') || (erreurs.value.length ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

const enregistrer = () =>
  faire(() =>
    justifierEcart({
      mois: props.mois,
      agent: props.ecart!.agent.agent,
      cause: props.ecart!.cause.code,
      motif: motif.value.trim(),
    }),
  )

const retirer = () =>
  faire(async () => {
    await retirerJustification(props.ecart!.cause.justification!.id)
    return null
  })
</script>

<template>
  <Dialog
    :visible="ecart !== null"
    modal
    header="Justifier l'écart"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="justification-dialog"
    @update:visible="emit('close')"
  >
    <form v-if="ecart" class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="justification-refus">
        {{ general }}
      </Message>
      <p>
        {{ ecart.agent.agent_nom }}
        <span class="sy-num">({{ ecart.agent.matricule }})</span>,
        {{ ecart.cause.libelle.toLowerCase() }}
      </p>
      <p class="sy-muted">{{ ecart.cause.detail }}</p>
      <Message
        v-if="ecart.cause.justification && !ecart.cause.justification.valable"
        severity="warn"
        :closable="false"
        data-test="justification-perimee"
      >
        L'écart a changé depuis cette justification : relisez-la, puis enregistrez-la à nouveau.
      </Message>
      <div class="champ">
        <label for="justification-motif">Justification</label>
        <Textarea
          id="justification-motif"
          v-model="motif"
          rows="4"
          maxlength="500"
          auto-resize
          placeholder="Ce qui a été corrigé dans le dossier, et sur quelle décision"
          :invalid="Boolean(erreurs.length)"
          data-test="justification-motif"
        />
        <small v-for="m in erreurs" :key="m" class="erreur" data-test="justification-erreur">
          {{ m }}
        </small>
      </div>
      <p class="sy-muted note">
        Elle est enregistrée avec la clôture et lue par ceux qui l'approuvent.
      </p>
      <div class="actions">
        <Button
          v-if="ecart.cause.justification"
          type="button"
          label="Retirer"
          icon="pi pi-trash"
          severity="danger"
          text
          :disabled="sending"
          class="retirer"
          data-test="justification-retirer"
          @click="retirer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="emit('close')" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="justification-enregistrer"
        />
      </div>
    </form>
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

.champ {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.note {
  font-size: 0.85rem;
}

.erreur {
  color: var(--sy-danger);
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}

.retirer {
  margin-right: auto;
}
</style>
