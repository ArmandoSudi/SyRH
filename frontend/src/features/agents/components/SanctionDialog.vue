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
  ajouterSanction,
  corrigerSanction,
  type Sanction,
  type SanctionSaisie,
} from '@/features/agents/api/sanctions'
import { ouvertLe } from '@/features/agents/components/engagement'
import { fetchTypesSanction, type TypeSanction } from '@/features/referentiels/api/referentiels'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records a disciplinary sanction or corrects one while it is a draft or rejected
 * (sanctions and distinctions D4 to D8, D15). The type says which fields are asked: a
 * deduction's rate and months, a mise à pied's last day. The server checks every rule.
 */
const props = defineProps<{
  agentId: number
  /** The sanction being corrected, or null. */
  sanction: Sanction | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [sanction: Sanction] }>()

const types = ref<TypeSanction[]>([])
const charge = ref(false)
const chargeErreur = ref<string | null>(null)

const form = reactive({
  type: null as number | null,
  date_effet: null as Date | null,
  motif: '',
  taux_retenue: null as number | null,
  mois_retenue: null as number | null,
  date_fin: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const titre = computed(() => (props.sanction ? 'Corriger la sanction' : 'Nouvelle sanction'))
const jour = computed(() => localDate(form.date_effet ?? new Date()))
const typesOfferts = computed(() =>
  types.value.filter((t) => ouvertLe(t, jour.value) || t.id === form.type),
)
const typeChoisi = computed(() => types.value.find((t) => t.id === form.type) ?? null)

async function charger() {
  if (charge.value) return
  try {
    types.value = await fetchTypesSanction({ toutes: true })
    charge.value = true
  } catch (e) {
    chargeErreur.value = e instanceof Error ? e.message : String(e)
  }
}

watch(visible, async (open) => {
  if (!open) return
  const s = props.sanction
  form.type = s?.type ?? null
  form.date_effet = parseDate(s?.date_effet)
  form.motif = s?.motif ?? ''
  form.taux_retenue = s?.taux_retenue ?? null
  form.mois_retenue = s?.mois_retenue ?? null
  form.date_fin = parseDate(s?.date_fin)
  form.reference_decision = s?.reference_decision ?? ''
  form.date_decision = parseDate(s?.date_decision)
  errors.value = {}
  general.value = null
  await charger()
})

/** Only the fields the type asks for are sent (D6). */
function saisie(): SanctionSaisie {
  const t = typeChoisi.value
  return {
    type: form.type,
    date_effet: form.date_effet ? localDate(form.date_effet) : null,
    motif: form.motif.trim(),
    taux_retenue: t?.retenue ? form.taux_retenue : null,
    mois_retenue: t?.retenue ? form.mois_retenue : null,
    date_fin: t?.datee && form.date_fin ? localDate(form.date_fin) : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.sanction
      ? await corrigerSanction(props.agentId, props.sanction.id, saisie())
      : await ajouterSanction(props.agentId, saisie())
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
    data-test="sanction-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Une mise à pied ne change pas la position de l'agent ; une retenue sera appliquée par la
        paie une fois la sanction validée.
      </p>
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les types de sanction n'ont pas pu être chargés : {{ chargeErreur }}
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
            data-test="sa-type"
          />
          <small v-for="m in erreur('type')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Date d'effet</span>
          <DatePicker
            v-model="form.date_effet"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_effet').length"
            data-test="sa-date-effet"
          />
          <small v-for="m in erreur('date_effet')" :key="m" class="error">{{ m }}</small>
        </label>
        <label v-if="typeChoisi?.datee" class="field">
          <span>Dernier jour</span>
          <DatePicker
            v-model="form.date_fin"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :min-date="form.date_effet ?? undefined"
            :invalid="!!erreur('date_fin').length"
            data-test="sa-date-fin"
          />
          <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
        </label>
        <label v-if="typeChoisi?.retenue" class="field">
          <span>Retenue (%)</span>
          <InputNumber
            v-model="form.taux_retenue"
            :min="1"
            :max="100"
            suffix=" %"
            :invalid="!!erreur('taux_retenue').length"
            data-test="sa-taux"
          />
          <small v-for="m in erreur('taux_retenue')" :key="m" class="error">{{ m }}</small>
        </label>
        <label v-if="typeChoisi?.retenue" class="field">
          <span>Durée de la retenue (mois)</span>
          <InputNumber
            v-model="form.mois_retenue"
            :min="1"
            :max="12"
            :invalid="!!erreur('mois_retenue').length"
            data-test="sa-mois"
          />
          <small v-for="m in erreur('mois_retenue')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field large">
          <span>Motif</span>
          <Textarea
            v-model="form.motif"
            rows="2"
            auto-resize
            :invalid="!!erreur('motif').length"
            data-test="sa-motif"
          />
          <small v-for="m in erreur('motif')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="sa-reference"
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
            data-test="sa-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="sa-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="sanction-enregistrer"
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
