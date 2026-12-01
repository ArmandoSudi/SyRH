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
import AffectationDialog from '@/features/agents/components/AffectationDialog.vue'
import { changementEnCours, dernierClassement } from '@/features/agents/components/carriere'
import ClassementDialog from '@/features/agents/components/ClassementDialog.vue'
import InterimDialog from '@/features/agents/components/InterimDialog.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import { modifiable, statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

/**
 * The agent's career, newest first: posts (old → new unit and function, transfers D14)
 * and classifications (old → new grade, promotions D14), each with its kind, effective
 * date, decision and workflow status; then the interims the agent holds or in which they
 * are replaced (interims D14). Gestion de carrière records a transfer, a promotion, an
 * advancement or an interim here and corrects a draft or rejected one.
 */
const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{ change: [] }>()

const auth = useAuthStore()
const toast = useToast()

const classements = ref<ClassementHistorique[]>([])
const affectations = ref<AffectationHistorique[]>([])
const interims = ref<InterimLigne[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

async function charger() {
  loading.value = true
  error.value = null
  try {
    const [c, a, i] = await Promise.all([
      listClassements(props.agentId),
      listAffectations(props.agentId),
      listInterims(props.agentId),
    ])
    classements.value = c
    affectations.value = a
    interims.value = i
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
const peutAjouterClassement = computed(
  () => auth.can('agents.add_classement') && classements.value.length > 0,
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
  () => auth.can('agents.add_affectation') && affectations.value.length > 0,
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
const peutAjouterInterim = computed(() => auth.can('agents.add_interim'))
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

.actions-carte {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-3);
}
</style>
