<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import {
  fetchAgentDetail,
  fetchComptesBancaires,
  type AgentDetail,
  type Conjoint,
  type Enfant,
  type FinDependance,
  type ComptesBancaires,
} from '@/features/agents/api/agents'
import { listEvenements, type EvenementEtat } from '@/features/agents/api/evenements'
import {
  MODELE_LIBELLE,
  cheminUnite,
  chronologie,
  type EtapeChronologie,
  detailEvenement,
  etatPieces,
  formatAge,
  detailAnciennete,
  formatAnciennete,
  nomComplet,
} from '@/features/agents/components/fiche'
import AbsencesCard from '@/features/agents/components/AbsencesCard.vue'
import CarriereCard from '@/features/agents/components/CarriereCard.vue'
import CongeAnnuelCard from '@/features/agents/components/CongeAnnuelCard.vue'
import ConjointDialog from '@/features/agents/components/ConjointDialog.vue'
import EnfantDialog from '@/features/agents/components/EnfantDialog.vue'
import FormationsCard from '@/features/agents/components/FormationsCard.vue'
import DocumentsEditesCard from '@/features/editions/components/DocumentsEditesCard.vue'
import HeuresSupCard from '@/features/agents/components/HeuresSupCard.vue'
import FinDependanceDialog, {
  type DependantCible,
} from '@/features/agents/components/FinDependanceDialog.vue'
import { statutSeverity } from '@/features/agents/components/statuts'
import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchUnites, type Unite } from '@/features/referentiels/api/referentiels'
import { soumettre } from '@/features/validations/api/validations'
import {
  messagesErreur,
  modifiable,
  statutOperationSeverity,
} from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { MARQUES, remarques } from '@/features/agents/api/retraites'
import { formatDate, localDate } from '@/shared/utils/dates'
import { ApiError } from '@/shared/utils/http'
import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

/**
 * The agent's summary (agent summary page D7 to D11): identity, current position, age
 * and seniority computed by the server, contact details, the bank account for the pay
 * profiles, and the dated timeline of the file. Read-only.
 */
const route = useRoute()
const auth = useAuthStore()
const toast = useToast()
const validations = useValidationsStore()

const agent = ref<AgentDetail | null>(null)
const evenements = ref<EvenementEtat[]>([])
const unites = ref<Unite[]>([])
const comptes = ref<ComptesBancaires | null>(null)
const loading = ref(true)
const introuvable = ref(false)
const error = ref<string | null>(null)

const voitPaie = computed(() => auth.can(MODULE_PERMISSIONS.paie))
// An account that waits for its validation, or was rejected (bank transfer D1).
const compteOuvert = computed(() => comptes.value?.comptes.find((c) => c.statut !== 'validee'))
// Contact details: the Direction RH only (stakeholders, 2026-11-26, Q35).
const voitCoordonnees = computed(() => auth.can('agents.view_coordonnees'))

async function charger(param: unknown) {
  const id = Number(param)
  agent.value = null
  evenements.value = []
  comptes.value = null
  introuvable.value = false
  error.value = null
  if (!Number.isInteger(id) || id <= 0) {
    introuvable.value = true
    loading.value = false
    return
  }
  loading.value = true
  try {
    const [detail, rows] = await Promise.all([fetchAgentDetail(id), listEvenements(id)])
    agent.value = detail
    evenements.value = rows
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) introuvable.value = true
    else error.value = e instanceof Error ? e.message : String(e)
    loading.value = false
    return
  }
  loading.value = false
  // Secondary data: the page stands without it.
  fetchUnites({ toutes: true })
    .then((rows) => (unites.value = rows))
    .catch(() => (unites.value = []))
  if (voitPaie.value) {
    fetchComptesBancaires(id)
      .then((data) => (comptes.value = data))
      .catch(() => (comptes.value = null))
  }
}

watch(
  () => route.params.id,
  (id) => void charger(id),
  { immediate: true },
)

