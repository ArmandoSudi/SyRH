<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  annulerStage,
  etablirAttestation,
  fetchStagiaire,
  formatUsd,
  statutStageSeverity,
  type Changement,
  type StageFiche,
  type Stagiaire,
} from '@/features/stagiaires/api/stagiaires'
import DocumentsStagiaire from '@/features/stagiaires/components/DocumentsStagiaire.vue'
import FinStageDialog from '@/features/stagiaires/components/FinStageDialog.vue'
import MotifDialog from '@/features/stagiaires/components/MotifDialog.vue'
import StagiaireDialog from '@/features/stagiaires/components/StagiaireDialog.vue'
import { soumettre } from '@/features/validations/api/validations'
import {
  messagesErreur,
  modifiable,
  statutOperationSeverity,
} from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate, localDate } from '@/shared/utils/dates'

/**
 * The intern's page (interns D10): identity, internships with their changes, documents, and
 * the actions open to the reader. The API checks every right again.
 */
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const validations = useValidationsStore()

const stagiaire = ref<Stagiaire | null>(null)
const error = ref<string | null>(null)

const peutIdentite = computed(
  () => auth.can('stagiaires.change_stagiaire') || auth.can('stagiaires.corriger_identite'),
)
/** D18: once, with nothing waiting for validation. */
const peutEngager = computed(
  () =>
    auth.can('agents.add_agent') &&
    !!stagiaire.value &&
    !stagiaire.value.agent &&
    !stagiaire.value.stages.some((s) => s.statut === 'soumis' || enAttente(s)),
)
const peutChanger = computed(() => auth.can('stagiaires.change_stage'))

