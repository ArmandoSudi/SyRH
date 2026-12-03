<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'

import {
  ajouterDistinction,
  corrigerDistinction,
  type Distinction,
  type DistinctionSaisie,
} from '@/features/agents/api/sanctions'
import { ouvertLe } from '@/features/agents/components/engagement'
import {
  fetchTypesDistinction,
  type TypeDistinction,
} from '@/features/referentiels/api/referentiels'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records a distinction or corrects one while it is a draft or rejected (sanctions and
 * distinctions D5 to D8, D15). A type with an amount asks for it, in Congolese francs.
 */
const props = defineProps<{
  agentId: number
  /** The distinction being corrected, or null. */
  distinction: Distinction | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [distinction: Distinction] }>()

const types = ref<TypeDistinction[]>([])
const charge = ref(false)
const chargeErreur = ref<string | null>(null)

const form = reactive({
  type: null as number | null,
  date_effet: null as Date | null,
  motif: '',
  montant: null as number | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const titre = computed(() =>
  props.distinction ? 'Corriger la distinction' : 'Nouvelle distinction',
)
const jour = computed(() => localDate(form.date_effet ?? new Date()))
const typesOfferts = computed(() =>
  types.value.filter((t) => ouvertLe(t, jour.value) || t.id === form.type),
)
const typeChoisi = computed(() => types.value.find((t) => t.id === form.type) ?? null)

async function charger() {
  if (charge.value) return
  try {
    types.value = await fetchTypesDistinction({ toutes: true })
    charge.value = true
  } catch (e) {
    chargeErreur.value = e instanceof Error ? e.message : String(e)
  }
}

watch(visible, async (open) => {
  if (!open) return
  const d = props.distinction
  form.type = d?.type ?? null
  form.date_effet = parseDate(d?.date_effet)
  form.motif = d?.motif ?? ''
  form.montant = d?.montant ?? null
  form.reference_decision = d?.reference_decision ?? ''
  form.date_decision = parseDate(d?.date_decision)
  errors.value = {}
  general.value = null
  await charger()
})

/** The amount is sent only when the type asks for it (D6). */
function saisie(): DistinctionSaisie {
  return {
    type: form.type,
    date_effet: form.date_effet ? localDate(form.date_effet) : null,
    motif: form.motif.trim(),
    montant: typeChoisi.value?.montant ? form.montant : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.distinction
      ? await corrigerDistinction(props.agentId, props.distinction.id, saisie())
      : await ajouterDistinction(props.agentId, saisie())
    visible.value = false
    emit('enregistre', row)
  } catch (e) {
    if (e instanceof ApiError) {
      const { agent, __all__: tous, ...champs } = e.fieldErrors
      errors.value = champs
      const message = [...(agent ?? []), ...(tous ?? []), ...messagesHorsChamps(e)].join(' ')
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
    :header="titre"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="distinction-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Une somme accordée avec la distinction sera versée par la paie une fois la distinction
        validée.
      </p>
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les types de distinction n'ont pas pu être chargés : {{ chargeErreur }}
      </Message>
      <div class="grille">
        <label class="field">
          <span>Type</span>
          <Select
            v-model="form.type"
            :options="typesOfferts"
            option-value="id"
            option-label="nom"
            placeholder="Choisir un type"
            :invalid="!!erreur('type').length"
            data-test="di-type"
          />
          <small v-for="m in erreur('type')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Date</span>
          <DatePicker
            v-model="form.date_effet"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_effet').length"
            data-test="di-date-effet"
          />
          <small v-for="m in erreur('date_effet')" :key="m" class="error">{{ m }}</small>
        </label>
        <label v-if="typeChoisi?.montant" class="field">
          <span>Montant (FC)</span>
          <InputNumber
            v-model="form.montant"
            :min="1"
            locale="fr-FR"
            suffix=" FC"
            :invalid="!!erreur('montant').length"
            data-test="di-montant"
          />
          <small v-for="m in erreur('montant')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field large">
          <span>Motif</span>
          <Textarea
            v-model="form.motif"
            rows="2"
            auto-resize
            :invalid="!!erreur('motif').length"
            data-test="di-motif"
          />
          <small v-for="m in erreur('motif')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="di-reference"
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
            data-test="di-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="di-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="distinction-enregistrer"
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

.large {
  grid-column: 1 / -1;
}

.error {
  color: var(--sy-danger);
}
</style>