/** The browser's print; the print stylesheet keeps the cards only (D11). */
function imprimer() {
  window.print()
}

const etapes = computed(() => chronologie(evenements.value))

// Dependants (wife D11, end of dependant status D10): a male agent's wife, a new one once
// every earlier wife's status has ended.
const conjointDialogue = ref(false)
const conjointChoisi = ref<Conjoint | null>(null)
const peutAjouterConjoint = computed(
  () =>
    auth.can('agents.add_conjoint') &&
    agent.value?.sexe === 'M' &&
    agent.value.conjoints.every((c) => finValidee(c.fin)),
)
const peutCorrigerConjoint = (c: Conjoint) =>
  auth.can('agents.change_conjoint') && !!c.operation && modifiable(c.operation.statut)

function ouvrirConjoint(conjoint: Conjoint | null) {
  conjointChoisi.value = conjoint
  conjointDialogue.value = true
}

async function conjointEnregistre() {
  toast.add({ severity: 'success', summary: 'Épouse enregistrée.', life: 4000 })
  if (agent.value) await charger(agent.value.id)
}

// Children D13: any agent's children, added and corrected by Administration du personnel.
const enfantDialogue = ref(false)
const enfantChoisi = ref<Enfant | null>(null)
const peutAjouterEnfant = computed(() => auth.can('agents.add_enfant'))
const peutCorrigerEnfant = (enfant: Enfant) =>
  auth.can('agents.change_enfant') && !!enfant.operation && modifiable(enfant.operation.statut)

function ouvrirEnfant(enfant: Enfant | null) {
  enfantChoisi.value = enfant
  enfantDialogue.value = true
}

async function enfantEnregistre() {
  toast.add({ severity: 'success', summary: 'Enfant enregistré.', life: 4000 })
  if (agent.value) await charger(agent.value.id)
}

// End of dependant status D13: recorded on a validated dependant; a child past the age
// limit has ended without an entry (D9).
const finDialogue = ref(false)
const cible = ref<DependantCible | null>(null)
const aujourdhui = localDate(new Date())

function finValidee(fin: FinDependance | null): boolean {
  return !!fin && (!fin.operation || fin.operation.statut === 'validee')
}
const finEnCours = (fin: FinDependance | null) => !!fin && !finValidee(fin)
const passeLimite = (enfant: Enfant) => !!enfant.date_limite && enfant.date_limite <= aujourdhui
const termine = (d: Conjoint | Enfant) =>
  finValidee(d.fin) || ('date_limite' in d && passeLimite(d))
const valide = (d: Conjoint | Enfant) => !d.operation || d.operation.statut === 'validee'

function peutTerminer(d: Conjoint | Enfant): boolean {
  return auth.can('agents.add_findependance') && valide(d) && !d.fin && !termine(d)
}
function peutCorrigerFin(d: Conjoint | Enfant): boolean {
  const op = d.fin?.operation
  return auth.can('agents.change_findependance') && !!op && modifiable(op.statut)
}

function ouvrirFin(type: DependantCible['type'], d: Conjoint | Enfant) {
  cible.value = { type, id: d.id, nom: nomComplet(d), fin: d.fin }
  finDialogue.value = true
}

async function finEnregistree() {
  toast.add({ severity: 'success', summary: 'Fin de qualité enregistrée.', life: 4000 })
  if (agent.value) await charger(agent.value.id)
}

/** The author submits a draft or rejected step from the timeline (validation D21). */
function peutSoumettre(etape: EtapeChronologie): boolean {
  const operation = etape.operation
  return !!operation && operation.auteur === auth.user?.id && modifiable(operation.statut)
}

const soumission = ref<number | null>(null)

async function soumettreEtape(etape: EtapeChronologie) {
  if (!etape.operation || !agent.value) return
  soumission.value = etape.operation.id
  try {
    await soumettre(etape.operation.id)
    toast.add({
      severity: 'success',
      summary: 'Saisie soumise.',
      detail: etape.libelle,
      life: 4000,
    })
    void validations.rafraichir()
    await charger(agent.value.id)
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: 'La saisie ne peut pas être soumise',
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    soumission.value = null
  }
}

