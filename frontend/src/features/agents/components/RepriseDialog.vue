<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import {
  ajouterReprise,
  corrigerReprise,
  type PeriodeSuspension,
  type Reprise,
  type RepriseSaisie,
} from '@/features/agents/api/suspensions'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records the reprise de service that ends a suspension, or corrects it while it is a
 * draft or rejected (suspensions D8, D18). It attaches to the latest period of the chain.
 */
const props = defineProps<{
  agentId: number
  /** The latest period of the suspension that ends. */
  periode: PeriodeSuspension | null
  /** The reprise being corrected, or null. */
  reprise: Reprise | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [reprise: Reprise] }>()

const form = reactive({
  date_reprise: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)
const correction = computed(() => props.reprise !== null)

watch(visible, (open) => {
  if (!open) return
  form.date_reprise = parseDate(props.reprise?.date_reprise)
  form.reference_decision = props.reprise?.reference_decision ?? ''
  form.date_decision = parseDate(props.reprise?.date_decision)
  errors.value = {}
  general.value = null
})

function saisie(): RepriseSaisie {
  return {
    suspension: props.reprise?.suspension ?? props.periode?.id ?? null,
    date_reprise: form.date_reprise ? localDate(form.date_reprise) : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.reprise
      ? await corrigerReprise(props.agentId, props.reprise.id, saisie())
      : await ajouterReprise(props.agentId, saisie())
    visible.value = false
    emit('enregistre', row)
  } catch (e) {
    if (e instanceof ApiError) {
      const { suspension, agent, __all__: tous, ...champs } = e.fieldErrors
      errors.value = champs
      const message = [
        ...(suspension ?? []),
        ...(agent ?? []),
        ...(tous ?? []),
        ...messagesHorsChamps(e),
      ].join(' ')
      general.value = message || (Object.keys(champs).length ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

const erreur = (champ: string) => errors.value[champ] ?? []
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="correction ? 'Corriger la reprise de service' : 'Reprise de service'"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="reprise-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p v-if="periode" data-test="reprise-periode">
        Fin de la suspension ({{ periode.type_nom }}) : période du
        <strong>{{ formatDate(periode.date_debut) }} au {{ formatDate(periode.date_fin) }}</strong
        >. L'agent est de nouveau en activité à la date de reprise, une fois validée.
      </p>
      <div class="grille">
        <label class="field">
          <span>Date de reprise</span>
          <DatePicker
            v-model="form.date_reprise"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_reprise').length"
            data-test="r-date"
          />
          <small v-for="m in erreur('date_reprise')" :key="m" class="error">{{ m }}</small>
        </label>
        <span />
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="r-reference"
          />
          <small v-for="m in erreur('reference_decision')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Date de la décision</span>
          <DatePicker
            v-model="form.date_decision"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :max-date="new Date()"
            :invalid="!!erreur('date_decision').length"
            data-test="r-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="reprise-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="reprise-enregistrer"
        @click="enregistrer"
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

.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.error {
  color: var(--sy-danger);
}
</style>
