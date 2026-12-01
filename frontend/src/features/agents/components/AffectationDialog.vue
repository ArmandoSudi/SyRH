<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import TreeSelect from 'primevue/treeselect'

import {
  ajouterAffectation,
  corrigerAffectation,
  type AffectationHistorique,
  type AffectationPrecedente,
  type AffectationSaisie,
} from '@/features/agents/api/affectations'
import { ouvertLe } from '@/features/agents/components/engagement'
import { arbreUnites } from '@/features/agents/components/unites'
import {
  fetchFonctions,
  fetchUnites,
  type Fonction,
  type Unite,
} from '@/features/referentiels/api/referentiels'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records a transfer or a function change, or corrects one while it is a draft or
 * rejected (transfers D2, D13, D14). Units and functions open on the effective date are
 * offered; the server checks every rule, the post's holder included, and its messages
 * show under each field.
 */
const props = defineProps<{
  agentId: number
  /** The row being corrected, or null for a new change. */
  affectation: AffectationHistorique | null
  /** The post the change follows. */
  precedent: AffectationPrecedente | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [affectation: AffectationHistorique] }>()

const toutesUnites = ref<Unite[]>([])
const toutesFonctions = ref<Fonction[]>([])
const charge = ref(false)
const chargeErreur = ref<string | null>(null)

const form = reactive({
  unite: null as number | null,
  fonction: null as number | null,
  date_effet: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const correction = computed(() => props.affectation !== null)
const jour = computed(() => (form.date_effet ? localDate(form.date_effet) : localDate(new Date())))
const unites = computed(() =>
  arbreUnites(toutesUnites.value.filter((u) => ouvertLe(u, jour.value))),
)
const fonctions = computed(() => toutesFonctions.value.filter((f) => ouvertLe(f, jour.value)))

const uniteSelection = computed({
  get: () => (form.unite ? { [String(form.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : undefined
    form.unite = key ? Number(key) : null
  },
})

async function charger() {
  if (charge.value) return
  try {
    const [u, f] = await Promise.all([
      fetchUnites({ toutes: true }),
      fetchFonctions({ toutes: true }),
    ])
    toutesUnites.value = u
    toutesFonctions.value = f
    charge.value = true
  } catch (e) {
    chargeErreur.value = e instanceof Error ? e.message : String(e)
  }
}

watch(visible, async (open) => {
  if (!open) return
  const a = props.affectation
  form.unite = a?.unite ?? props.precedent?.unite ?? null
  form.fonction = a?.fonction ?? props.precedent?.fonction ?? null
  form.date_effet = parseDate(a?.date_effet)
  form.reference_decision = a?.reference_decision ?? ''
  form.date_decision = parseDate(a?.date_decision)
  errors.value = {}
  general.value = null
  await charger()
})

function saisie(): AffectationSaisie {
  return {
    unite: form.unite,
    fonction: form.fonction,
    date_effet: form.date_effet ? localDate(form.date_effet) : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.affectation
      ? await corrigerAffectation(props.agentId, props.affectation.id, saisie())
      : await ajouterAffectation(props.agentId, saisie())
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
    :header="correction ? 'Corriger l\'affectation' : 'Nouvelle affectation'"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="affectation-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Une mutation change l'unité, un changement de fonction la fonction, ou les deux. La nouvelle
        affectation entre en vigueur à sa date d'effet une fois validée, la décision jointe.
      </p>
      <p v-if="precedent" data-test="affectation-precedente">
        Poste précédent :
        <strong>{{ precedent.unite_code }} · {{ precedent.fonction_nom }}</strong
        >, depuis le
        {{ formatDate(precedent.date_effet) }}
      </p>
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les unités et fonctions n'ont pas pu être chargées : {{ chargeErreur }}
      </Message>
      <div class="grille">
        <label class="field">
          <span>Date d'effet</span>
          <DatePicker
            v-model="form.date_effet"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_effet').length"
            data-test="a-date-effet"
          />
          <small v-for="m in erreur('date_effet')" :key="m" class="error">{{ m }}</small>
        </label>
        <span />
        <label class="field">
          <span>Unité</span>
          <TreeSelect
            v-model="uniteSelection"
            :options="unites"
            selection-mode="single"
            filter
            placeholder="Choisir une unité"
            :invalid="!!erreur('unite').length"
            data-test="a-unite"
          />
          <small v-for="m in erreur('unite')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Fonction</span>
          <Select
            v-model="form.fonction"
            :options="fonctions"
            option-value="id"
            option-label="nom"
            filter
            placeholder="Choisir une fonction"
            :invalid="!!erreur('fonction').length"
            data-test="a-fonction"
          />
          <small v-for="m in erreur('fonction')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="a-reference"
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
            data-test="a-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="affectation-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="affectation-enregistrer"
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