const chemin = computed(() => {
  const affectation = agent.value?.affectation_actuelle
  if (!affectation) return []
  const rows = cheminUnite(unites.value, affectation.unite)
  return rows.length ? rows.map((u) => u.code) : [affectation.unite_code]
})

const identite = computed<[string, string][]>(() => {
  const a = agent.value
  if (!a) return []
  return [
    ['Matricule', a.matricule],
    ['Nom', a.nom],
    ['Postnom', a.postnom || '—'],
    ['Prénom', a.prenom || '—'],
    ['Sexe', a.sexe_libelle],
    ['Date de naissance', `${formatDate(a.date_naissance)} (${formatAge(a.age)})`],
    ['Lieu de naissance', a.lieu_naissance],
    ['Nationalité', a.nationalite],
  ]
})

const coordonnees = computed<[string, string][]>(() => {
  const c = agent.value?.coordonnees
  if (!c) return []
  const urgence = [c.urgence_nom, c.urgence_lien && `(${c.urgence_lien})`, c.urgence_telephone]
    .filter(Boolean)
    .join(' ')
  return [
    ['Adresse', [c.adresse, c.commune, c.ville].filter(Boolean).join(', ')],
    ['Téléphone', [c.telephone, c.telephone_secondaire].filter(Boolean).join(' · ')],
    ['Courriel', c.courriel || '—'],
    ["En cas d'urgence", urgence || '—'],
  ]
})
</script>

