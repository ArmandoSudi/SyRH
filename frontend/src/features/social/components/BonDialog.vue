<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'

import { fetchAgent, searchAgents, type AgentResume } from '@/features/agents/api/agents'
import { agentLibelle } from '@/features/agents/components/documents'
import {
  corrigerUrgence,
  emettreBon,
  fetchCouverture,
  fetchValidite,
  saisirUrgence,
  sousConvention,
  type Bon,
  type Couverture,
  type Personne,
  type TypeSoin,
} from '@/features/social/api/bons'
import type { Prestataire } from '@/features/social/api/prestataires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'

import { useEnvoi } from '@/shared/forms/useEnvoi'

/**
 * A voucher issued today (care vouchers D24), an emergency's after the care (D25), or the correction
 * of a rejected one (D16). It offers what the server accepts on the day; the server decides.
 */
const props = defineProps<{
  urgence: boolean
  /** The rejected emergency to correct, or null. */
  bon: Bon | null
  prestataires: Prestataire[]
  types: TypeSoin[]
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string, id: number] }>()

/** The text while it is typed, then the agent chosen. */
const choix = ref<AgentResume | string | null>(null)
const agent = computed(() => (typeof choix.value === 'object' ? choix.value : null))
const dateSoins = ref<Date | null>(null)
const personne = ref<string | null>(null)
const prestataire = ref<number | null>(null)
const typeSoin = ref<number | null>(null)
const motif = ref('')
const aujourdhui = ref(new Date())
const { errors, general, sending, effacer, envoyer } = useEnvoi()

const cle = (p: Pick<Personne, 'lien' | 'id'>) => `${p.lien}:${p.id}`
const beneficiaireDe = (b: Bon) => cle({ lien: b.lien, id: b.conjoint ?? b.enfant ?? b.agent })

let ouverture = 0
watch(
  visible,
  async (ouvert) => {
    const n = ++ouverture
    if (!ouvert) return
    effacer()
    const b = props.bon
    aujourdhui.value = new Date()
    choix.value = null
    personne.value = b ? beneficiaireDe(b) : null
    dateSoins.value = parseDate(b?.date_soins)
    prestataire.value = b?.prestataire ?? null
    typeSoin.value = b?.type_soin ?? null
    motif.value = b?.motif ?? ''
    if (!b) return
    try {
      const lu = await fetchAgent(b.agent)
      if (n === ouverture) choix.value = lu
    } catch (e) {
      if (n === ouverture) general.value = messagesErreur(e).join(' ')
    }
  },
  { immediate: true },
)

const suggestions = ref<AgentResume[]>([])
let recherche = 0
async function complete(event: AutoCompleteCompleteEvent) {
  const call = ++recherche
  try {
    const page = await searchAgents({ q: event.query, taille: 20 })
    if (call === recherche) suggestions.value = page.results
  } catch {
    if (call === recherche) suggestions.value = []
  }
}

/** The day the rights are read on: today, or the day of the care once known (D9). */
const jour = computed(() => {
  if (!props.urgence) return localDate(aujourdhui.value)
  return dateSoins.value && localDate(dateSoins.value)
})

const couverture = ref<Couverture | null>(null)
let lecture = 0
watch(
  () => [visible.value, agent.value?.id, jour.value] as const,
  async ([ouvert, id, leJour]) => {
    const n = ++lecture
    couverture.value = null
    if (!ouvert || !id || !leJour) return
    try {
      const lue = await fetchCouverture(id, leJour)
      if (n !== lecture) return
      couverture.value = lue
      const couverts = lue.personnes.filter((p) => !p.refus)
      if (!couverts.some((p) => cle(p) === personne.value))
        personne.value = couverts[0] ? cle(couverts[0]) : null
    } catch (e) {
      if (n === lecture) general.value = messagesErreur(e).join(' ')
    }
  },
  { immediate: true },
)
const beneficiaires = computed(() =>
  (couverture.value?.personnes ?? [])
    .filter((p) => !p.refus)
    .map((p) => ({
      value: cle(p),
      label: `${p.nom} — ${p.lien_libelle}, né(e) le ${formatDate(p.naissance)}`,
    })),
)
/** The dependants who are not covered, when the agent is. */
const exclus = computed(() =>
  couverture.value?.refus ? [] : (couverture.value?.personnes ?? []).filter((p) => p.refus),
)

const prestatairesDuJour = computed(() => {
  const leJour = jour.value
  if (!leJour) return []
  return props.prestataires
    .filter((p) => sousConvention(p, leJour))
    .map((p) => ({ value: p.id, label: `${p.nom} — ${p.type_libelle}, ${p.ville}` }))
})
watch(prestatairesDuJour, (offerts) => {
  if (jour.value && prestataire.value && !offerts.some((p) => p.value === prestataire.value))
    prestataire.value = null
})
const typesOfferts = computed(() =>
  props.types.filter((t) => t.propose || t.id === props.bon?.type_soin),
)

const qui = computed(() => {
  const [lien, id] = personne.value?.split(':') ?? []
  return {
    agent: agent.value?.id ?? null,
    conjoint: lien === 'conjoint' ? Number(id) : null,
    enfant: lien === 'enfant' ? Number(id) : null,
    prestataire: prestataire.value,
  }
})
const validite = ref<{ fin: string; raison: string } | null>(null)
let calcul = 0
watch(
  () => [visible.value, couverture.value, personne.value, prestataire.value] as const,
  async ([ouvert, lue, choisie, chez]) => {
    const n = ++calcul
    validite.value = null
    if (!ouvert || props.urgence || !lue || !choisie || !chez) return
    try {
      const recue = await fetchValidite(qui.value)
      if (n === calcul) validite.value = recue
    } catch (e) {
      if (n === calcul) general.value = messagesErreur(e).join(' ')
    }
  },
)

