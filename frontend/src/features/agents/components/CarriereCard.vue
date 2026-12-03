<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import {
  listAffectations,
  type AffectationHistorique,
  type AffectationPrecedente,
} from '@/features/agents/api/affectations'
import {
  GENRE_LIBELLE,
  listClassements,
  type ClassementHistorique,
  type ClassementPrecedent,
} from '@/features/agents/api/classements'
import { listInterims, type InterimLigne } from '@/features/agents/api/interims'
import {
  listDistinctions,
  listSanctions,
  type Distinction,
  type Sanction,
} from '@/features/agents/api/sanctions'
import { getSortie, type Sortie } from '@/features/agents/api/sortie'
import {
  listSuspensions,
  type ChaineSuspension,
  type PeriodeSuspension,
  type Reprise,
} from '@/features/agents/api/suspensions'
import AffectationDialog from '@/features/agents/components/AffectationDialog.vue'
import { changementEnCours, dernierClassement } from '@/features/agents/components/carriere'
import ClassementDialog from '@/features/agents/components/ClassementDialog.vue'
import DistinctionDialog from '@/features/agents/components/DistinctionDialog.vue'
import InterimDialog from '@/features/agents/components/InterimDialog.vue'
import RepriseDialog from '@/features/agents/components/RepriseDialog.vue'
import SanctionDialog from '@/features/agents/components/SanctionDialog.vue'
import { effetSanction, formatFrancs } from '@/features/agents/components/sanctions'
import SortieDialog from '@/features/agents/components/SortieDialog.vue'
import SuspensionDialog from '@/features/agents/components/SuspensionDialog.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import { modifiable, statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

/**
 * The agent's career, newest first: posts (old → new unit and function, transfers D14)
 * and classifications (old → new grade, promotions D14), each with its kind, effective
 * date, decision and workflow status; then the interims the agent holds or in which they
 * are replaced (interims D14), and the sanctions and distinctions (sanctions and
 * distinctions D15; sanctions only for readers holding agents.view_sanction, D14).
 * Gestion de carrière records each of them here and corrects a draft or rejected one.
 */
const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{ change: [] }>()

const auth = useAuthStore()
const toast = useToast()

