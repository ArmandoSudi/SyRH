<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  annulerEngagement,
  changerFin,
  deposerDocument,
  documentUrl,
  fetchJournalier,
  retirerDocument,
  type EngagementFiche,
  type Journalier,
} from '@/features/journaliers/api/journaliers'
import JournalierDialog from '@/features/journaliers/components/JournalierDialog.vue'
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
import { soumettre } from '@/features/validations/api/validations'
import { messagesErreur, modifiable } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate } from '@/shared/utils/dates'

/**
 * The day labourer's page (day labourers D17): identity, engagements with their changes,
 * documents, and the actions open to the reader. The API checks every right again.
 */
const auth = useAuthStore()
const route = useRoute()
const toast = useToast()
const validations = useValidationsStore()

const journalier = ref<Journalier | null>(null)
const error = ref<string | null>(null)

const peutChanger = computed(() => auth.can('journaliers.change_engagement'))

async function charger() {
  error.value = null
  const id = Number(route.params.id)
  try {
    const data = await fetchJournalier(id)
    if (id === Number(route.params.id)) journalier.value = data
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
}
watch(
  () => route.params.id,
  (id) => {
    if (!id) return
    journalier.value = null
    void charger()
  },
  { immediate: true },
)

function actualiser(data: Journalier, summary: string) {
  journalier.value = data
  toast.add({ severity: 'success', summary, life: 4000 })
  void validations.rafraichir()
}

/** A validated engagement with no change waiting, of someone not hired since (D5, D16). */
const peutFinir = (engagement: EngagementFiche) => stable(engagement) && !journalier.value?.agent
const stable = (engagement: EngagementFiche) =>
  peutChanger.value && estValide(engagement) && !enAttente(engagement)
/** Not once a day is worked (D6). */
const peutAnnuler = (engagement: EngagementFiche) => stable(engagement) && !engagement.jours_prestes
const peutCorriger = (engagement: EngagementFiche) =>
  peutChanger.value && modifiable(engagement.operation?.statut) && !journalier.value?.agent
const peutSoumettre = (engagement: EngagementFiche) =>
  peutCorriger(engagement) && engagement.operation?.auteur === auth.user?.id

const dialogue = ref(false)
const mode = ref<'identite' | 'engagement'>('engagement')
const choisi = ref<EngagementFiche | null>(null)
function ouvrir(nouveau: 'identite' | 'engagement', engagement: EngagementFiche | null = null) {
  mode.value = nouveau
  choisi.value = engagement
  dialogue.value = true
}

const fin = ref(false)
const changementChoisi = ref<Changement | null>(null)
function ouvrirFin(engagement: EngagementFiche, changement: Changement | null = null) {
  choisi.value = engagement
  changementChoisi.value = changement
  fin.value = true
}

const annulation = ref(false)
function ouvrirAnnulation(engagement: EngagementFiche) {
  choisi.value = engagement
  annulation.value = true
}

const envoi = ref<number | null>(null)
async function soumettreEngagement(engagement: EngagementFiche) {
  envoi.value = engagement.id
  try {
    await soumettre(engagement.operation!.id)
    actualiser(await fetchJournalier(engagement.journalier), 'Engagement soumis à validation.')
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: "L'engagement ne peut pas être soumis",
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    envoi.value = null
  }
}
</script>

<template>
  <div class="page">
    <RouterLink :to="{ name: 'journaliers' }" class="retour sy-muted">
      <i class="pi pi-arrow-left" /> Retour aux journaliers
    </RouterLink>
    <Message v-if="error" severity="error" :closable="false" data-test="journalier-error">
      Le journalier n'a pas pu être chargé : {{ error }}
    </Message>
    <p v-else-if="!journalier" class="sy-muted">Chargement…</p>
    <template v-else>
      <PersonneEntete
        registre="journalier"
        :personne="journalier"
        :libre="!journalier.engagements.some((e) => e.statut === 'soumis' || enAttente(e))"
        @corriger="ouvrir('identite')"
      />

      <section class="sy-card" data-test="journalier-engagements">
        <h2 class="sy-card-title titre">
          <i class="pi pi-hammer" aria-hidden="true" />
          Engagements
        </h2>
        <ol class="engagements">
          <li v-for="e in journalier.engagements" :key="e.id" data-test="engagement">
            <div class="entete">
              <strong>{{ e.tache }}</strong>
              <span class="sy-num"
                >du {{ formatDate(e.date_debut) }} au {{ formatDate(e.fin) }}</span
              >
              <Tag :value="e.statut_libelle" :severity="statutPeriodeSeverity(e.statut)" />
            </div>
            <div class="sy-muted">{{ e.unite_nom }}</div>
            <div v-if="e.taux" class="sy-num" data-test="engagement-taux">
              Taux : {{ formatUsd(e.taux) }} par jour<template v-if="e.jours_prestes !== undefined"
                >, jours prestés : {{ e.jours_prestes }}</template
              >
            </div>
            <div v-if="e.operation?.dernier_motif" class="motif" data-test="engagement-rejet">
              Rejeté : « {{ e.operation.dernier_motif }} »
            </div>
            <div v-if="e.statut === 'annule'" class="sy-muted" data-test="engagement-annulation">
              Annulé le {{ formatDate(e.date_annulation?.slice(0, 10))
              }}<template v-if="e.annule_par_nom"> par {{ e.annule_par_nom }}</template> : «
              {{ e.motif_annulation }} »
            </div>
            <ChangementsPeriode
              :periode="e"
              :modifiable="peutFinir(e)"
              @corriger="(c) => ouvrirFin(e, c)"
            />
            <div class="actions">
              <Button
                v-if="peutSoumettre(e)"
                label="Soumettre"
                icon="pi pi-send"
                size="small"
                text
                :loading="envoi === e.id"
                data-test="engagement-soumettre"
                @click="soumettreEngagement(e)"
              />
              <Button
                v-if="peutCorriger(e)"
                label="Corriger"
                icon="pi pi-pencil"
                size="small"
                text
                data-test="engagement-corriger"
                @click="ouvrir('engagement', e)"
              />
              <Button
                v-if="peutFinir(e)"
                label="Prolonger ou terminer"
                icon="pi pi-calendar-plus"
                size="small"
                text
                data-test="engagement-finir"
                @click="ouvrirFin(e)"
              />
              <Button
                v-if="peutAnnuler(e)"
                label="Annuler l'engagement"
                icon="pi pi-times"
                size="small"
                text
                severity="danger"
                data-test="engagement-annuler"
                @click="ouvrirAnnulation(e)"
              />
            </div>
          </li>
        </ol>
        <Button
          v-if="auth.can('journaliers.add_engagement') && !journalier.agent"
          label="Ajouter un engagement"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          data-test="engagement-ajouter"
          @click="ouvrir('engagement')"
        />
      </section>

      <DocumentsPersonne
        v-if="journalier.documents"
        registre="journalier"
        :documents="journalier.documents"
        exemple="Carte d'électeur"
        :url="(id) => documentUrl(journalier!.id, id)"
        :deposer="(titre, fichier) => deposerDocument(journalier!.id, titre, fichier)"
        :retirer="(id, motif) => retirerDocument(journalier!.id, id, motif)"
        @change="actualiser"
      />

      <JournalierDialog
        v-model:visible="dialogue"
        :mode="mode"
        :journalier="journalier"
        :engagement="choisi"
        @enregistre="
          (s, soumis) => actualiser(s, soumis ? 'Engagement soumis à validation.' : 'Enregistré.')
        "
      />
      <FinDialog
        v-model:visible="fin"
        titre="Prolonger ou terminer l'engagement"
        :periode="choisi"
        :changement="changementChoisi"
        :envoyer="(data: NouvelleFin) => changerFin(choisi!, data, changementChoisi)"
        @enregistre="(s) => actualiser(s, 'Nouveau dernier jour soumis à validation.')"
      />
      <MotifDialog
        v-model:visible="annulation"
        titre="Annuler l'engagement"
        texte="Pour un engagement qui n'a pas eu lieu. Il reste sur la fiche et dans le journal, mais ne compte plus."
        action="Annuler l'engagement"
        :envoyer="(motif) => annulerEngagement(choisi!, motif)"
        @fait="(s) => actualiser(s, 'Engagement annulé.')"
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

.engagements {
  list-style: none;
  margin: 0 0 var(--sy-space-4);
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.engagements li {
  min-width: 0;
  overflow-wrap: break-word;
}

.engagements a {
  color: inherit;
}

.motif {
  color: var(--sy-danger);
}
</style>