async function enregistrer() {
  const base = { ...qui.value, type_soin: typeSoin.value }
  const urgent = { ...base, date_soins: jour.value, motif: motif.value.trim() }
  let recu: Bon | null = null
  const fait = await envoyer(async () => {
    if (props.bon) recu = await corrigerUrgence(props.bon.id, urgent)
    else recu = props.urgence ? await saisirUrgence(urgent) : await emettreBon(base)
  })
  if (!fait || !recu) return
  const { id, numero } = recu as Bon
  visible.value = false
  emit('fait', props.urgence ? `Bon ${numero} soumis.` : `Bon ${numero} émis.`, id)
}

const titre = computed(() => {
  if (props.bon) return `Corriger le bon ${props.bon.numero}`
  return props.urgence ? "Bon d'urgence" : 'Nouveau bon de soins'
})
const action = computed(() => (props.urgence ? 'Soumettre' : 'Émettre le bon'))
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :draggable="false"
    :style="{ width: '38rem' }"
    :breakpoints="{ '680px': '94vw' }"
    data-test="bon-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <p v-if="urgence" class="sy-muted note">
        Pour des soins déjà reçus. Le bon compte une fois validé par votre supérieur.
      </p>
      <Message v-if="general" severity="error" :closable="false" data-test="bon-refus">
        {{ general }}
      </Message>

      <div v-if="urgence" class="champ">
        <label for="bon-date-soins">Jour des soins</label>
        <DatePicker
          v-model="dateSoins"
          input-id="bon-date-soins"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :max-date="aujourdhui"
          :invalid="Boolean(errors.date_soins)"
          data-test="bon-date-soins"
        />
        <small v-for="m in errors.date_soins" :key="m" class="erreur">{{ m }}</small>
      </div>

      <div class="champ">
        <label for="bon-agent">Agent</label>
        <AutoComplete
          v-model="choix"
          input-id="bon-agent"
          fluid
          force-selection
          :suggestions="suggestions"
          :option-label="agentLibelle"
          placeholder="Matricule ou nom"
          empty-search-message="Aucun agent trouvé."
          :invalid="Boolean(errors.agent)"
          data-test="bon-agent"
          @complete="complete"
        />
        <small v-for="m in errors.agent" :key="m" class="erreur">{{ m }}</small>
        <small v-if="urgence && agent && !jour" class="sy-muted">
          Indiquez le jour des soins pour savoir qui était couvert.
        </small>
      </div>

      <Message
        v-if="couverture?.refus"
        severity="warn"
        :closable="false"
        data-test="bon-non-couvert"
      >
        {{ agent?.nom }} n'est pas couvert(e). {{ couverture.refus }}
      </Message>
      <div v-else-if="couverture" class="champ">
        <label for="bon-beneficiaire">Bénéficiaire</label>
        <Select
          v-model="personne"
          label-id="bon-beneficiaire"
          aria-label="Bénéficiaire"
          :options="beneficiaires"
          option-label="label"
          option-value="value"
          placeholder="Choisir le bénéficiaire"
          :invalid="Boolean(errors.beneficiaire)"
          data-test="bon-beneficiaire"
        />
        <ul v-if="exclus.length" class="exclus sy-muted note" data-test="bon-exclus">
          <li v-for="p in exclus" :key="cle(p)">{{ p.nom }} : {{ p.refus }}</li>
        </ul>
      </div>
      <small v-for="m in errors.beneficiaire" :key="m" class="erreur">{{ m }}</small>

      <div class="paire">
        <div class="champ">
          <label for="bon-prestataire">Prestataire</label>
          <Select
            v-model="prestataire"
            label-id="bon-prestataire"
            aria-label="Prestataire"
            :options="prestatairesDuJour"
            option-label="label"
            option-value="value"
            filter
            placeholder="Choisir le prestataire"
            :empty-message="
              jour ? 'Aucun prestataire sous convention ce jour.' : 'Indiquez le jour des soins.'
            "
            :invalid="Boolean(errors.prestataire)"
            data-test="bon-prestataire"
          />
          <small v-for="m in errors.prestataire" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="bon-type">Type de soin</label>
          <Select
            v-model="typeSoin"
            label-id="bon-type"
            aria-label="Type de soin"
            :options="typesOfferts"
            option-label="nom"
            option-value="id"
            placeholder="Choisir le type de soin"
            :invalid="Boolean(errors.type_soin)"
            data-test="bon-type"
          />
          <small v-for="m in errors.type_soin" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>

      <div v-if="urgence" class="champ">
        <label for="bon-motif">Motif de l'urgence</label>
        <Textarea
          id="bon-motif"
          v-model="motif"
          rows="2"
          maxlength="255"
          :invalid="Boolean(errors.motif)"
          data-test="bon-motif"
        />
        <small v-for="m in errors.motif" :key="m" class="erreur">{{ m }}</small>
      </div>
      <Message v-if="validite" severity="info" :closable="false" data-test="bon-validite">
        <span
          >Valable jusqu'au <strong>{{ formatDate(validite.fin) }}</strong
          >. {{ validite.raison }}</span
        >
      </Message>

      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          :label="action"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          :disabled="Boolean(couverture?.refus)"
          data-test="bon-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.champ :deep(.p-select) {
  width: 100%;
  min-width: 0;
}

.exclus {
  margin: 0;
  padding-left: var(--sy-space-4);
}
</style>
