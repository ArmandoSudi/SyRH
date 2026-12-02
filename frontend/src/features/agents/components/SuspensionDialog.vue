<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  ajouterSuspension,
  corrigerSuspension,
  type PeriodeSuspension,
  type SuspensionSaisie,
} from '@/features/agents/api/suspensions'
import { ouvertLe } from '@/features/agents/components/engagement'
import { fetchTypesSuspension, type TypeSuspension } from '@/features/referentiels/api/referentiels'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records a mise en disponibilité or a détachement, renews a period, or corrects one while
 * it is a draft or rejected (suspensions D3 to D7, D18, D19). A renewal keeps the type and
 * starts the day after the period it renews; the server checks every rule.
 */
const props = defineProps<{
  agentId: number
  /** The period being corrected, or null. */
  suspension: PeriodeSuspension | null
  /** The period being renewed, or null for a first period. */
  renouvelle: PeriodeSuspension | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [periode: PeriodeSuspension] }>()

const types = ref<TypeSuspension[]>([])
const charge = ref(false)
const chargeErreur = ref<string | null>(null)

const form = reactive({
  type_suspension: null as number | null,
  date_debut: null as Date | null,
  date_fin: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const renouvellement = computed(
  () => props.renouvelle !== null || (props.suspension?.renouvelle ?? null) !== null,
)
const titre = computed(() => {
  if (props.suspension) return 'Corriger la suspension'
  return props.renouvelle ? 'Renouveler la suspension' : 'Nouvelle suspension'
})
const jour = computed(() => (form.date_debut ? localDate(form.date_debut) : localDate(new Date())))
const typesOfferts = computed(() => types.value.filter((t) => ouvertLe(t, jour.value)))
const typeChoisi = computed(() => types.value.find((t) => t.id === form.type_suspension) ?? null)

/** "renouvellements sans limite", "aucun renouvellement", "1 renouvellement au plus"... */
function renouvellementsLibelle(n: number | null): string {
  if (n === null) return 'renouvellements sans limite'
  if (n === 0) return 'aucun renouvellement'
  return `${n} renouvellement${n > 1 ? 's' : ''} au plus`
}

function lendemain(iso: string): Date {
  const d = parseDate(iso)!
  d.setDate(d.getDate() + 1)
  return d
}

async function charger() {
  if (charge.value) return
  try {
    types.value = await fetchTypesSuspension({ toutes: true })
    charge.value = true
  } catch (e) {
    chargeErreur.value = e instanceof Error ? e.message : String(e)
  }
}

watch(visible, async (open) => {
  if (!open) return
  const s = props.suspension
  const r = props.renouvelle
  form.type_suspension = s?.type_suspension ?? r?.type_suspension ?? null
  form.date_debut = s ? parseDate(s.date_debut) : r ? lendemain(r.date_fin) : null
  form.date_fin = parseDate(s?.date_fin)
  form.reference_decision = s?.reference_decision ?? ''
  form.date_decision = parseDate(s?.date_decision)
  errors.value = {}
  general.value = null
  await charger()
})

function saisie(): SuspensionSaisie {
  return {
    type_suspension: form.type_suspension,
    date_debut: form.date_debut ? localDate(form.date_debut) : null,
    date_fin: form.date_fin ? localDate(form.date_fin) : null,
    renouvelle: props.suspension ? props.suspension.renouvelle : (props.renouvelle?.id ?? null),
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.suspension
      ? await corrigerSuspension(props.agentId, props.suspension.id, saisie())
      : await ajouterSuspension(props.agentId, saisie())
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
    data-test="suspension-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Pendant la suspension, l'agent et ses dépendants ne bénéficient d'aucun avantage de l'ARPTC.
        Elle dure jusqu'à la reprise de service, même après la date de fin prévue.
      </p>
      <p v-if="renouvelle" data-test="suspension-renouvelle">
        Renouvellement de la période du
        <strong
          >{{ formatDate(renouvelle.date_debut) }} au {{ formatDate(renouvelle.date_fin) }}</strong
        >
      </p>
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les types de suspension n'ont pas pu être chargés : {{ chargeErreur }}
      </Message>
      <div class="grille">
        <label class="field">
          <span>Type</span>
          <Select
            v-model="form.type_suspension"
            :options="typesOfferts"
            option-value="id"
            option-label="nom"
            placeholder="Choisir un type"
            :disabled="renouvellement"
            :invalid="!!erreur('type_suspension').length"
            data-test="s-type"
          />
          <small v-for="m in erreur('type_suspension')" :key="m" class="error">{{ m }}</small>
          <small v-if="typeChoisi" class="sy-muted" data-test="s-regles">
            {{
              typeChoisi.duree_max_mois === null
                ? 'Durée fixée par la décision'
                : `${typeChoisi.duree_max_mois} mois au plus par période`
            }}, {{ renouvellementsLibelle(typeChoisi.renouvellements_max) }}.
          </small>
        </label>
        <span />
        <label class="field">
          <span>Premier jour</span>
          <DatePicker
            v-model="form.date_debut"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_debut').length"
            data-test="s-date-debut"
          />
          <small v-for="m in erreur('date_debut')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Dernier jour prévu</span>
          <DatePicker
            v-model="form.date_fin"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :min-date="form.date_debut ?? undefined"
            :invalid="!!erreur('date_fin').length"
            data-test="s-date-fin"
          />
          <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="s-reference"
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
            data-test="s-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message
        v-if="erreur('renouvelle').length"
        severity="error"
        :closable="false"
        data-test="suspension-renouvellement-erreur"
      >
        {{ erreur('renouvelle').join(' ') }}
      </Message>
      <Message v-if="general" severity="error" :closable="false" data-test="suspension-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="suspension-enregistrer"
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
