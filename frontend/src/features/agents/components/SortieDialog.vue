<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  corrigerSortie,
  enregistrerSortie,
  type Sortie,
  type SortieSaisie,
} from '@/features/agents/api/sortie'
import { ouvertLe } from '@/features/agents/components/engagement'
import { fetchMotifsSortie, type MotifSortie } from '@/features/referentiels/api/referentiels'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records an agent's exit, or corrects it while it is a draft or rejected (exit D1 to D5,
 * D14, D15). The reasons open on the last day are offered; the server checks every rule.
 */
const props = defineProps<{
  agentId: number
  /** The exit being corrected, or null. */
  sortie: Sortie | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [sortie: Sortie] }>()

const motifs = ref<MotifSortie[]>([])
const charge = ref(false)
const chargeErreur = ref<string | null>(null)
const form = reactive({
  motif: null as number | null,
  date_sortie: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const jour = computed(() =>
  form.date_sortie ? localDate(form.date_sortie) : localDate(new Date()),
)
// The reasons open on the day that apply to agents; an exit already recorded keeps showing
// its own (exit reasons 3.9, D6).
const motifsOfferts = computed(() =>
  motifs.value.filter((m) => ouvertLe(m, jour.value) && (m.agents || m.id === props.sortie?.motif)),
)
const motifChoisi = computed(() => motifs.value.find((m) => m.id === form.motif) ?? null)

async function charger() {
  if (charge.value) return
  try {
    motifs.value = await fetchMotifsSortie({ toutes: true })
    charge.value = true
  } catch (e) {
    chargeErreur.value = e instanceof Error ? e.message : String(e)
  }
}

watch(visible, async (open) => {
  if (!open) return
  const s = props.sortie
  form.motif = s?.motif ?? null
  form.date_sortie = parseDate(s?.date_sortie)
  form.reference_decision = s?.reference_decision ?? ''
  form.date_decision = parseDate(s?.date_decision)
  errors.value = {}
  general.value = null
  await charger()
})

function saisie(): SortieSaisie {
  return {
    motif: form.motif,
    date_sortie: form.date_sortie ? localDate(form.date_sortie) : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.sortie
      ? await corrigerSortie(props.agentId, props.sortie.id, saisie())
      : await enregistrerSortie(props.agentId, saisie())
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
    :header="sortie ? 'Corriger la sortie' : 'Enregistrer la sortie'"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="sortie-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Une fois validée et approuvée, l'agent est sorti à partir du lendemain de son dernier jour
        de service : il n'est plus payé, ne valide plus de saisies et son compte SyRH est fermé. Son
        dossier est conservé.
      </p>
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les motifs de sortie n'ont pas pu être chargés : {{ chargeErreur }}
      </Message>
      <div class="grille">
        <label class="field">
          <span>Motif</span>
          <Select
            v-model="form.motif"
            :options="motifsOfferts"
            option-value="id"
            option-label="nom"
            placeholder="Choisir un motif"
            :invalid="!!erreur('motif').length"
            data-test="so-motif"
          />
          <small v-for="m in erreur('motif')" :key="m" class="error">{{ m }}</small>
          <small v-if="motifChoisi" class="sy-muted" data-test="so-piece">
            Pièce exigée : {{ motifChoisi.type_document_libelle }}
          </small>
        </label>
        <label class="field">
          <span>Dernier jour de service</span>
          <DatePicker
            v-model="form.date_sortie"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_sortie').length"
            data-test="so-date"
          />
          <small v-for="m in erreur('date_sortie')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="so-reference"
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
            data-test="so-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="sortie-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="sortie-enregistrer"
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