<template>
  <div class="page">
    <Message v-if="error" severity="error" :closable="false" data-test="fiche-error">
      La fiche n'a pas pu être chargée : {{ error }}
    </Message>

    <div v-else-if="introuvable" class="sy-card" data-test="fiche-introuvable">
      <p>Agent introuvable.</p>
      <RouterLink :to="{ name: 'agents' }">Retour à la liste des agents</RouterLink>
    </div>

    <p v-else-if="loading" class="sy-muted" data-test="fiche-loading">Chargement…</p>

    <template v-else-if="agent">
      <header class="sy-card entete" data-test="fiche-entete">
        <div class="titre">
          <h1 class="nom" data-test="fiche-nom">{{ nomComplet(agent) }}</h1>
          <span class="sy-num sy-muted">{{ agent.matricule }}</span>
          <Tag
            :value="agent.statut_libelle"
            :severity="statutSeverity(agent.statut)"
            data-test="fiche-statut"
          />
          <Tag
            v-if="agent.date_sortie"
            :value="`Sorti le ${formatDate(agent.date_sortie)}`"
            severity="danger"
            data-test="fiche-date-sortie"
          />
          <Tag
            v-if="agent.reprise_attendue"
            :value="`Reprise attendue depuis le ${formatDate(agent.reprise_attendue)}`"
            severity="warn"
            data-test="fiche-reprise-attendue"
          />
        </div>
        <div class="actions sy-no-print">
          <Button
            label="Imprimer"
            icon="pi pi-print"
            severity="secondary"
            outlined
            data-test="fiche-imprimer"
            @click="imprimer"
          />
          <Button
            as="router-link"
            :to="{ name: 'agents-pieces', query: { agent: String(agent.id) } }"
            label="Pièces"
            icon="pi pi-folder-open"
            severity="secondary"
            outlined
            data-test="fiche-pieces"
          />
        </div>
        <dl class="chiffres">
          <div>
            <dt>Âge</dt>
            <dd data-test="fiche-age">{{ formatAge(agent.age) }}</dd>
          </div>
          <div>
            <dt>Ancienneté</dt>
            <dd data-test="fiche-anciennete">{{ formatAnciennete(agent.anciennete) }}</dd>
            <dd
              v-for="ligne in detailAnciennete(agent.anciennete)"
              :key="ligne"
              class="precision"
              data-test="fiche-anciennete-detail"
            >
              {{ ligne }}
            </dd>
          </div>
          <div>
            <dt>Engagé le</dt>
            <dd class="sy-num" data-test="fiche-engagement">
              {{ formatDate(agent.date_engagement) }}
            </dd>
            <dd v-if="agent.stagiaire" class="precision">
              <RouterLink
                :to="{ name: 'stagiaires-fiche', params: { id: String(agent.stagiaire) } }"
                data-test="fiche-stagiaire"
                >Ancien stagiaire</RouterLink
              >
            </dd>
            <dd v-if="agent.journalier" class="precision">
              <RouterLink
                :to="{ name: 'journaliers-fiche', params: { id: String(agent.journalier) } }"
                data-test="fiche-journalier"
                >Ancien journalier</RouterLink
              >
            </dd>
          </div>
          <div v-if="agent.retraite_prevue">
            <dt>Retraite prévue le</dt>
            <dd data-test="fiche-retraite">
              <span class="sy-num">{{ formatDate(agent.retraite_prevue.date) }}</span>
              ({{ agent.retraite_prevue.motif_nom }})
            </dd>
            <dd
              v-if="agent.retraite_prevue.marque || remarques(agent.retraite_prevue).length"
              class="precision"
            >
              <Tag
                v-if="agent.retraite_prevue.marque"
                :value="MARQUES[agent.retraite_prevue.marque].label"
                :severity="MARQUES[agent.retraite_prevue.marque].severity"
                data-test="fiche-retraite-marque"
              />
              <span v-for="note in remarques(agent.retraite_prevue)" :key="note">
                {{ note }}
              </span>
            </dd>
          </div>
        </dl>
      </header>

      <Message
        v-if="agent.engagement"
        :severity="agent.engagement.statut === 'rejetee' ? 'error' : 'warn'"
        :closable="false"
        class="sy-no-print"
        data-test="fiche-engagement-validation"
      >
        <template v-if="agent.engagement.statut === 'rejetee'">
          L'engagement a été rejeté : « {{ agent.engagement.dernier_motif }} ». Corrigez-le puis
          soumettez-le à nouveau depuis la chronologie.
        </template>
        <template v-else-if="agent.engagement.statut === 'brouillon'">
          L'engagement est un brouillon : joignez ses pièces puis soumettez-le pour validation. Il
          n'entre en vigueur qu'une fois validé.
        </template>
        <template v-else>
          L'engagement est {{ agent.engagement.statut_libelle.toLowerCase() }} : il entre en vigueur
          une fois validé.
        </template>
      </Message>

      <div class="grille">
        <section class="sy-card" data-test="fiche-poste">
          <h2 class="sy-card-title titre-carte">
            <span class="sy-icon"><i class="pi pi-briefcase" aria-hidden="true" /></span>
            Poste actuel
          </h2>
          <dl class="liste">
            <dt>Service</dt>
            <dd>
              <template v-if="agent.affectation_actuelle">
                <span class="sy-num" data-test="fiche-chemin">{{ chemin.join(' › ') }}</span>
                <span class="sy-muted bloc">{{ agent.affectation_actuelle.unite_nom }}</span>
              </template>
              <template v-else>—</template>
            </dd>
            <dt>Fonction</dt>
            <dd>{{ agent.affectation_actuelle?.fonction_nom ?? '—' }}</dd>
            <template v-if="agent.interim_actuel">
              <dt>Intérim</dt>
              <dd data-test="fiche-interim">
                {{ agent.interim_actuel.fonction_nom }}, {{ agent.interim_actuel.unite_code }}
                <span class="sy-muted bloc"
                  >jusqu'au {{ formatDate(agent.interim_actuel.date_fin) }}</span
                >
              </dd>
            </template>
            <dt>Grade</dt>
            <dd data-test="fiche-grade">
              <template v-if="agent.classement_actuel">
                {{ agent.classement_actuel.grade_code }} — {{ agent.classement_actuel.grade_nom }},
                échelon {{ agent.classement_actuel.echelon_numero }}
                <span class="sy-muted"
                  >(catégorie {{ agent.classement_actuel.categorie_code }})</span
                >
              </template>
              <template v-else>—</template>
            </dd>
            <dt>Contrat</dt>
            <dd data-test="fiche-contrat">
              <template v-if="agent.contrat_actuel">
                {{ agent.contrat_actuel.type_nom }} ({{ agent.contrat_actuel.type_code }})
                <span class="bloc sy-muted">
                  <template v-if="agent.contrat_actuel.date_fin">
                    du {{ formatDate(agent.contrat_actuel.date_debut) }} au
                    {{ formatDate(agent.contrat_actuel.date_fin) }}
                  </template>
                  <template v-else>
                    depuis le {{ formatDate(agent.contrat_actuel.date_debut) }}
                  </template>
                </span>
                <span v-if="agent.contrat_actuel.fin_periode_essai" class="bloc sy-muted">
                  Fin de la période d'essai le
                  {{ formatDate(agent.contrat_actuel.fin_periode_essai) }}
                </span>
              </template>
              <template v-else>Aucun contrat en cours</template>
            </dd>
          </dl>
        </section>

        <section class="sy-card" data-test="fiche-identite">
          <h2 class="sy-card-title titre-carte">
            <span class="sy-icon"><i class="pi pi-id-card" aria-hidden="true" /></span>
            Identité
          </h2>
          <dl class="liste">
            <template v-for="[label, value] in identite" :key="label">
              <dt>{{ label }}</dt>
              <dd>{{ value }}</dd>
            </template>
          </dl>
        </section>

        <section v-if="voitCoordonnees" class="sy-card" data-test="fiche-coordonnees">
          <h2 class="sy-card-title titre-carte">
            <span class="sy-icon"><i class="pi pi-phone" aria-hidden="true" /></span>
            Coordonnées
          </h2>
          <dl v-if="coordonnees.length" class="liste">
            <template v-for="[label, value] in coordonnees" :key="label">
              <dt>{{ label }}</dt>
              <dd>{{ value }}</dd>
            </template>
          </dl>
          <p v-else class="sy-muted" data-test="fiche-coordonnees-vides">Non renseignées.</p>
        </section>

        <section v-if="voitPaie" class="sy-card" data-test="fiche-compte">
          <h2 class="sy-card-title titre-carte">
            <span class="sy-icon"><i class="pi pi-building-columns" aria-hidden="true" /></span>
            Compte bancaire
          </h2>
          <dl v-if="comptes?.compte_actuel" class="liste">
            <dt>Banque</dt>
            <dd>
              {{ comptes.compte_actuel.banque_nom }} ({{ comptes.compte_actuel.banque_code }})
            </dd>
            <dt>Numéro</dt>
            <dd class="sy-num">{{ comptes.compte_actuel.numero }}</dd>
            <dt>Depuis le</dt>
            <dd class="sy-num">{{ formatDate(comptes.compte_actuel.date_effet) }}</dd>
          </dl>
          <p v-else class="sy-muted">Aucun compte en vigueur.</p>
          <p v-if="compteOuvert" class="sy-muted" data-test="fiche-compte-attente">
            Nouveau compte : {{ compteOuvert.banque_code }}
            <span class="sy-num">{{ compteOuvert.numero }}</span
            >, {{ compteOuvert.statut_libelle.toLowerCase() }}
          </p>
        </section>
        <CarriereCard :agent-id="agent.id" @change="charger(agent.id)" />
        <AbsencesCard
          :agent-id="agent.id"
          :feminin="agent.sexe === 'F'"
          @change="charger(agent.id)"
        />
        <CongeAnnuelCard :agent-id="agent.id" />
        <HeuresSupCard :agent="agent" />
        <FormationsCard :agent-id="agent.id" />
        <DocumentsEditesCard v-if="auth.can('editions.view_documentedite')" :agent-id="agent.id" />
        <section class="sy-card" data-test="fiche-dependants">
          <h2 class="sy-card-title titre-carte">
            <span class="sy-icon"><i class="pi pi-users" aria-hidden="true" /></span>
            Dépendants
          </h2>
          <dl
            v-if="agent.conjoints.length || agent.enfants.length"
            class="liste"
            data-test="fiche-dependants-liste"
          >
            <template v-for="conjoint in agent.conjoints" :key="`c${conjoint.id}`">
              <dt :class="{ termine: termine(conjoint) }">Épouse</dt>
              <dd :class="{ termine: termine(conjoint) }" data-test="fiche-conjoint">
                {{ nomComplet(conjoint) }}
                <Tag
                  v-if="conjoint.operation && conjoint.operation.statut !== 'validee'"
                  :value="conjoint.operation.statut_libelle"
                  :severity="statutOperationSeverity(conjoint.operation.statut)"
                  data-test="fiche-conjoint-statut"
                />
                <Button
                  v-if="peutCorrigerConjoint(conjoint)"
                  label="Corriger"
                  icon="pi pi-pencil"
                  size="small"
                  text
                  class="sy-no-print"
                  data-test="fiche-conjoint-corriger"
                  @click="ouvrirConjoint(conjoint)"
                />
                <Button
                  v-if="peutTerminer(conjoint)"
                  label="Fin de qualité"
                  icon="pi pi-times-circle"
                  size="small"
                  text
                  class="sy-no-print"
                  data-test="fiche-fin-ajouter"
                  @click="ouvrirFin('conjoint', conjoint)"
                />
                <span class="bloc sy-muted">
                  Née le {{ formatDate(conjoint.date_naissance) }} à {{ conjoint.lieu_naissance }},
                  mariée le
                  {{ formatDate(conjoint.date_mariage) }}
                </span>
                <span v-if="conjoint.fin" class="bloc fin" data-test="fiche-fin">
                  Fin : {{ conjoint.fin.motif_libelle.toLowerCase() }} le
                  {{ formatDate(conjoint.fin.date_fin) }}
                  <Tag
                    v-if="finEnCours(conjoint.fin)"
                    :value="conjoint.fin.operation!.statut_libelle"
                    :severity="statutOperationSeverity(conjoint.fin.operation!.statut)"
                    data-test="fiche-fin-statut"
                  />
                  <Button
                    v-if="peutCorrigerFin(conjoint)"
                    label="Corriger"
                    icon="pi pi-pencil"
                    size="small"
                    text
                    class="sy-no-print"
                    data-test="fiche-fin-corriger"
                    @click="ouvrirFin('conjoint', conjoint)"
                  />
                </span>
              </dd>
            </template>
            <template v-for="enfant in agent.enfants" :key="`e${enfant.id}`">
              <dt :class="{ termine: termine(enfant) }">
                {{ enfant.sexe === 'F' ? 'Fille' : 'Fils' }}
              </dt>
              <dd :class="{ termine: termine(enfant) }" data-test="fiche-enfant">
                {{ nomComplet(enfant) }}
                <Tag
                  v-if="enfant.operation && enfant.operation.statut !== 'validee'"
                  :value="enfant.operation.statut_libelle"
                  :severity="statutOperationSeverity(enfant.operation.statut)"
                  data-test="fiche-enfant-statut"
                />
                <Button
                  v-if="peutCorrigerEnfant(enfant)"
                  label="Corriger"
                  icon="pi pi-pencil"
                  size="small"
                  text
                  class="sy-no-print"
                  data-test="fiche-enfant-corriger"
                  @click="ouvrirEnfant(enfant)"
                />
                <Button
                  v-if="peutTerminer(enfant)"
                  label="Fin de qualité"
                  icon="pi pi-times-circle"
                  size="small"
                  text
                  class="sy-no-print"
                  data-test="fiche-fin-ajouter"
                  @click="ouvrirFin('enfant', enfant)"
                />
                <span class="bloc sy-muted">
                  {{ enfant.sexe === 'F' ? 'Née' : 'Né' }} le
                  {{ formatDate(enfant.date_naissance) }} à {{ enfant.lieu_naissance }},
                  {{ formatAge(enfant.age) }}
                </span>
                <span v-if="enfant.fin" class="bloc fin" data-test="fiche-fin">
                  Fin : {{ enfant.fin.motif_libelle.toLowerCase() }} le
                  {{ formatDate(enfant.fin.date_fin) }}
                  <Tag
                    v-if="finEnCours(enfant.fin)"
                    :value="enfant.fin.operation!.statut_libelle"
                    :severity="statutOperationSeverity(enfant.fin.operation!.statut)"
                    data-test="fiche-fin-statut"
                  />
                  <Button
                    v-if="peutCorrigerFin(enfant)"
                    label="Corriger"
                    icon="pi pi-pencil"
                    size="small"
                    text
                    class="sy-no-print"
                    data-test="fiche-fin-corriger"
                    @click="ouvrirFin('enfant', enfant)"
                  />
                </span>
                <span
                  v-else-if="passeLimite(enfant)"
                  class="bloc fin"
                  data-test="fiche-enfant-limite"
                >
                  25 ans révolus le {{ formatDate(enfant.date_limite) }}
                </span>
              </dd>
            </template>
          </dl>
          <p
            v-if="!agent.conjoints.length && !agent.enfants.length"
            class="sy-muted"
            data-test="fiche-dependants-vide"
          >
            Aucun dépendant enregistré.
          </p>
          <div class="actions-carte sy-no-print">
            <Button
              v-if="peutAjouterConjoint"
              label="Ajouter l'épouse"
              icon="pi pi-plus"
              size="small"
              severity="secondary"
              outlined
              data-test="fiche-conjoint-ajouter"
              @click="ouvrirConjoint(null)"
            />
            <Button
              v-if="peutAjouterEnfant"
              label="Ajouter un enfant"
              icon="pi pi-plus"
              size="small"
              severity="secondary"
              outlined
              data-test="fiche-enfant-ajouter"
              @click="ouvrirEnfant(null)"
            />
          </div>
          <ConjointDialog
            v-if="auth.can('agents.add_conjoint') || auth.can('agents.change_conjoint')"
            v-model:visible="conjointDialogue"
            :agent-id="agent.id"
            :conjoint="conjointChoisi"
            @enregistre="conjointEnregistre"
          />
          <FinDependanceDialog
            v-if="auth.can('agents.add_findependance') || auth.can('agents.change_findependance')"
            v-model:visible="finDialogue"
            :agent-id="agent.id"
            :dependant="cible"
            @enregistre="finEnregistree"
          />
          <EnfantDialog
            v-if="auth.can('agents.add_enfant') || auth.can('agents.change_enfant')"
            v-model:visible="enfantDialogue"
            :agent-id="agent.id"
            :enfant="enfantChoisi"
            @enregistre="enfantEnregistre"
          />
        </section>
      </div>

      <section class="sy-card chronologie-carte" data-test="fiche-chronologie">
        <h2 class="sy-card-title titre-carte">
          <span class="sy-icon"><i class="pi pi-history" aria-hidden="true" /></span>
          Chronologie
        </h2>
        <ol v-if="etapes.length" class="chronologie">
          <li v-for="etape in etapes" :key="etape.cle" class="etape" data-test="fiche-etape">
            <div class="etape-entete">
              <span class="sy-num date">{{ formatDate(etape.date) }}</span>
              <strong data-test="fiche-etape-libelle">{{ etape.libelle }}</strong>
              <Tag
                :value="etatPieces(etape.manquantes)"
                :severity="etape.manquantes ? 'warn' : 'success'"
                data-test="fiche-etape-pieces"
              />
              <Tag
                v-if="etape.operation && etape.operation.statut !== 'validee'"
                :value="etape.operation.statut_libelle"
                :severity="statutOperationSeverity(etape.operation.statut)"
                data-test="fiche-etape-validation"
              />
              <Button
                v-if="peutSoumettre(etape)"
                label="Soumettre"
                icon="pi pi-send"
                size="small"
                class="sy-no-print soumettre"
                :loading="soumission === etape.operation?.id"
                data-test="fiche-etape-soumettre"
                @click="soumettreEtape(etape)"
              />
            </div>
            <p
              v-if="etape.operation?.statut === 'rejetee' && etape.operation.dernier_motif"
              class="motif"
              data-test="fiche-etape-motif"
            >
              Rejetée : « {{ etape.operation.dernier_motif }} »
            </p>
            <ul class="lignes">
              <li v-for="ligne in etape.lignes" :key="ligne.cle" data-test="fiche-ligne">
                <span class="sy-muted">{{ MODELE_LIBELLE[ligne.modele] }} :</span>
                {{ detailEvenement(ligne) }}
              </li>
            </ul>
          </li>
        </ol>
        <p v-else class="sy-muted" data-test="fiche-chronologie-vide">
          Aucun événement dans le dossier.
        </p>
      </section>

      <footer class="sy-print-only pied" data-test="fiche-pied">
        Fiche imprimée le {{ formatDate(localDate(new Date())) }} par {{ auth.displayName }} — SyRH,
        ARPTC
      </footer>
    </template>
  </div>
