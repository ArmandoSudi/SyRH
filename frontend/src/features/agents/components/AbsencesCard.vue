<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'

import {
  annulerAbsence,
  formatDuree,
  listAbsences,
  raccourcirAbsence,
  type AbsenceFiche,
  type StatutAbsence,
} from '@/features/agents/api/absences'
import { documentUrl } from '@/features/agents/api/documents'
import AbsenceDialog from '@/features/agents/components/AbsenceDialog.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import { soumettre } from '@/features/validations/api/validations'
import {
  messagesErreur,
  modifiable,
  statutOperationSeverity,
} from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/**
 * The « Absences » section of the agent's fiche (absences D16): the agent's absences,
 * newest first, with their type, days, length, status and piece. Administration du
 * personnel adds them, corrects a draft, submits it, cancels or shortens a validated one;
 * everyone who reads the file reads them.
 */
const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{ change: [] }>()

const auth = useAuthStore()
const toast = useToast()
const route = useRoute()
const validations = useValidationsStore()

const absences = ref<AbsenceFiche[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

const peutAjouter = computed(() => auth.can('agents.add_absence'))
const peutChanger = computed(() => auth.can('agents.change_absence'))

async function charger() {
  loading.value = true
  error.value = null
  try {
    absences.value = await listAbsences(props.agentId)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
  // The « Absences » page links here (D17).
  if (route.hash === '#absences') {
    await nextTick()
    document.getElementById('absences')?.scrollIntoView({ block: 'start' })
  }
}

watch(
  () => props.agentId,
  () => void charger(),
  { immediate: true },
)

function severity(statut: StatutAbsence): string {
  return statut === 'annulee' ? 'secondary' : statutOperationSeverity(statut)
}

const peutCorriger = (a: AbsenceFiche) =>
  peutChanger.value && !!a.operation && modifiable(a.operation.statut)
const peutSoumettre = (a: AbsenceFiche) =>
  !!a.operation && a.operation.auteur === auth.user?.id && modifiable(a.operation.statut)
const peutSuite = (a: AbsenceFiche) => peutChanger.value && a.statut === 'validee'

/** The piece as the reader may see it: its file, « confidentielle », or missing. */
function piece(a: AbsenceFiche) {
  const exigee = a.pieces.find((p) => p.code === a.piece_exigee)
  if (!exigee) return null
  return {
    nom: exigee.nom,
    documents: exigee.documents,
    confidentielles: exigee.confidentielles,
    manquante: !exigee.satisfaite,
  }
}

// Adding and correcting (D16).
const dialogue = ref(false)
const choisie = ref<AbsenceFiche | null>(null)

function ouvrir(a: AbsenceFiche | null) {
  choisie.value = a
  dialogue.value = true
}

async function enregistree(a: AbsenceFiche) {
  toast.add({
    severity: 'success',
    summary: a.statut === 'validee' ? 'Absence enregistrée et validée.' : 'Absence enregistrée.',
    life: 4000,
  })
  await charger()
  emit('change')
}

// Submitting (D9).
const soumission = ref<number | null>(null)

async function soumettreAbsence(a: AbsenceFiche) {
  if (!a.operation) return
  soumission.value = a.id
  try {
    await soumettre(a.operation.id)
    toast.add({ severity: 'success', summary: 'Absence soumise.', life: 4000 })
    void validations.rafraichir()
    await charger()
    emit('change')
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: "L'absence ne peut pas être soumise",
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    soumission.value = null
  }
}

// Cancelling (D13) and shortening (D14).
const suite = ref<{ mode: 'annuler' | 'raccourcir'; absence: AbsenceFiche } | null>(null)
const suiteVisible = ref(false)
const motifAnnulation = ref('')
const finReelle = ref<Date | null>(null)
const suiteErreurs = ref<FieldErrors>({})
const suiteGeneral = ref<string | null>(null)
const envoi = ref(false)

function ouvrirSuite(mode: 'annuler' | 'raccourcir', a: AbsenceFiche) {
  suite.value = { mode, absence: a }
  motifAnnulation.value = ''
  finReelle.value = null
  suiteErreurs.value = {}
  suiteGeneral.value = null
  suiteVisible.value = true
}

const veille = computed(() => {
  const fin = parseDate(suite.value?.absence.fin_effective)
  if (!fin) return undefined
  fin.setDate(fin.getDate() - 1)
  return fin
})

async function confirmerSuite() {
  if (!suite.value) return
  const { mode, absence } = suite.value
  envoi.value = true
  suiteErreurs.value = {}
  suiteGeneral.value = null
  try {
    if (mode === 'annuler') {
      await annulerAbsence(props.agentId, absence.id, motifAnnulation.value.trim())
    } else {
      await raccourcirAbsence(
        props.agentId,
        absence.id,
        finReelle.value ? localDate(finReelle.value) : null,
      )
    }
    suiteVisible.value = false
    toast.add({
      severity: 'success',
      summary: mode === 'annuler' ? 'Absence annulée.' : 'Retour anticipé enregistré.',
      life: 4000,
    })
    await charger()
    emit('change')
  } catch (e) {
    if (e instanceof ApiError) {
      const { non_field_errors: general, ...champs } = e.fieldErrors
      suiteErreurs.value = champs
      suiteGeneral.value =
        general?.join(' ') || (Object.keys(champs).length ? null : e.message) || null
    } else {
      suiteGeneral.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    envoi.value = false
  }
}

const suiteErreur = (champ: string) => suiteErreurs.value[champ] ?? []
</script>

<template>
  <section id="absences" class="sy-card" data-test="fiche-absences">
    <h2 class="sy-card-title titre-carte">
      <i class="pi pi-calendar-minus" aria-hidden="true" />
      Absences
    </h2>
    <Message v-if="error" severity="error" :closable="false">
      Les absences n'ont pas pu être chargées : {{ error }}
    </Message>
    <p v-else-if="loading" class="sy-muted">Chargement…</p>
    <ol v-else-if="absences.length" class="historique" data-test="absences-liste">
      <li
        v-for="a in absences"
        :key="a.id"
        :class="{ rejete: a.statut === 'rejetee' || a.statut === 'annulee' }"
        data-test="absence"
      >
        <div class="entete">
          <span class="genre">{{ a.type_nom }}</span>
          <span class="sy-num">
            du {{ formatDate(a.date_debut) }} au {{ formatDate(a.fin_effective) }}
          </span>
          <span class="sy-muted sy-num" data-test="absence-duree">{{ formatDuree(a.duree) }}</span>
          <Tag
            :value="a.statut_libelle"
            :severity="severity(a.statut)"
            data-test="absence-statut"
          />
        </div>
        <div v-if="a.date_fin_reelle" class="sy-muted" data-test="absence-raccourcie">
          Retour anticipé : fin prévue le {{ formatDate(a.date_fin) }}.
        </div>
        <div v-if="a.motif">{{ a.motif }}</div>
        <div v-if="piece(a)" class="piece" data-test="absence-piece">
          <span class="sy-muted">{{ piece(a)!.nom }} :</span>
          <a
            v-for="d in piece(a)!.documents"
            :key="d.id"
            :href="documentUrl(agentId, d.id)"
            target="_blank"
            rel="noopener"
          >
            {{ d.nom_original }}
          </a>
          <span v-if="piece(a)!.confidentielles" data-test="absence-confidentielle">
            <i class="pi pi-lock" aria-hidden="true" /> Pièce confidentielle
          </span>
          <span v-if="piece(a)!.manquante" class="motif" data-test="absence-manquante">
            manquante
          </span>
        </div>
        <div
          v-if="a.operation?.statut === 'rejetee' && a.operation.dernier_motif"
          class="motif"
          data-test="absence-rejet"
        >
          Rejetée : « {{ a.operation.dernier_motif }} »
        </div>
        <div v-if="a.statut === 'annulee'" class="sy-muted" data-test="absence-annulation">
          Annulée le {{ formatDate(a.date_annulation?.slice(0, 10)) }}
          <template v-if="a.annule_par_nom">par {{ a.annule_par_nom }}</template> : «
          {{ a.motif_annulation }} »
        </div>
        <div class="actions-ligne sy-no-print">
          <Button
            v-if="peutSoumettre(a)"
            label="Soumettre"
            icon="pi pi-send"
            size="small"
            text
            :loading="soumission === a.id"
            data-test="absence-soumettre"
            @click="soumettreAbsence(a)"
          />
          <Button
            v-if="peutCorriger(a)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            data-test="absence-corriger"
            @click="ouvrir(a)"
          />
          <Button
            v-if="peutSuite(a) && a.duree > 1"
            label="Retour anticipé"
            icon="pi pi-step-backward"
            size="small"
            text
            data-test="absence-raccourcir"
            @click="ouvrirSuite('raccourcir', a)"
          />
          <Button
            v-if="peutSuite(a)"
            label="Annuler l'absence"
            icon="pi pi-times"
            size="small"
            text
            severity="danger"
            data-test="absence-annuler"
            @click="ouvrirSuite('annuler', a)"
          />
        </div>
      </li>
    </ol>
    <p v-else class="sy-muted" data-test="absences-vide">Aucune absence enregistrée.</p>
    <div v-if="peutAjouter" class="actions-carte sy-no-print">
      <Button
        label="Ajouter une absence"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        data-test="absence-ajouter"
        @click="ouvrir(null)"
      />
    </div>

    <AbsenceDialog
      v-if="peutAjouter || peutChanger"
      v-model:visible="dialogue"
      :agent-id="agentId"
      :absence="choisie"
      @enregistre="enregistree"
    />

    <Dialog
      v-model:visible="suiteVisible"
      modal
      :header="suite?.mode === 'annuler' ? 'Annuler l’absence' : 'Retour anticipé'"
      :style="{ width: '30rem' }"
      :breakpoints="{ '640px': '95vw' }"
      data-test="absence-suite-dialog"
    >
      <form v-if="suite" class="form" @submit.prevent="confirmerSuite">
        <p class="sy-muted">
          {{ suite.absence.type_nom }} du {{ formatDate(suite.absence.date_debut) }} au
          {{ formatDate(suite.absence.fin_effective) }}.
          <template v-if="suite.mode === 'annuler'">
            L'absence reste dans l'historique et le journal, mais ne compte plus.
          </template>
          <template v-else>Les dates prévues restent ; la fin effective avance.</template>
        </p>
        <label v-if="suite.mode === 'annuler'" class="field">
          <span>Motif de l'annulation</span>
          <Textarea
            v-model="motifAnnulation"
            rows="2"
            auto-resize
            :invalid="!!suiteErreur('motif_annulation').length"
            data-test="absence-motif-annulation"
          />
          <small v-for="m in suiteErreur('motif_annulation')" :key="m" class="erreur">
            {{ m }}
          </small>
        </label>
        <label v-else class="field">
          <span>Dernier jour d'absence effectif</span>
          <DatePicker
            v-model="finReelle"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :min-date="parseDate(suite.absence.date_debut) ?? undefined"
            :max-date="veille"
            :invalid="!!suiteErreur('date_fin_reelle').length"
            data-test="absence-fin-reelle"
          />
          <small v-for="m in suiteErreur('date_fin_reelle')" :key="m" class="erreur">
            {{ m }}
          </small>
        </label>
        <Message v-if="suiteGeneral" severity="error" :closable="false">
          {{ suiteGeneral }}
        </Message>
      </form>
      <template #footer>
        <Button label="Fermer" severity="secondary" text @click="suiteVisible = false" />
        <Button
          :label="suite?.mode === 'annuler' ? 'Annuler l’absence' : 'Enregistrer'"
          :severity="suite?.mode === 'annuler' ? 'danger' : undefined"
          icon="pi pi-check"
          :loading="envoi"
          data-test="absence-suite-confirmer"
          @click="confirmerSuite"
        />
      </template>
    </Dialog>
  </section>
</template>

<style scoped>
.titre-carte {
  margin: 0 0 var(--sy-space-4);
}

.historique {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.historique li {
  border-left: 2px solid var(--sy-border);
  padding-left: var(--sy-space-3);
  min-width: 0;
  overflow-wrap: break-word;
}

.historique li.rejete {
  opacity: 0.7;
}

.entete,
.piece,
.actions-ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.actions-ligne:empty {
  display: none;
}

.genre {
  font-weight: 600;
}

.motif,
.erreur {
  color: var(--sy-danger);
}

.actions-carte {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-3);
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}
</style>
