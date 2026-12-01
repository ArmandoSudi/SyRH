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
  ajouterInterim,
  apercuTitulaire,
  corrigerInterim,
  type ApercuTitulaire,
  type InterimLigne,
  type InterimSaisie,
} from '@/features/agents/api/interims'
import { ouvertLe } from '@/features/agents/components/engagement'
import { arbreUnites } from '@/features/agents/components/unites'
import {
  fetchFonctions,
  fetchUnites,
  type Fonction,
  type Unite,
} from '@/features/referentiels/api/referentiels'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/** Chef de bureau and above (interims D2). */
const NIVEAU_RESPONSABILITE = 2

/**
 * Records an interim held by the agent, or corrects one while it is a draft or rejected
 * (interims D13, D14). Only posts of responsibility open on the first day are offered;
 * the replaced holder is read from the server once the post and the first day are
 * chosen, and computed again on save (D3).
 */
const props = defineProps<{
  agentId: number
  /** The row being corrected, or null for a new interim. */
  interim: InterimLigne | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [interim: InterimLigne] }>()

const toutesUnites = ref<Unite[]>([])
const toutesFonctions = ref<Fonction[]>([])
const charge = ref(false)
const chargeErreur = ref<string | null>(null)

const form = reactive({
  unite: null as number | null,
  fonction: null as number | null,
  date_debut: null as Date | null,
  date_fin: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)
const apercu = ref<ApercuTitulaire | null>(null)

const correction = computed(() => props.interim !== null)
const jour = computed(() => (form.date_debut ? localDate(form.date_debut) : localDate(new Date())))
const unites = computed(() =>
  arbreUnites(toutesUnites.value.filter((u) => ouvertLe(u, jour.value))),
)
const fonctions = computed(() =>
  toutesFonctions.value.filter(
    (f) => ouvertLe(f, jour.value) && (f.niveau_hierarchique ?? 0) >= NIVEAU_RESPONSABILITE,
  ),
)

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
  const i = props.interim
  form.unite = i?.unite ?? null
  form.fonction = i?.fonction ?? null
  form.date_debut = parseDate(i?.date_debut)
  form.date_fin = parseDate(i?.date_fin)
  form.reference_decision = i?.reference_decision ?? ''
  form.date_decision = parseDate(i?.date_decision)
  errors.value = {}
  general.value = null
  apercu.value = null
  await charger()
})

let demande = 0
watch(
  () => [visible.value, form.unite, form.fonction, form.date_debut] as const,
  async ([open, unite, fonction, debut]) => {
    apercu.value = null
    if (!open || !unite || !fonction || !debut) return
    const numero = ++demande
    try {
      const reponse = await apercuTitulaire(props.agentId, unite, fonction, localDate(debut))
      if (numero === demande) apercu.value = reponse
    } catch {
      // The preview is a help only: the server checks the post again on save.
    }
  },
)

function saisie(): InterimSaisie {
  return {
    unite: form.unite,
    fonction: form.fonction,
    date_debut: form.date_debut ? localDate(form.date_debut) : null,
    date_fin: form.date_fin ? localDate(form.date_fin) : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.interim
      ? await corrigerInterim(props.agentId, props.interim.id, saisie())
      : await ajouterInterim(props.agentId, saisie())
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
    :header="correction ? 'Corriger l\'intérim' : 'Nouvel intérim'"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="interim-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        L'agent assure l'intérim d'un poste de chef de bureau, de chef de service ou de directeur,
        du premier au dernier jour écrits sur la décision. Il garde son propre poste. Une fois
        validé, il valide les saisies à la place du titulaire remplacé pendant la période.
      </p>
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les unités et fonctions n'ont pas pu être chargées : {{ chargeErreur }}
      </Message>
      <div class="grille">
        <label class="field">
          <span>Premier jour</span>
          <DatePicker
            v-model="form.date_debut"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_debut').length"
            data-test="i-date-debut"
          />
          <small v-for="m in erreur('date_debut')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Dernier jour</span>
          <DatePicker
            v-model="form.date_fin"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :min-date="form.date_debut ?? undefined"
            :invalid="!!erreur('date_fin').length"
            data-test="i-date-fin"
          />
          <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Unité</span>
          <TreeSelect
            v-model="uniteSelection"
            :options="unites"
            selection-mode="single"
            filter
            placeholder="Choisir une unité"
            :invalid="!!erreur('unite').length"
            data-test="i-unite"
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
            data-test="i-fonction"
          />
          <small v-for="m in erreur('fonction')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <p v-if="apercu" class="titulaire" data-test="interim-titulaire">
        <template v-if="apercu.message">
          <i class="pi pi-exclamation-triangle" aria-hidden="true" /> {{ apercu.message }}
        </template>
        <template v-else-if="apercu.titulaire">
          Titulaire remplacé :
          <strong>{{ apercu.titulaire.nom }}</strong>
          <span class="sy-muted"> ({{ apercu.titulaire.matricule }})</span>
        </template>
        <template v-else>Poste vacant : aucun titulaire n'est remplacé.</template>
      </p>
      <div class="grille">
        <label class="field">
          <span>Référence de la décision</span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="i-reference"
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
            data-test="i-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="interim-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="interim-enregistrer"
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

.titulaire {
  padding: var(--sy-space-2) var(--sy-space-3);
  border-radius: var(--sy-radius-sm);
  background: var(--sy-surface-2);
  overflow-wrap: break-word;
}

.error {
  color: var(--sy-danger);
}
</style>