const classements = ref<ClassementHistorique[]>([])
const affectations = ref<AffectationHistorique[]>([])
const interims = ref<InterimLigne[]>([])
const chaines = ref<ChaineSuspension[]>([])
const sortie = ref<Sortie | null>(null)
const sanctions = ref<Sanction[]>([])
const distinctions = ref<Distinction[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

async function charger() {
  loading.value = true
  error.value = null
  try {
    const [c, a, i, s, so, sa, di] = await Promise.all([
      listClassements(props.agentId),
      listAffectations(props.agentId),
      listInterims(props.agentId),
      listSuspensions(props.agentId),
      getSortie(props.agentId),
      // Sanctions are read only with their permission; other readers never ask (D14).
      auth.can('agents.view_sanction') ? listSanctions(props.agentId) : Promise.resolve([]),
      listDistinctions(props.agentId),
    ])
    sanctions.value = sa
    distinctions.value = di
    sortie.value = so
    classements.value = c
    affectations.value = a
    interims.value = i
    chaines.value = s
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

watch(
  () => props.agentId,
  () => void charger(),
  { immediate: true },
)

function corrigeable(row: ClassementHistorique | AffectationHistorique) {
  return row.genre !== null && !!row.operation && modifiable(row.operation.statut)
}

// Classifications (promotions D14).
const classementEnCours = computed(() => changementEnCours(classements.value))
/** Exit D7: once the exit is validated, nothing new is entered; the buttons go. */
const sorti = computed(
  () => !!sortie.value && (!sortie.value.operation || sortie.value.operation.statut === 'validee'),
)
const peutAjouterClassement = computed(
  () => auth.can('agents.add_classement') && classements.value.length > 0 && !sorti.value,
)
const peutCorrigerClassement = (row: ClassementHistorique) =>
  auth.can('agents.change_classement') && corrigeable(row)

const classementDialogue = ref(false)
const classementChoisi = ref<ClassementHistorique | null>(null)
const classementPrecedent = ref<ClassementPrecedent | null>(null)

function ouvrirClassement(row: ClassementHistorique | null) {
  classementChoisi.value = row
  if (row) {
    classementPrecedent.value = row.precedent
  } else {
    const d = dernierClassement(classements.value)
    classementPrecedent.value = d && {
      id: d.id,
      echelon: d.echelon,
      grade: d.grade,
      grade_code: d.grade_code,
      grade_nom: d.grade_nom,
      echelon_numero: d.echelon_numero,
      date_effet: d.date_effet,
    }
  }
  classementDialogue.value = true
}

// Posts (transfers D14).
const affectationEnCours = computed(() => changementEnCours(affectations.value))
const peutAjouterAffectation = computed(
  () => auth.can('agents.add_affectation') && affectations.value.length > 0 && !sorti.value,
)
const peutCorrigerAffectation = (row: AffectationHistorique) =>
  auth.can('agents.change_affectation') && corrigeable(row)

const affectationDialogue = ref(false)
const affectationChoisie = ref<AffectationHistorique | null>(null)
const affectationPrecedente = ref<AffectationPrecedente | null>(null)

function ouvrirAffectation(row: AffectationHistorique | null) {
  affectationChoisie.value = row
  if (row) {
    affectationPrecedente.value = row.precedent
  } else {
    const d = dernierClassement(affectations.value)
    affectationPrecedente.value = d && {
      id: d.id,
      unite: d.unite,
      unite_code: d.unite_code,
      unite_nom: d.unite_nom,
      fonction: d.fonction,
      fonction_nom: d.fonction_nom,
      date_effet: d.date_effet,
    }
  }
  affectationDialogue.value = true
}

// Interims (interims D14).
const peutAjouterInterim = computed(() => auth.can('agents.add_interim') && !sorti.value)
const peutCorrigerInterim = (row: InterimLigne) =>
  auth.can('agents.change_interim') &&
  row.role === 'assure' &&
  !!row.operation &&
  modifiable(row.operation.statut)

const interimDialogue = ref(false)
const interimChoisi = ref<InterimLigne | null>(null)

function ouvrirInterim(row: InterimLigne | null) {
  interimChoisi.value = row
  interimDialogue.value = true
}

// Positions: suspensions, renewals and reprises (suspensions D19).
const nonRejete = (op: { statut: string } | null) => op?.statut !== 'rejetee'
const valide = (op: { statut: string } | null) => !op || op.statut === 'validee'
/** The latest period of a chain that is not rejected. */
function derniere(chaine: ChaineSuspension): PeriodeSuspension | null {
  return [...chaine.periodes].reverse().find((p) => nonRejete(p.operation)) ?? null
}
function repriseActive(chaine: ChaineSuspension): Reprise | null {
  return chaine.reprise && nonRejete(chaine.reprise.operation) ? chaine.reprise : null
}
/** The chain still open: a period not rejected and no reprise yet (D8, D10). */
const chaineOuverte = computed(
  () => chaines.value.find((c) => derniere(c) !== null && !repriseActive(c)) ?? null,
)
const peutAjouterSuspension = computed(() => auth.can('agents.add_suspension') && !sorti.value)
function peutRenouveler(chaine: ChaineSuspension) {
  const d = derniere(chaine)
  return (
    auth.can('agents.add_suspension') &&
    chaine === chaineOuverte.value &&
    !!d &&
    valide(d.operation) &&
    d === chaine.periodes[chaine.periodes.length - 1]
  )
}
function peutReprendre(chaine: ChaineSuspension) {
  const d = derniere(chaine)
  return (
    auth.can('agents.add_reprise') &&
    chaine === chaineOuverte.value &&
    !!d &&
    valide(d.operation) &&
    d === chaine.periodes[chaine.periodes.length - 1]
  )
}
const peutCorrigerPeriode = (p: PeriodeSuspension) =>
  auth.can('agents.change_suspension') && !!p.operation && modifiable(p.operation.statut)
const peutCorrigerReprise = (r: Reprise) =>
  auth.can('agents.change_reprise') && !!r.operation && modifiable(r.operation.statut)

const suspensionDialogue = ref(false)
const suspensionChoisie = ref<PeriodeSuspension | null>(null)
const periodeRenouvelee = ref<PeriodeSuspension | null>(null)
function ouvrirSuspension(row: PeriodeSuspension | null, renouvelle: PeriodeSuspension | null) {
  suspensionChoisie.value = row
  periodeRenouvelee.value = renouvelle
  suspensionDialogue.value = true
}

const repriseDialogue = ref(false)
const reprisePeriode = ref<PeriodeSuspension | null>(null)
const repriseChoisie = ref<Reprise | null>(null)
function ouvrirReprise(chaine: ChaineSuspension, reprise: Reprise | null) {
  reprisePeriode.value = derniere(chaine)
  repriseChoisie.value = reprise
  repriseDialogue.value = true
}

// Sanctions and distinctions, one list newest first (sanctions and distinctions D15).
type LigneDecision =
  | { genre: 'sanction'; cle: string; row: Sanction }
  | { genre: 'distinction'; cle: string; row: Distinction }
const decisions = computed<LigneDecision[]>(() =>
  [
    ...sanctions.value.map((row) => ({ genre: 'sanction' as const, cle: `s${row.id}`, row })),
    ...distinctions.value.map((row) => ({
      genre: 'distinction' as const,
      cle: `d${row.id}`,
      row,
    })),
  ].sort((a, b) => b.row.date_effet.localeCompare(a.row.date_effet) || b.row.id - a.row.id),
)
function effetDecision(ligne: LigneDecision): string {
  if (ligne.genre === 'sanction') return effetSanction(ligne.row)
  return ligne.row.montant ? formatFrancs(ligne.row.montant) : ''
}
const peutAjouterSanction = computed(() => auth.can('agents.add_sanction') && !sorti.value)
const peutAjouterDistinction = computed(() => auth.can('agents.add_distinction') && !sorti.value)
function peutCorrigerDecision(ligne: LigneDecision) {
  return (
    auth.can(`agents.change_${ligne.genre}`) &&
    !!ligne.row.operation &&
    modifiable(ligne.row.operation.statut)
  )
}

const sanctionDialogue = ref(false)
const sanctionChoisie = ref<Sanction | null>(null)
const distinctionDialogue = ref(false)
const distinctionChoisie = ref<Distinction | null>(null)
function ouvrirDecision(ligne: LigneDecision | null, genre: LigneDecision['genre']) {
  if (genre === 'sanction') {
    sanctionChoisie.value = ligne?.genre === 'sanction' ? ligne.row : null
    sanctionDialogue.value = true
  } else {
    distinctionChoisie.value = ligne?.genre === 'distinction' ? ligne.row : null
    distinctionDialogue.value = true
  }
}

// Exit (exit D15).
const sortieActive = computed(() =>
  sortie.value && sortie.value.operation?.statut !== 'rejetee' ? sortie.value : null,
)
const peutEnregistrerSortie = computed(() => auth.can('agents.add_sortie') && !sortie.value)
const peutCorrigerSortie = computed(
  () =>
    auth.can('agents.change_sortie') &&
    !!sortie.value?.operation &&
    modifiable(sortie.value.operation.statut),
)
const sortieDialogue = ref(false)

async function enregistre(summary: string) {
  toast.add({
    severity: 'success',
    summary,
    detail: 'Joignez la décision puis soumettez la saisie depuis la chronologie.',
    life: 5000,
  })
  await charger()
  emit('change')
}

defineExpose({ charger })
</script>

<template>
  <section class="sy-card" data-test="fiche-carriere">
    <h2 class="sy-card-title titre-carte">
      <span class="sy-icon"><i class="pi pi-chart-line" aria-hidden="true" /></span>
      Carrière
    </h2>
    <p v-if="loading" class="sy-muted">Chargement…</p>
    <Message v-else-if="error" severity="error" :closable="false">{{ error }}</Message>
    <template v-else>
      <h3 class="sous-titre">Sortie</h3>
      <div v-if="sortie" class="sortie" :class="{ rejete: !sortieActive }" data-test="sortie-bloc">
        <div class="entete">
          <span class="genre">{{ sortie.motif_nom }}</span>
          <span class="sy-num sy-muted"
            >dernier jour de service le {{ formatDate(sortie.date_sortie) }}</span
          >
          <Tag
            v-if="sortie.operation && sortie.operation.statut !== 'validee'"
            :value="sortie.operation.statut_libelle"
            :severity="statutOperationSeverity(sortie.operation.statut)"
            data-test="sortie-statut"
          />
        </div>
        <div v-if="sortie.reference_decision" class="sy-muted">
          Décision {{ sortie.reference_decision }} du {{ formatDate(sortie.date_decision) }}
        </div>
        <div
          v-if="sortie.operation?.statut === 'rejetee' && sortie.operation.dernier_motif"
          class="motif"
        >
          Rejetée : « {{ sortie.operation.dernier_motif }} »
        </div>
        <div v-if="sortie.deces" class="ayants-droit" data-test="sortie-ayants-droit">
          <strong>Ayants droit</strong>
          <ul v-if="sortie.ayants_droit.length">
            <li v-for="a in sortie.ayants_droit" :key="`${a.lien}-${a.id}`">
              {{ a.lien }} : {{ a.nom }}
              <span class="sy-muted">(naissance le {{ formatDate(a.date_naissance) }})</span>
            </li>
          </ul>
          <p v-else class="sy-muted">Aucun dépendant à cette date.</p>
        </div>
        <Button
          v-if="peutCorrigerSortie"
          label="Corriger"
          icon="pi pi-pencil"
          size="small"
          text
          class="sy-no-print"
          data-test="sortie-corriger"
          @click="sortieDialogue = true"
        />
      </div>
      <p v-else class="sy-muted" data-test="sortie-vide">Aucune sortie enregistrée.</p>
      <div v-if="peutEnregistrerSortie" class="actions-carte sy-no-print">
        <Button
          label="Enregistrer la sortie"
          icon="pi pi-sign-out"
          size="small"
          severity="secondary"
          outlined
          data-test="sortie-ajouter"
          @click="sortieDialogue = true"
        />
      </div>

      <h3 class="sous-titre">Postes</h3>
      <ol v-if="affectations.length" class="historique" data-test="postes-liste">
        <li
          v-for="row in affectations"
          :key="row.id"
          :class="{ rejete: row.operation?.statut === 'rejetee' }"
          data-test="poste-ligne"
        >
          <div class="entete">
            <span class="genre">{{ row.genre_libelle ?? 'Engagement' }}</span>
            <span class="sy-num sy-muted">{{ formatDate(row.date_effet) }}</span>
            <Tag
              v-if="row.operation && row.operation.statut !== 'validee'"
              :value="row.operation.statut_libelle"
              :severity="statutOperationSeverity(row.operation.statut)"
              data-test="poste-statut"
            />
          </div>
          <div data-test="poste-detail">
            <template v-if="row.precedent">
              <span class="sy-muted"
                >{{ row.precedent.unite_code }} · {{ row.precedent.fonction_nom }}</span
              >
              <i class="pi pi-arrow-right fleche" aria-label="vers" />
            </template>
            <strong>{{ row.unite_code }} · {{ row.fonction_nom }}</strong>
          </div>
          <div v-if="row.reference_decision" class="sy-muted" data-test="poste-decision">
            Décision {{ row.reference_decision }} du {{ formatDate(row.date_decision) }}
          </div>
          <div
            v-if="row.operation?.statut === 'rejetee' && row.operation.dernier_motif"
            class="motif"
          >
            Rejetée : « {{ row.operation.dernier_motif }} »
          </div>
          <Button
            v-if="peutCorrigerAffectation(row)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            class="sy-no-print"
            data-test="poste-corriger"
            @click="ouvrirAffectation(row)"
          />
        </li>
      </ol>
      <p v-else class="sy-muted" data-test="postes-vide">Aucune affectation enregistrée.</p>
      <div v-if="peutAjouterAffectation" class="actions-carte sy-no-print">
        <Button
          label="Nouvelle affectation"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          :disabled="!!affectationEnCours"
          data-test="poste-ajouter"
          @click="ouvrirAffectation(null)"
        />
        <small v-if="affectationEnCours" class="sy-muted" data-test="poste-en-cours">
          Une mutation est en cours ({{ affectationEnCours.unite_code }} ·
          {{ affectationEnCours.fonction_nom }}) : faites-la aboutir avant d'en saisir une autre.
        </small>
      </div>

      <h3 class="sous-titre">Positions</h3>
      <ol v-if="chaines.length" class="historique" data-test="positions-liste">
        <li v-for="chaine in chaines" :key="chaine.id" data-test="position-ligne">
          <div class="entete">
            <span class="genre">{{ chaine.type_nom }}</span>
            <Tag
              v-if="chaine.en_cours"
              value="En cours"
              severity="info"
              data-test="position-en-cours"
            />
            <Tag
              v-if="chaine.reprise_attendue"
              :value="`Reprise attendue depuis le ${formatDate(chaine.reprise_attendue)}`"
              severity="warn"
              data-test="position-reprise-attendue"
            />
          </div>
          <ul class="periodes">
            <li
              v-for="periode in chaine.periodes"
              :key="periode.id"
              :class="{ rejete: periode.operation?.statut === 'rejetee' }"
              data-test="position-periode"
            >
              <span class="sy-num"
                >{{ periode.renouvelle ? 'Renouvellement' : 'Période' }} du
                {{ formatDate(periode.date_debut) }} au {{ formatDate(periode.date_fin) }}</span
              >
              <Tag
                v-if="periode.operation && periode.operation.statut !== 'validee'"
                :value="periode.operation.statut_libelle"
                :severity="statutOperationSeverity(periode.operation.statut)"
                data-test="position-statut"
              />
              <div v-if="periode.reference_decision" class="sy-muted">
                Décision {{ periode.reference_decision }} du {{ formatDate(periode.date_decision) }}
              </div>
              <div
                v-if="periode.operation?.statut === 'rejetee' && periode.operation.dernier_motif"
                class="motif"
              >
                Rejetée : « {{ periode.operation.dernier_motif }} »
              </div>
              <Button
                v-if="peutCorrigerPeriode(periode)"
                label="Corriger"
                icon="pi pi-pencil"
                size="small"
                text
                class="sy-no-print"
                data-test="position-corriger"
                @click="ouvrirSuspension(periode, null)"
              />
            </li>
          </ul>
          <div v-if="chaine.reprise" class="reprise" data-test="position-reprise">
            Reprise de service le {{ formatDate(chaine.reprise.date_reprise) }}
            <Tag
              v-if="chaine.reprise.operation && chaine.reprise.operation.statut !== 'validee'"
              :value="chaine.reprise.operation.statut_libelle"
              :severity="statutOperationSeverity(chaine.reprise.operation.statut)"
            />
            <Button
              v-if="peutCorrigerReprise(chaine.reprise)"
              label="Corriger"
              icon="pi pi-pencil"
              size="small"
              text
              class="sy-no-print"
              data-test="reprise-corriger"
              @click="ouvrirReprise(chaine, chaine.reprise)"
            />
          </div>
          <div class="actions-carte sy-no-print">
            <Button
              v-if="peutRenouveler(chaine)"
              label="Renouveler"
              icon="pi pi-replay"
              size="small"
              severity="secondary"
              outlined
              data-test="position-renouveler"
              @click="ouvrirSuspension(null, derniere(chaine))"
            />
            <Button
              v-if="peutReprendre(chaine)"
              label="Reprise de service"
              icon="pi pi-sign-in"
              size="small"
              severity="secondary"
              outlined
              data-test="position-reprendre"
              @click="ouvrirReprise(chaine, null)"
            />
          </div>
        </li>
      </ol>
      <p v-else class="sy-muted" data-test="positions-vide">Aucune suspension enregistrée.</p>
      <div v-if="peutAjouterSuspension" class="actions-carte sy-no-print">
        <Button
          label="Nouvelle suspension"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          :disabled="!!chaineOuverte"
          data-test="position-ajouter"
          @click="ouvrirSuspension(null, null)"
        />
        <small v-if="chaineOuverte" class="sy-muted" data-test="position-ouverte">
          Une suspension est en cours ({{ chaineOuverte.type_nom }}) : renouvelez la période ou
          enregistrez sa reprise de service avant une nouvelle suspension.
        </small>
      </div>

      <h3 class="sous-titre">Sanctions et distinctions</h3>
      <ol v-if="decisions.length" class="historique" data-test="decisions-liste">
        <li
          v-for="ligne in decisions"
          :key="ligne.cle"
          :class="{ rejete: ligne.row.operation?.statut === 'rejetee', [ligne.genre]: true }"
          data-test="decision-ligne"
        >
          <div class="entete">
            <Tag
              :value="ligne.genre === 'sanction' ? 'Sanction' : 'Distinction'"
              :severity="ligne.genre === 'sanction' ? 'danger' : 'success'"
              data-test="decision-genre"
            />
            <span class="genre">{{ ligne.row.type_nom }}</span>
            <span class="sy-num sy-muted">{{ formatDate(ligne.row.date_effet) }}</span>
            <Tag
              v-if="ligne.row.operation && ligne.row.operation.statut !== 'validee'"
              :value="ligne.row.operation.statut_libelle"
              :severity="statutOperationSeverity(ligne.row.operation.statut)"
              data-test="decision-statut"
            />
          </div>
          <div v-if="effetDecision(ligne)" class="sy-num" data-test="decision-effet">
            {{ effetDecision(ligne) }}
          </div>
          <div v-if="ligne.row.motif" data-test="decision-motif">{{ ligne.row.motif }}</div>
          <div v-if="ligne.row.reference_decision" class="sy-muted">
            Décision {{ ligne.row.reference_decision }} du
            {{ formatDate(ligne.row.date_decision) }}
          </div>
          <div
            v-if="ligne.row.operation?.statut === 'rejetee' && ligne.row.operation.dernier_motif"
            class="motif"
          >
            Rejetée : « {{ ligne.row.operation.dernier_motif }} »
          </div>
          <Button
            v-if="peutCorrigerDecision(ligne)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            class="sy-no-print"
            data-test="decision-corriger"
            @click="ouvrirDecision(ligne, ligne.genre)"
          />
        </li>
      </ol>
      <p v-else class="sy-muted" data-test="decisions-vide">
        {{
          auth.can('agents.view_sanction')
            ? 'Aucune sanction ni distinction enregistrée.'
            : 'Aucune distinction enregistrée.'
        }}
      </p>
      <div v-if="peutAjouterSanction || peutAjouterDistinction" class="actions-carte sy-no-print">
        <Button
          v-if="peutAjouterSanction"
          label="Nouvelle sanction"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          data-test="sanction-ajouter"
          @click="ouvrirDecision(null, 'sanction')"
        />
        <Button
          v-if="peutAjouterDistinction"
          label="Nouvelle distinction"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          data-test="distinction-ajouter"
          @click="ouvrirDecision(null, 'distinction')"
        />
      </div>

      <h3 class="sous-titre">Intérims</h3>
      <ol v-if="interims.length" class="historique" data-test="interims-liste">
        <li
          v-for="row in interims"
          :key="row.id"
          :class="{ rejete: row.operation?.statut === 'rejetee' }"
          data-test="interim-ligne"
        >
          <div class="entete">
            <span class="genre">{{
              row.role === 'assure' ? 'Intérim' : `Remplacé par ${row.agent_nom}`
            }}</span>
            <span class="sy-num sy-muted"
              >du {{ formatDate(row.date_debut) }} au {{ formatDate(row.date_fin) }}</span
            >
            <Tag
              v-if="row.en_cours"
              value="En cours"
              severity="info"
              data-test="interim-en-cours"
            />
            <Tag
              v-if="row.operation && row.operation.statut !== 'validee'"
              :value="row.operation.statut_libelle"
              :severity="statutOperationSeverity(row.operation.statut)"
              data-test="interim-statut"
            />
          </div>
          <div data-test="interim-detail">
            <strong>{{ row.fonction_nom }} · {{ row.unite_code }}</strong>
            <span v-if="row.role === 'assure'" class="sy-muted">
              —
              {{
                row.titulaire_nom
                  ? `en remplacement de ${row.titulaire_nom} (${row.titulaire_matricule})`
                  : 'poste vacant'
              }}
            </span>
            <span v-else class="sy-muted"> — {{ row.agent_matricule }}</span>
          </div>
          <div v-if="row.reference_decision" class="sy-muted" data-test="interim-decision">
            Décision {{ row.reference_decision }} du {{ formatDate(row.date_decision) }}
          </div>
          <div
            v-if="row.operation?.statut === 'rejetee' && row.operation.dernier_motif"
            class="motif"
          >
            Rejeté : « {{ row.operation.dernier_motif }} »
          </div>
          <Button
            v-if="peutCorrigerInterim(row)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            class="sy-no-print"
            data-test="interim-corriger"
            @click="ouvrirInterim(row)"
          />
        </li>
      </ol>
      <p v-else class="sy-muted" data-test="interims-vide">Aucun intérim enregistré.</p>
      <div v-if="peutAjouterInterim" class="actions-carte sy-no-print">
        <Button
          label="Nouvel intérim"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          data-test="interim-ajouter"
          @click="ouvrirInterim(null)"
        />
      </div>

      <h3 class="sous-titre">Classements</h3>
      <ol v-if="classements.length" class="historique" data-test="carriere-liste">
        <li
          v-for="row in classements"
          :key="row.id"
          :class="{ rejete: row.operation?.statut === 'rejetee' }"
          data-test="carriere-ligne"
        >
          <div class="entete">
            <span class="genre">{{ row.genre ? GENRE_LIBELLE[row.genre] : 'Engagement' }}</span>
            <span class="sy-num sy-muted">{{ formatDate(row.date_effet) }}</span>
            <Tag
              v-if="row.operation && row.operation.statut !== 'validee'"
              :value="row.operation.statut_libelle"
              :severity="statutOperationSeverity(row.operation.statut)"
              data-test="carriere-statut"
            />
          </div>
          <div data-test="carriere-classement">
            <template v-if="row.precedent">
              <span class="sy-muted"
                >{{ row.precedent.grade_code }} éch. {{ row.precedent.echelon_numero }}</span
              >
              <i class="pi pi-arrow-right fleche" aria-label="vers" />
            </template>
            <strong>{{ row.grade_code }} éch. {{ row.echelon_numero }}</strong>
            <span class="sy-muted"> — {{ row.grade_nom }}</span>
          </div>
          <div v-if="row.reference_decision" class="sy-muted" data-test="carriere-decision">
            Décision {{ row.reference_decision }} du {{ formatDate(row.date_decision) }}
          </div>
          <div
            v-if="row.operation?.statut === 'rejetee' && row.operation.dernier_motif"
            class="motif"
          >
            Rejeté : « {{ row.operation.dernier_motif }} »
          </div>
          <Button
            v-if="peutCorrigerClassement(row)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            class="sy-no-print"
            data-test="carriere-corriger"
            @click="ouvrirClassement(row)"
          />
        </li>
      </ol>
      <p v-else class="sy-muted" data-test="carriere-vide">Aucun classement enregistré.</p>
      <div v-if="peutAjouterClassement" class="actions-carte sy-no-print">
        <Button
          label="Nouveau classement"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          :disabled="!!classementEnCours"
          data-test="carriere-ajouter"
          @click="ouvrirClassement(null)"
        />
        <small v-if="classementEnCours" class="sy-muted" data-test="carriere-en-cours">
          Un changement est en cours ({{ classementEnCours.grade_code }} éch.
          {{ classementEnCours.echelon_numero }}) : faites-le aboutir avant d'en saisir un autre.
        </small>
      </div>

      <AffectationDialog
        v-if="auth.can('agents.add_affectation') || auth.can('agents.change_affectation')"
        v-model:visible="affectationDialogue"
        :agent-id="agentId"
        :affectation="affectationChoisie"
        :precedent="affectationPrecedente"
        @enregistre="enregistre('Affectation enregistrée.')"
      />
      <SortieDialog
        v-if="auth.can('agents.add_sortie') || auth.can('agents.change_sortie')"
        v-model:visible="sortieDialogue"
        :agent-id="agentId"
        :sortie="sortie"
        @enregistre="enregistre('Sortie enregistrée.')"
      />
      <SuspensionDialog
        v-if="auth.can('agents.add_suspension') || auth.can('agents.change_suspension')"
        v-model:visible="suspensionDialogue"
        :agent-id="agentId"
        :suspension="suspensionChoisie"
        :renouvelle="periodeRenouvelee"
        @enregistre="enregistre('Suspension enregistrée.')"
      />
      <RepriseDialog
        v-if="auth.can('agents.add_reprise') || auth.can('agents.change_reprise')"
        v-model:visible="repriseDialogue"
        :agent-id="agentId"
        :periode="reprisePeriode"
        :reprise="repriseChoisie"
        @enregistre="enregistre('Reprise de service enregistrée.')"
      />
      <SanctionDialog
        v-if="auth.can('agents.add_sanction') || auth.can('agents.change_sanction')"
        v-model:visible="sanctionDialogue"
        :agent-id="agentId"
        :sanction="sanctionChoisie"
        @enregistre="enregistre('Sanction enregistrée.')"
      />
      <DistinctionDialog
        v-if="auth.can('agents.add_distinction') || auth.can('agents.change_distinction')"
        v-model:visible="distinctionDialogue"
        :agent-id="agentId"
        :distinction="distinctionChoisie"
        @enregistre="enregistre('Distinction enregistrée.')"
      />
      <InterimDialog
        v-if="auth.can('agents.add_interim') || auth.can('agents.change_interim')"
        v-model:visible="interimDialogue"
        :agent-id="agentId"
        :interim="interimChoisi"
        @enregistre="enregistre('Intérim enregistré.')"
      />
      <ClassementDialog
        v-if="auth.can('agents.add_classement') || auth.can('agents.change_classement')"
        v-model:visible="classementDialogue"
        :agent-id="agentId"
        :classement="classementChoisi"
        :precedent="classementPrecedent"
        @enregistre="enregistre('Classement enregistré.')"
      />
    </template>
  </section>
</template>

<style scoped>
.titre-carte {
  margin: 0 0 var(--sy-space-4);
}

.sous-titre {
  margin: var(--sy-space-4) 0 var(--sy-space-2);
  font-size: 0.8rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--sy-muted);
}

.sous-titre:first-of-type {
  margin-top: 0;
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

.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.genre {
  font-weight: 600;
}

.fleche {
  margin: 0 var(--sy-space-2);
  font-size: 0.8em;
  color: var(--sy-muted);
}

.motif {
  color: var(--sy-danger);
}

.periodes {
  list-style: none;
  margin: var(--sy-space-1) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.periodes li.rejete {
  opacity: 0.7;
}

.reprise {
  margin-top: var(--sy-space-1);
  font-weight: 600;
}

.sortie {
  border-left: 2px solid var(--sy-danger);
  padding-left: var(--sy-space-3);
  overflow-wrap: break-word;
}

.sortie.rejete {
  opacity: 0.7;
  border-left-color: var(--sy-border);
}

.ayants-droit ul {
  margin: var(--sy-space-1) 0 0;
  padding-left: var(--sy-space-4);
}

.ayants-droit p {
  margin: var(--sy-space-1) 0 0;
}

.actions-carte {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-3);
}
</style>