async function charger() {
  error.value = null
  const id = Number(route.params.id)
  try {
    const data = await fetchStagiaire(id)
    if (id === Number(route.params.id)) stagiaire.value = data
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
}
watch(
  () => route.params.id,
  (id) => {
    if (!id) return
    stagiaire.value = null
    void charger()
  },
  { immediate: true },
)

function actualiser(data: Stagiaire, summary: string) {
  stagiaire.value = data
  toast.add({ severity: 'success', summary, life: 4000 })
  void validations.rafraichir()
}

const enAttente = (stage: StageFiche) =>
  stage.changements.some(
    (c) => c.operation && ['soumise', 'a_approuver'].includes(c.operation.statut),
  )
const valide = (stage: StageFiche) => ['a_venir', 'en_cours', 'termine'].includes(stage.statut)
/** A validated internship with no change waiting, of an intern not hired since (D6, D18). */
const peutFinir = (stage: StageFiche) => peutAnnuler(stage) && !stagiaire.value?.agent
/** Not once the certificate is issued (D7). */
const peutAnnuler = (stage: StageFiche) =>
  peutChanger.value && valide(stage) && !enAttente(stage) && !stage.numero_attestation
/** From the actual last day (D14). */
const peutAttester = (stage: StageFiche) => peutAnnuler(stage) && stage.fin <= localDate(new Date())
const peutCorriger = (stage: StageFiche) =>
  peutChanger.value && modifiable(stage.operation?.statut) && !stagiaire.value?.agent
const peutSoumettre = (stage: StageFiche) =>
  peutCorriger(stage) && stage.operation?.auteur === auth.user?.id
/** Only the last one, by its author (D6). */
const peutReprendre = (stage: StageFiche, c: Changement) =>
  peutFinir(stage) &&
  c === stage.changements[stage.changements.length - 1] &&
  c.operation?.statut === 'rejetee' &&
  c.operation.auteur === auth.user?.id

const dialogue = ref(false)
const mode = ref<'identite' | 'stage'>('stage')
const stageChoisi = ref<StageFiche | null>(null)
function ouvrir(nouveau: 'identite' | 'stage', stage: StageFiche | null = null) {
  mode.value = nouveau
  stageChoisi.value = stage
  dialogue.value = true
}

const fin = ref(false)
const changementChoisi = ref<Changement | null>(null)
function ouvrirFin(stage: StageFiche, changement: Changement | null = null) {
  stageChoisi.value = stage
  changementChoisi.value = changement
  fin.value = true
}

const annulation = ref(false)
function ouvrirAnnulation(stage: StageFiche) {
  stageChoisi.value = stage
  annulation.value = true
}

const envoi = ref<number | null>(null)
async function soumettreStage(stage: StageFiche) {
  envoi.value = stage.id
  try {
    await soumettre(stage.operation!.id)
    actualiser(await fetchStagiaire(stage.stagiaire), 'Stage soumis à validation.')
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: 'Le stage ne peut pas être soumis',
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    envoi.value = null
  }
}

async function attester(stage: StageFiche) {
  envoi.value = stage.id
  try {
    await etablirAttestation(stage)
    await router.push(attestation(stage))
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: "L'attestation ne peut pas être établie",
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    envoi.value = null
  }
}
const attestation = (stage: StageFiche) => ({
  name: 'stagiaires-attestation',
  params: { id: stage.stagiaire, stage: stage.id },
})

const identite = computed(() => {
  const s = stagiaire.value
  if (!s) return []
  const lignes: [string, string][] = [
    ['Sexe', s.sexe === 'F' ? 'Féminin' : 'Masculin'],
    ['Naissance', `${formatDate(s.date_naissance)} à ${s.lieu_naissance}`],
    ['Nationalité', s.nationalite || '—'],
  ]
  if (s.telephone !== undefined) {
    lignes.push(['Téléphone', s.telephone || '—'], ['Courriel', s.courriel || '—'])
  }
  return lignes
})
</script>

<template>
  <div class="page">
    <RouterLink :to="{ name: 'stagiaires' }" class="retour sy-muted">
      <i class="pi pi-arrow-left" /> Retour aux stagiaires
    </RouterLink>
    <Message v-if="error" severity="error" :closable="false" data-test="stagiaire-error">
      Le stagiaire n'a pas pu être chargé : {{ error }}
    </Message>
    <p v-else-if="!stagiaire" class="sy-muted">Chargement…</p>
    <template v-else>
      <section class="sy-card">
        <div class="tete">
          <h1 data-test="stagiaire-nom">{{ stagiaire.nom_complet }}</h1>
          <Button
            v-if="peutIdentite"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            data-test="stagiaire-corriger"
            @click="ouvrir('identite')"
          />
          <Button
            v-if="peutEngager"
            as="router-link"
            :to="{ name: 'agents-nouveau', query: { stagiaire: String(stagiaire.id) } }"
            label="Engager"
            icon="pi pi-user-plus"
            size="small"
            class="engager"
            data-test="stagiaire-engager"
          />
        </div>
        <Message
          v-if="stagiaire.agent"
          severity="info"
          :closable="false"
          class="engage"
          data-test="stagiaire-agent"
        >
          Engagé comme agent :
          <RouterLink :to="{ name: 'agents-fiche', params: { id: stagiaire.agent.id } }">
            <span class="sy-num">{{ stagiaire.agent.matricule }}</span>
          </RouterLink>
        </Message>
        <dl class="identite" data-test="stagiaire-identite">
          <div v-for="[libelle, valeur] in identite" :key="libelle">
            <dt class="sy-muted">{{ libelle }}</dt>
            <dd>{{ valeur }}</dd>
          </div>
        </dl>
      </section>

      <section class="sy-card" data-test="stagiaire-stages">
        <h2 class="sy-card-title titre">
          <i class="pi pi-id-card" aria-hidden="true" />
          Stages
        </h2>
        <ol class="stages">
          <li v-for="s in stagiaire.stages" :key="s.id" data-test="stage">
            <div class="entete">
              <strong>{{ s.type_nom }}</strong>
              <span class="sy-num"
                >du {{ formatDate(s.date_debut) }} au {{ formatDate(s.fin) }}</span
              >
              <Tag :value="s.statut_libelle" :severity="statutStageSeverity(s.statut)" />
            </div>
            <div>
              {{ s.etablissement }}<template v-if="s.filiere">, {{ s.filiere }}</template>
            </div>
            <div class="sy-muted">
              {{ s.unite_nom }}. Encadreur :
              <RouterLink :to="{ name: 'agents-fiche', params: { id: s.encadreur.id } }">{{
                s.encadreur.nom
              }}</RouterLink>
            </div>
            <div v-if="s.prime" class="sy-num" data-test="stage-prime">
              Prime : {{ formatUsd(s.prime) }} par mois
            </div>
            <div v-if="s.operation?.dernier_motif" class="motif" data-test="stage-rejet">
              Rejeté : « {{ s.operation.dernier_motif }} »
            </div>
            <div v-if="s.statut === 'annule'" class="sy-muted" data-test="stage-annulation">
              Annulé le {{ formatDate(s.date_annulation?.slice(0, 10))
              }}<template v-if="s.annule_par_nom"> par {{ s.annule_par_nom }}</template> : «
              {{ s.motif_annulation }} »
            </div>
            <div v-if="s.numero_attestation" data-test="stage-attestation">
              <RouterLink :to="attestation(s)"
                >Attestation <span class="sy-num">{{ s.numero_attestation }}</span></RouterLink
              >
              <span class="sy-muted">
                établie le {{ formatDate(s.date_attestation)
                }}<template v-if="s.attestation_par_nom"> par {{ s.attestation_par_nom }}</template>
              </span>
            </div>
            <ul v-if="s.changements.length" class="changements">
              <li class="sy-muted">
                Dernier jour prévu à l'origine : {{ formatDate(s.date_fin) }}
              </li>
              <li v-for="c in s.changements" :key="c.id" data-test="changement">
                <div class="entete">
                  <span class="sy-num">Dernier jour au {{ formatDate(c.date_fin) }}</span>
                  <Tag
                    v-if="c.operation"
                    :value="c.operation.statut_libelle"
                    :severity="statutOperationSeverity(c.operation.statut)"
                  />
                  <Button
                    v-if="peutReprendre(s, c)"
                    label="Corriger et soumettre"
                    icon="pi pi-pencil"
                    size="small"
                    text
                    data-test="changement-corriger"
                    @click="ouvrirFin(s, c)"
                  />
                </div>
                <div class="sy-muted">{{ c.motif }}</div>
                <div v-if="c.operation?.dernier_motif" class="motif">
                  Rejetée : « {{ c.operation.dernier_motif }} »
                </div>
              </li>
            </ul>
            <div class="actions">
              <Button
                v-if="peutSoumettre(s)"
                label="Soumettre"
                icon="pi pi-send"
                size="small"
                text
                :loading="envoi === s.id"
                data-test="stage-soumettre"
                @click="soumettreStage(s)"
              />
              <Button
                v-if="peutCorriger(s)"
                label="Corriger"
                icon="pi pi-pencil"
                size="small"
                text
                data-test="stage-corriger"
                @click="ouvrir('stage', s)"
              />
              <Button
                v-if="peutAttester(s)"
                label="Établir l'attestation"
                icon="pi pi-file"
                size="small"
                text
                :loading="envoi === s.id"
                data-test="stage-attester"
                @click="attester(s)"
              />
              <Button
                v-if="peutFinir(s)"
                label="Prolonger ou terminer"
                icon="pi pi-calendar-plus"
                size="small"
                text
                data-test="stage-finir"
                @click="ouvrirFin(s)"
              />
              <Button
                v-if="peutAnnuler(s)"
                label="Annuler le stage"
                icon="pi pi-times"
                size="small"
                text
                severity="danger"
                data-test="stage-annuler"
                @click="ouvrirAnnulation(s)"
              />
            </div>
          </li>
        </ol>
        <Button
          v-if="auth.can('stagiaires.add_stage') && !stagiaire.agent"
          label="Ajouter un stage"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          data-test="stage-ajouter"
          @click="ouvrir('stage')"
        />
      </section>

      <DocumentsStagiaire v-if="stagiaire.documents" :stagiaire="stagiaire" @change="actualiser" />

      <StagiaireDialog
        v-model:visible="dialogue"
        :mode="mode"
        :stagiaire="stagiaire"
        :stage="stageChoisi"
        @enregistre="
          (s, soumis) => actualiser(s, soumis ? 'Stage soumis à validation.' : 'Enregistré.')
        "
      />
      <FinStageDialog
        v-model:visible="fin"
        :stage="stageChoisi"
        :changement="changementChoisi"
        @enregistre="(s) => actualiser(s, 'Nouveau dernier jour soumis à validation.')"
      />
      <MotifDialog
        v-model:visible="annulation"
        titre="Annuler le stage"
        texte="Pour un stage qui n'a pas eu lieu. Il reste sur la fiche et dans le journal, mais ne compte plus."
        action="Annuler le stage"
        :envoyer="(motif) => annulerStage(stageChoisi!, motif)"
        @fait="(s) => actualiser(s, 'Stage annulé.')"
      />
    </template>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.retour {
  text-decoration: none;
}

.tete,
.entete,
.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.actions:empty {
  display: none;
}

.tete h1 {
  margin: 0;
  font-size: 1.4rem;
}

.titre {
  margin: 0 0 var(--sy-space-4);
}

.engager {
  margin-left: auto;
  text-decoration: none;
}

.engage {
  margin-top: var(--sy-space-3);
}

.engage a {
  color: inherit;
  font-weight: 600;
}

.identite {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(12rem, 100%), 1fr));
  gap: var(--sy-space-3);
  margin: var(--sy-space-3) 0 0;
}

.identite dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.stages,
.changements {
  list-style: none;
  margin: 0 0 var(--sy-space-4);
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.changements {
  margin: var(--sy-space-2) 0 0;
  padding-left: var(--sy-space-3);
  border-left: 2px solid var(--sy-border);
  gap: var(--sy-space-2);
}

.stages li {
  min-width: 0;
  overflow-wrap: break-word;
}

.stages a {
  color: inherit;
}

.motif {
  color: var(--sy-danger);
}
</style>
