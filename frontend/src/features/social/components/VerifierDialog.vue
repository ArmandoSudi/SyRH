<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { verifierCode, type BonDetail } from '@/features/social/api/bons'
import { formatDate } from '@/shared/utils/dates'

import BonPanel from './BonPanel.vue'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/**
 * « Vérifier un bon » (voucher printing D14 to D18): a scanner types the code and presses Enter, as a
 * person does. The genuine voucher is to compare with the paper. Nothing is recorded.
 */
const visible = defineModel<boolean>('visible', { required: true })

const code = ref('')
const bon = ref<BonDetail | null>(null)
const { errors, general, sending, effacer, envoyer } = useEnvoi()

watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  code.value = ''
  bon.value = null
})

/** What was found answers the code sent, not the one being typed. */
function retaper() {
  effacer()
  bon.value = null
}

async function verifier() {
  bon.value = null
  const saisi = code.value
  let lu: BonDetail | null = null
  await envoyer(async () => (lu = await verifierCode(saisi)))
  if (visible.value && saisi === code.value) bon.value = lu
}

const nombre = computed(() => {
  const fois = bon.value?.impressions.length ?? 0
  if (!fois) return "Attention : il n'a jamais été imprimé."
  return fois === 1 ? 'Il a été imprimé une fois.' : `Il a été imprimé ${fois} fois.`
})
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Vérifier un bon"
    :draggable="false"
    :style="{ width: '32rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="verifier-dialog"
  >
    <form class="form" novalidate @submit.prevent="verifier">
      <div class="champ">
        <label for="verifier-code">Code de vérification</label>
        <div class="saisie">
          <InputText
            id="verifier-code"
            v-model="code"
            autofocus
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
            maxlength="50"
            placeholder="K7QF-2M9X"
            aria-describedby="verifier-aide"
            :invalid="Boolean(errors.code)"
            data-test="verifier-code"
            @update:model-value="retaper"
          />
          <Button
            label="Vérifier"
            icon="pi pi-check"
            type="submit"
            :loading="sending"
            data-test="verifier-envoyer"
          />
        </div>
        <small id="verifier-aide" class="sy-muted">
          Tapez le code écrit sous le bon, ou lisez son QR code avec un lecteur.
        </small>
      </div>
      <Message
        v-if="general || errors.code"
        severity="error"
        :closable="false"
        data-test="verifier-refus"
      >
        {{ [general, ...(errors.code ?? [])].filter(Boolean).join(' ') }}
      </Message>
      <template v-if="bon">
        <Message
          :severity="bon.statut === 'emis' ? 'success' : 'info'"
          :closable="false"
          data-test="verifier-trouve"
        >
          Ce code est celui du bon <strong>{{ bon.numero }}</strong
          >. Comparez ce qui suit avec le papier : tout doit être identique. {{ nombre }}
        </Message>
        <Message
          v-if="bon.statut === 'annule'"
          severity="error"
          :closable="false"
          data-test="verifier-annule"
        >
          Ce bon est annulé : il ne vaut plus rien.
        </Message>
        <Message
          v-else-if="bon.statut === 'utilise'"
          severity="warn"
          :closable="false"
          data-test="verifier-utilise"
        >
          Ce bon a déjà servi, pour des soins du
          {{ formatDate(bon.utilisation?.date_soins ?? bon.date_soins) }}.
        </Message>
        <Message
          v-else-if="bon.statut === 'facture'"
          severity="warn"
          :closable="false"
          data-test="verifier-facture"
        >
          Un prestataire a déjà facturé ce bon.
        </Message>
        <Message
          v-else-if="bon.expire"
          severity="warn"
          :closable="false"
          data-test="verifier-expire"
        >
          Ce bon n'est plus valable : son dernier jour était le {{ formatDate(bon.date_fin) }}.
        </Message>
        <BonPanel :bon="bon" />
      </template>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.saisie {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
}

.saisie .p-inputtext {
  flex: 1 1 12rem;
  min-width: 0;
}
</style>