</template>

<style scoped>
.liste .termine {
  color: var(--sy-muted);
}

.fin {
  color: var(--sy-muted);
  font-style: italic;
}

.actions-carte {
  display: flex;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-3);
}

.actions-carte:empty {
  display: none;
}

.soumettre {
  margin-left: auto;
}

.motif {
  margin: var(--sy-space-1) 0 0;
  color: var(--sy-danger);
  font-size: 0.88rem;
}

.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-4);
}

.titre {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--sy-space-3);
}

.nom {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 600;
}

.actions {
  display: flex;
  gap: var(--sy-space-2);
  margin-left: auto;
}

.actions a {
  text-decoration: none;
}

.chiffres {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-5);
  margin: 0;
}

.chiffres dt {
  color: var(--sy-muted);
  font-size: 0.8rem;
}

.chiffres dd {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 600;
}

.chiffres dd.precision {
  font-size: 0.75rem;
  font-weight: 400;
  color: var(--sy-muted);
}

.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr));
  gap: var(--sy-space-4);
}

.titre-carte {
  margin: 0 0 var(--sy-space-4);
}

.liste {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--sy-space-2) var(--sy-space-4);
  margin: 0;
}

.liste dt {
  color: var(--sy-muted);
}

.liste dd {
  margin: 0;
  min-width: 0;
  overflow-wrap: break-word;
}

.bloc {
  display: block;
}

.pied {
  margin-top: var(--sy-space-4);
  color: var(--sy-muted);
  font-size: 0.85rem;
}

@media print {
  .page {
    gap: var(--sy-space-3);
  }

  .grille {
    grid-template-columns: 1fr 1fr;
  }

  .etape {
    break-inside: avoid;
  }

  .chronologie-carte {
    break-inside: auto;
  }
}

.chronologie {
  list-style: none;
  margin: 0;
  padding: 0;
  border-left: 2px solid var(--sy-border);
}

.etape {
  position: relative;
  padding: 0 0 var(--sy-space-4) var(--sy-space-4);
}

.etape::before {
  content: '';
  position: absolute;
  left: -0.4rem;
  top: 0.35rem;
  width: 0.7rem;
  height: 0.7rem;
  border-radius: 50%;
  background: var(--sy-surface);
  border: 2px solid var(--sy-muted);
}

.etape-entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
}

.date {
  min-width: 6rem;
}

.lignes {
  margin: var(--sy-space-2) 0 0;
  padding-left: var(--sy-space-4);
}
</style>
