<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'

import {
  ajouterAbsence,
  corrigerAbsence,
  formatDuree,
  type AbsenceFiche,
  type AbsenceSaisie,
} from '@/features/agents/api/absences'
import { fetchApercuConge, formatJours, type ApercuConge } from '@/features/agents/api/conges'
import {
  fetchApercuMaladie,
  fetchFinMaternite,
  type ApercuMaladie,
} from '@/features/agents/api/maladies'
import { listDocuments, uploadDocument, type Document } from '@/features/agents/api/documents'
import { attachDocument } from '@/features/agents/api/evenements'
import { ouvertLe } from '@/features/agents/components/engagement'
import { fetchTypesAbsence, type TypeAbsence } from '@/features/referentiels/api/referentiels'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { messagesErreur } from '@/features/validations/components/statuts'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records an absence, or corrects one while it is a draft or rejected (absences D1 to D7,
 * D15, D16): its type, first and last days, reason, and the piece its type asks for,
 * chosen among the agent's documents or uploaded. A draft may wait for its piece; a type
 * without validation needs it at once. A maternity leave takes its first day and the birth
 * dates, its last day comes from the server; a sick leave shows its cumul over 12 months
 * (maternity and sickness D4, D5, D10, D18). The server checks every rule.
 */
const props = defineProps<{
  agentId: number
  /** Maternity leave is offered for a woman only. */
  feminin: boolean
  /** The absence being corrected, or null. */
  absence: AbsenceFiche | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [absence: AbsenceFiche] }>()

const types = ref<TypeAbsence[]>([])
const documents = ref<Document[]>([])
const chargeErreur = ref<string | null>(null)

