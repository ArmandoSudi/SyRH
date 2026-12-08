<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  enAttente,
  estValide,
  formatUsd,
  statutPeriodeSeverity,
  type Changement,
  type NouvelleFin,
} from '@/features/registres/api/registres'
import ChangementsPeriode from '@/features/registres/components/ChangementsPeriode.vue'
import DocumentsPersonne from '@/features/registres/components/DocumentsPersonne.vue'
import FinDialog from '@/features/registres/components/FinDialog.vue'
import MotifDialog from '@/features/registres/components/MotifDialog.vue'
import PersonneEntete from '@/features/registres/components/PersonneEntete.vue'
import {
  annulerStage,
  changerFin,
  deposerDocument,
  documentStagiaireUrl,
  etablirAttestation,
  fetchStagiaire,
  retirerDocument,
  type StageFiche,
  type Stagiaire,
} from '@/features/stagiaires/api/stagiaires'
import StagiaireDialog from '@/features/stagiaires/components/StagiaireDialog.vue'
import { soumettre } from '@/features/validations/api/validations'
import { messagesErreur, modifiable } from '@/features/validations/components/statuts'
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

/** A validated internship with no change waiting, of an intern not hired since (D6, D18). */
const peutFinir = (stage: StageFiche) => peutAnnuler(stage) && !stagiaire.value?.agent
/** Not once the certificate is issued (D7). */
const peutAnnuler = (stage: StageFiche) =>
  peutChanger.value && estValide(stage) && !enAttente(stage) && !stage.numero_attestation
/** From the actual last day (D14). */
const peutAttester = (stage: StageFiche) => peutAnnuler(stage) && stage.fin <= localDate(new Date())
const peutCorriger = (stage: StageFiche) =>
  peutChanger.value && modifiable(stage.operation?.statut) && !stagiaire.value?.agent
const peutSoumettre = (stage: StageFiche) =>
  peutCorriger(stage) && stage.operation?.auteur === auth.user?.id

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
      <PersonneEntete
        registre="stagiaire"
        :personne="stagiaire"
        :libre="!stagiaire.stages.some((s) => s.statut === 'soumis' || enAttente(s))"
        @corriger="ouvrir('identite')"
      />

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
              <Tag :value="s.statut_libelle" :severity="statutPeriodeSeverity(s.statut)" />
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
            <ChangementsPeriode
              :periode="s"
              :modifiable="peutFinir(s)"
              @corriger="(c) => ouvrirFin(s, c)"
            />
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

      <DocumentsPersonne
        v-if="stagiaire.documents"
        registre="stagiaire"
        :documents="stagiaire.documents"
        exemple="Convention de stage"
        :url="(id) => documentStagiaireUrl(stagiaire!.id, id)"
        :deposer="(titre, fichier) => deposerDocument(stagiaire!.id, titre, fichier)"
        :retirer="(id, motif) => retirerDocument(stagiaire!.id, id, motif)"
        @change="actualiser"
      />

      <StagiaireDialog
        v-model:visible="dialogue"
        :mode="mode"
        :stagiaire="stagiaire"
        :stage="stageChoisi"
        @enregistre="
          (s, soumis) => actualiser(s, soumis ? 'Stage soumis à validation.' : 'Enregistré.')
        "
      />
      <FinDialog
        v-model:visible="fin"
        titre="Prolonger ou terminer le stage"
        :periode="stageChoisi"
        :changement="changementChoisi"
        :envoyer="(data: NouvelleFin) => changerFin(stageChoisi!, data, changementChoisi)"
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

.titre {
  margin: 0 0 var(--sy-space-4);
}

.stages {
  list-style: none;
  margin: 0 0 var(--sy-space-4);
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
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
