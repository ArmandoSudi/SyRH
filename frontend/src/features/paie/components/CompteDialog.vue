<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  corrigerCompte,
  retirerCompte,
  saisirCompte,
  type AgentCompte,
  type ComptesAgents,
} from '@/features/paie/api/comptes'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

// An agent's new account, or the correction of a rejected one, submitted on saving (bank transfer
// D1 to D5). A validated account never changes: the new one takes over from its date.
const props = defineProps<{
  agent: AgentCompte | null
  banques: ComptesAgents['banques']
}>()
const emit = defineEmits<{ close: []; fait: [texte: string] }>()

const form = reactive({ banque: null as number | null, numero: '', date: null as Date | null })
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const rejete = computed(() => props.agent?.saisie ?? null)

watch(
  () => props.agent,
  (agent) => {
    form.banque = agent?.saisie?.banque ?? null
    form.numero = agent?.saisie?.numero ?? ''
    form.date = agent?.saisie ? parseDate(agent.saisie.date_effet) : new Date()
    errors.value = {}
    general.value = null
  },
  { immediate: true },
)

const options = computed(() =>
  props.banques.map((b) => ({ id: b.id, libelle: `${b.nom} (${b.code})` })),
)

async function faire(appel: () => Promise<unknown>, texte: string) {
  if (sending.value) return
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    await appel()
    emit('fait', texte)
  } catch (e) {
    if (e instanceof ApiError) {
      const { agent, ...champs } = e.fieldErrors
      errors.value = champs
      general.value =
        [...(agent ?? []), ...messagesHorsChamps(e)].join(' ') ||
        (Object.keys(champs).length ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

const enregistrer = () =>
  faire(() => {
    const data = {
      banque: form.banque,
      numero: form.numero.trim(),
      date_effet: form.date ? localDate(form.date) : null,
    }
    return rejete.value
      ? corrigerCompte(rejete.value.id, data)
      : saisirCompte({ agent: props.agent!.agent, ...data })
  }, 'Compte soumis à la validation')

const retirer = () => faire(() => retirerCompte(rejete.value!.id), 'Saisie retirée')
</script>

<template>
  <Dialog
    :visible="agent !== null"
    modal
    :header="rejete ? 'Corriger le compte rejeté' : 'Nouveau compte bancaire'"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="compte-dialog"
    @update:visible="emit('close')"
  >
    <form v-if="agent" class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="compte-refus">
        {{ general }}
      </Message>
      <p>
        {{ agent.agent_nom }} <span class="sy-num">({{ agent.matricule }})</span>
      </p>
      <Message
        v-if="rejete?.motif"
        severity="warn"
        :closable="false"
        data-test="compte-motif-rejet"
      >
        Rejeté : « {{ rejete.motif }} »
      </Message>
      <p v-if="agent.compte" class="sy-muted" data-test="compte-remplace">
        Remplace {{ agent.compte.banque_nom }}, <span class="sy-num">{{ agent.compte.numero }}</span
        >, en vigueur depuis le {{ formatDate(agent.compte.date_effet) }}.
      </p>

      <div class="champ">
        <label for="compte-banque">Banque</label>
        <Select
          v-model="form.banque"
          input-id="compte-banque"
          :options="options"
          option-label="libelle"
          option-value="id"
          filter
          placeholder="Choisir une banque"
          empty-message="Aucune banque n'est ouverte."
          :invalid="Boolean(errors.banque)"
          data-test="compte-banque"
        />
        <small v-for="m in errors.banque" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="champ">
        <label for="compte-numero">Numéro de compte</label>
        <InputText
          id="compte-numero"
          v-model="form.numero"
          maxlength="40"
          autocomplete="off"
          :invalid="Boolean(errors.numero)"
          data-test="compte-numero"
        />
        <small v-for="m in errors.numero" :key="m" class="erreur" data-test="compte-erreur-numero">
          {{ m }}
        </small>
      </div>
      <div class="champ">
        <label for="compte-date">Payé sur ce compte à partir du</label>
        <DatePicker
          v-model="form.date"
          input-id="compte-date"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :show-on-focus="false"
          :invalid="Boolean(errors.date_effet)"
          data-test="compte-date"
        />
        <small v-for="m in errors.date_effet" :key="m" class="erreur">{{ m }}</small>
      </div>
      <p class="sy-muted note">
        Votre supérieur valide le compte avant tout virement. Un compte validé ne se corrige plus.
      </p>

      <div class="actions">
        <Button
          v-if="rejete"
          type="button"
          label="Retirer la saisie"
          icon="pi pi-trash"
          severity="danger"
          text
          :disabled="sending"
          class="retirer"
          data-test="compte-retirer"
          @click="retirer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="emit('close')" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          type="submit"
          :loading="sending"
          data-test="compte-soumettre"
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
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}

.retirer {
  margin-right: auto;
}
</style>