const form = reactive({
  type: null as number | null,
  date_debut: null as Date | null,
  date_fin: null as Date | null,
  motif: '',
  naissance_prevue: null as Date | null,
  naissance: null as Date | null,
  document: null as number | null,
  fichier: null as File | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)
const fichierInput = ref<HTMLInputElement | null>(null)

const titre = computed(() => (props.absence ? "Corriger l'absence" : 'Ajouter une absence'))
const jour = computed(() => localDate(form.date_debut ?? new Date()))
const typesOfferts = computed(() =>
  types.value.filter(
    (t) =>
      t.id === form.type ||
      (ouvertLe(t, jour.value) && (props.feminin || t.nature !== 'maternite')),
  ),
)
const typeChoisi = computed(() => types.value.find((t) => t.id === form.type) ?? null)
const maternite = computed(() => typeChoisi.value?.nature === 'maternite')
const pieceDuType = computed(() => typeChoisi.value?.type_document ?? null)
const documentsDuType = computed(() =>
  documents.value.filter((d) => d.type_document === pieceDuType.value && !d.retire),
)
const dejaJoints = computed(() => {
  const ids = new Set<number>()
  for (const piece of props.absence?.pieces ?? []) piece.documents.forEach((d) => ids.add(d.id))
  return ids
})
const duree = computed(() => {
  if (!form.date_debut || !form.date_fin) return null
  const jours = Math.round((form.date_fin.getTime() - form.date_debut.getTime()) / 86400000) + 1
  return jours > 0 ? jours : null
})
// The balance for a type counting against leave (annual leave D12, D15).
const apercu = ref<ApercuConge | null>(null)
let demande = 0

watch(
  () => [visible.value, typeChoisi.value?.compte_conge, form.date_debut, form.date_fin] as const,
  async ([open, compte, debut, fin]) => {
    const n = ++demande
    if (!open || !compte || !debut || !fin || fin < debut) {
      apercu.value = null
      return
    }
    try {
      const row = await fetchApercuConge(
        props.agentId,
        localDate(debut),
        localDate(fin),
        props.absence?.id,
      )
      if (n === demande) apercu.value = row
    } catch {
      if (n === demande) apercu.value = null
    }
  },
)

// The cumul for a sick leave (maternity and sickness D10).
const maladie = ref<ApercuMaladie | null>(null)
let demandeMaladie = 0

watch(
  () => [visible.value, typeChoisi.value, form.date_debut, form.date_fin] as const,
  async ([open, type, debut, fin]) => {
    const n = ++demandeMaladie
    if (!open || type?.nature !== 'maladie' || !debut || !fin || fin < debut) {
      maladie.value = null
      return
    }
    try {
      const row = await fetchApercuMaladie(
        props.agentId,
        type.id,
        localDate(debut),
        localDate(fin),
        props.absence?.id,
      )
      if (n === demandeMaladie) maladie.value = row
    } catch {
      if (n === demandeMaladie) maladie.value = null
    }
  },
)

// The last day of a maternity leave (maternity and sickness D4).
let demandeFin = 0

watch(
  () => [visible.value, typeChoisi.value, form.date_debut] as const,
  async ([open, type, debut], [, ancien]) => {
    const n = ++demandeFin
    if (!open) return
    if (type?.nature !== 'maternite') {
      if (ancien?.nature === 'maternite') form.date_fin = null // the last day was not chosen
      return
    }
    form.date_fin = null
    if (!debut) return
    try {
      const fin = await fetchFinMaternite(props.agentId, type.id, localDate(debut))
      if (n === demandeFin) form.date_fin = parseDate(fin)
    } catch {
      // The server sets it when the leave is saved.
    }
  },
)

const regle = computed(() => {
  const t = typeChoisi.value
  if (!t) return ''
  const parts = [t.effet_paie_libelle]
  if (t.duree_max) {
    const max = `${t.duree_max} ${t.unite_duree}`
    parts.push(t.nature === 'maternite' ? max : `${max} au plus`)
  }
  if (!t.avec_validation) parts.push('validée dès sa saisie')
  return parts.join(' · ')
})

watch(visible, async (open) => {
  if (!open) return
  const a = props.absence
  form.type = a?.type ?? null
  form.date_debut = parseDate(a?.date_debut)
  form.date_fin = parseDate(a?.date_fin)
  form.motif = a?.motif ?? ''
  form.naissance_prevue = parseDate(a?.naissance_prevue)
  form.naissance = parseDate(a?.naissance)
  form.document = null
  form.fichier = null
  if (fichierInput.value) fichierInput.value.value = ''
  errors.value = {}
  general.value = null
  chargeErreur.value = null
  try {
    const [rows, docs] = await Promise.all([
      types.value.length ? Promise.resolve(types.value) : fetchTypesAbsence({ toutes: true }),
      listDocuments(props.agentId),
    ])
    types.value = rows
    documents.value = docs
    form.document = documentsDuType.value.find((d) => dejaJoints.value.has(d.id))?.id ?? null
  } catch (e) {
    chargeErreur.value = e instanceof Error ? e.message : String(e)
  }
})

watch(pieceDuType, () => {
  if (!documentsDuType.value.some((d) => d.id === form.document)) form.document = null
})

function choisirFichier(event: Event) {
  const input = event.target as HTMLInputElement
  form.fichier = input.files?.[0] ?? null
  if (form.fichier) form.document = null
}

/** A birth date to send: none on another type than maternity (D5). */
const naissance = (jour: Date | null) => (maternite.value && jour ? localDate(jour) : null)

function saisie(): AbsenceSaisie {
  return {
    type: form.type,
    date_debut: form.date_debut ? localDate(form.date_debut) : null,
    date_fin: form.date_fin ? localDate(form.date_fin) : null,
    motif: form.motif.trim(),
    naissance_prevue: naissance(form.naissance_prevue),
    naissance: naissance(form.naissance),
  }
}

/** The piece's document id: the chosen one, or the file uploaded first. */
async function piece(): Promise<number | null> {
  if (form.fichier && pieceDuType.value) {
    let document: Document
    try {
      document = await uploadDocument(props.agentId, {
        type_document: pieceDuType.value,
        fichier: form.fichier,
        date_document: form.date_debut ? localDate(form.date_debut) : null,
      })
    } catch (e) {
      // The upload's refusals belong to the piece, whatever their field (type, file).
      throw new PieceRefusee(messagesErreur(e))
    }
    documents.value = [document, ...documents.value]
    form.document = document.id
    form.fichier = null
    if (fichierInput.value) fichierInput.value.value = ''
  }
  return pieceDuType.value ? form.document : null
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const documentId = await piece()
    let row: AbsenceFiche
    if (props.absence) {
      row = await corrigerAbsence(props.agentId, props.absence.id, saisie())
      if (documentId !== null && !dejaJoints.value.has(documentId)) {
        await attachDocument(props.agentId, { modele: 'absence', id: row.id }, documentId)
      }
    } else {
      row = await ajouterAbsence(props.agentId, {
        ...saisie(),
        documents: documentId !== null ? [documentId] : [],
      })
    }
    visible.value = false
    emit('enregistre', row)
  } catch (e) {
    if (e instanceof PieceRefusee) {
      errors.value = { documents: e.messages }
    } else if (e instanceof ApiError) {
      const { agent, __all__: tous, documents: pieces, fichier, ...champs } = e.fieldErrors
      errors.value = { ...champs, documents: [...(pieces ?? []), ...(fichier ?? [])] }
      const message = [...(agent ?? []), ...(tous ?? []), ...messagesHorsChamps(e)].join(' ')
      general.value =
        message || (Object.values(errors.value).some((m) => m.length) ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

const erreur = (champ: string) => errors.value[champ] ?? []

class PieceRefusee extends Error {
  constructor(readonly messages: string[]) {
    super(messages.join(' '))
  }
}
const libelleDocument = (d: Document) =>
  d.date_document ? `${d.nom_original} (${formatDate(d.date_document)})` : d.nom_original
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="absence-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <Message v-if="chargeErreur" severity="error" :closable="false">
        Les types d'absence ou les pièces n'ont pas pu être chargés : {{ chargeErreur }}
      </Message>
      <div class="grille">
        <label class="field large">
          <span>Type</span>
          <Select
            v-model="form.type"
            :options="typesOfferts"
            option-value="id"
            option-label="nom"
            placeholder="Choisir un type"
            :invalid="!!erreur('type').length"
            data-test="ab-type"
          />
          <small v-if="regle" class="sy-muted" data-test="ab-regle">{{ regle }}</small>
          <small v-for="m in erreur('type')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Premier jour</span>
          <DatePicker
            v-model="form.date_debut"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_debut').length"
            data-test="ab-debut"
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
            :disabled="maternite"
            :invalid="!!erreur('date_fin').length"
            data-test="ab-fin"
          />
          <small v-if="duree" class="sy-muted" data-test="ab-duree">{{ formatDuree(duree) }}</small>
          <small v-if="maternite" class="sy-muted" data-test="ab-fin-fixee">
            Fixé par SyRH d'après le premier jour.
          </small>
          <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
        </label>
        <div v-if="apercu" class="field large" data-test="ab-solde">
          <small class="sy-muted sy-num">
            {{ formatJours(apercu.jours) }} ouvrés<template v-if="apercu.solde_apres !== null">
              · solde après : {{ formatJours(apercu.solde_apres) }}</template
            >
          </small>
          <Message
            v-if="apercu.au_dela > 0"
            severity="warn"
            :closable="false"
            data-test="ab-au-dela"
          >
            Au-delà du solde ({{ formatJours(apercu.au_dela) }}) : approbation de la Direction RH
            requise.
          </Message>
        </div>
        <div v-if="maladie" class="field large" data-test="ab-maladie">
          <small class="sy-muted sy-num">
            Cumul de maladie sur 12 mois : {{ formatDuree(maladie.cumul) }} sur {{ maladie.limite }}
          </small>
          <Message
            v-if="maladie.au_dela > 0"
            severity="warn"
            :closable="false"
            data-test="ab-maladie-au-dela"
          >
            Au-delà de {{ maladie.limite_libelle }} de maladie ({{ formatDuree(maladie.au_dela) }})
            : approbation de la Direction RH requise.
          </Message>
        </div>
        <template v-if="maternite">
          <label class="field">
            <span>Naissance prévue (facultatif)</span>
            <DatePicker
              v-model="form.naissance_prevue"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              show-button-bar
              :invalid="!!erreur('naissance_prevue').length"
              data-test="ab-naissance-prevue"
            />
            <small v-for="m in erreur('naissance_prevue')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Date de naissance (facultatif)</span>
            <DatePicker
              v-model="form.naissance"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              show-button-bar
              :max-date="new Date()"
              :invalid="!!erreur('naissance').length"
              data-test="ab-naissance"
            />
            <small v-for="m in erreur('naissance')" :key="m" class="error">{{ m }}</small>
          </label>
        </template>
        <label class="field large">
          <span>Motif</span>
          <Textarea
            v-model="form.motif"
            rows="2"
            auto-resize
            :invalid="!!erreur('motif').length"
            data-test="ab-motif"
          />
          <small v-for="m in erreur('motif')" :key="m" class="error">{{ m }}</small>
        </label>
        <fieldset v-if="pieceDuType" class="field large piece" data-test="ab-piece">
          <legend>Pièce : {{ typeChoisi?.type_document_libelle }}</legend>
          <Select
            v-model="form.document"
            :options="documentsDuType"
            option-value="id"
            :option-label="libelleDocument"
            placeholder="Choisir dans le dossier de l'agent"
            show-clear
            :disabled="!!form.fichier"
            :invalid="!!erreur('documents').length"
            data-test="ab-document"
          />
          <label class="fichier">
            <span class="sy-muted">ou déposer le document :</span>
            <input
              ref="fichierInput"
              type="file"
              accept="application/pdf,image/jpeg,image/png"
              data-test="ab-fichier"
              @change="choisirFichier"
            />
          </label>
          <small v-if="typeChoisi?.avec_validation" class="sy-muted">
            Un brouillon peut attendre sa pièce ; elle est exigée pour le soumettre.
          </small>
          <small v-for="m in erreur('documents')" :key="m" class="error">{{ m }}</small>
        </fieldset>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="ab-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="absence-enregistrer"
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

.piece {
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-md);
  padding: var(--sy-space-2) var(--sy-space-3) var(--sy-space-3);
  margin: 0;
}

.piece legend {
  padding: 0 var(--sy-space-1);
}

.fichier {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.error {
  color: var(--sy-danger);
}
</style>
