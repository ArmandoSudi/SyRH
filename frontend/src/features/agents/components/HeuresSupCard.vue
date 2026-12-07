<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'

import type { StatutAbsence } from '@/features/agents/api/absences'
import type { AgentResume } from '@/features/agents/api/agents'
import { documentUrl } from '@/features/agents/api/documents'
import {
  annulerHeures,
  fetchHeuresAgent,
  formatMinutes,
  horaire,
  repartition,
  type HeuresFiche,
  type HeuresSup,
} from '@/features/agents/api/heuresSup'
import HeuresSupDialog from '@/features/agents/components/HeuresSupDialog.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import { soumettre } from '@/features/validations/api/validations'
import {
  messagesErreur,
  modifiable,
  statutOperationSeverity,
} from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate, nomMois } from '@/shared/utils/dates'

/**
 * The « Heures supplémentaires » section of the agent's fiche (overtime D14): the entries,
 * newest first, and the current month's total. Administration du personnel adds them,
 * corrects and submits again a rejected one, cancels a validated one.
 */
const props = defineProps<{ agent: AgentResume }>()

const auth = useAuthStore()
const toast = useToast()
const route = useRoute()
const validations = useValidationsStore()

const fiche = ref<HeuresFiche | null>(null)
const error = ref<string | null>(null)

const peutAjouter = computed(() => auth.can('agents.add_heuressup'))
const peutChanger = computed(() => auth.can('agents.change_heuressup'))

async function charger() {
  error.value = null
  try {
    fiche.value = await fetchHeuresAgent(props.agent.id)
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  // The « Heures supplémentaires » page links here (D12).
  if (route.hash === '#heures-sup') {
    await nextTick()
    document.getElementById('heures-sup')?.scrollIntoView({ block: 'start' })
  }
}

watch(
  () => props.agent.id,
  () => {
    fiche.value = null
    void charger()
  },
  { immediate: true },
)

const total = computed(() => {
  const f = fiche.value
  if (!f || !(f.validees || f.en_attente)) return null
  const parts = [`${formatMinutes(f.validees)} validées`]
  if (f.en_attente) parts.push(`${formatMinutes(f.en_attente)} en attente`)
  if (f.plafond !== null) parts.push(`plafond ${f.plafond}\u00a0h`)
  return parts.join(' · ')
})

function severity(statut: StatutAbsence): string {
  return statut === 'annulee' ? 'secondary' : statutOperationSeverity(statut)
}

const peutCorriger = (h: HeuresSup) =>
  peutChanger.value && !!h.operation && modifiable(h.operation.statut)
const peutSoumettre = (h: HeuresSup) =>
  !!h.operation && h.operation.auteur === auth.user?.id && modifiable(h.operation.statut)

const dialogue = ref(false)
const choisies = ref<HeuresSup | null>(null)

function ouvrir(h: HeuresSup | null) {
  choisies.value = h
  dialogue.value = true
}

async function enregistrees() {
  toast.add({
    severity: 'success',
    summary: choisies.value ? 'Heures corrigées.' : 'Heures soumises à validation.',
    life: 4000,
  })
  void validations.rafraichir()
  await charger()
}

const soumission = ref<number | null>(null)

async function soumettreHeures(h: HeuresSup) {
  if (!h.operation) return
  soumission.value = h.id
  try {
    await soumettre(h.operation.id)
    toast.add({ severity: 'success', summary: 'Heures soumises à validation.', life: 4000 })
    void validations.rafraichir()
    await charger()
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: 'Les heures ne peuvent pas être soumises',
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    soumission.value = null
  }
}

const annulees = ref<HeuresSup | null>(null)
const annulation = ref(false)
const motif = ref('')
const motifErreurs = ref<string[]>([])
const envoi = ref(false)

function ouvrirAnnulation(h: HeuresSup) {
  annulees.value = h
  motif.value = ''
  motifErreurs.value = []
  annulation.value = true
}

async function annuler() {
  if (!annulees.value) return
  envoi.value = true
  motifErreurs.value = []
  try {
    await annulerHeures(props.agent.id, annulees.value.id, motif.value.trim())
    annulation.value = false
    toast.add({ severity: 'success', summary: 'Heures annulées.', life: 4000 })
    await charger()
  } catch (e) {
    motifErreurs.value = messagesErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <section id="heures-sup" class="sy-card" data-test="fiche-heures">
    <h2 class="sy-card-title titre-carte">
      <i class="pi pi-clock" aria-hidden="true" />
      Heures supplémentaires
    </h2>
    <p v-if="fiche && total" class="sy-num cumul" data-test="heures-total">
      <span class="sy-muted">En {{ nomMois(fiche.mois) }} :</span> {{ total }}
    </p>
    <Message v-if="error" severity="error" :closable="false">
      Les heures supplémentaires n'ont pas pu être chargées : {{ error }}
    </Message>
    <p v-else-if="!fiche" class="sy-muted">Chargement…</p>
    <ol v-else-if="fiche.heures.length" class="historique">
      <li
        v-for="h in fiche.heures"
        :key="h.id"
        :class="{ rejete: h.statut === 'rejetee' || h.statut === 'annulee' }"
        data-test="heures-ligne"
      >
        <div class="entete sy-num">
          <span class="genre">{{ formatDate(h.date) }}</span>
          <span>{{ horaire(h) }}</span>
          <span class="sy-muted">{{ formatMinutes(h.minutes) }}</span>
          <Tag :value="h.statut_libelle" :severity="severity(h.statut)" />
        </div>
        <div class="sy-muted sy-num">{{ repartition(h.tranches) }}</div>
        <div>{{ h.travail }}</div>
        <div v-if="h.autorise_par" class="sy-muted">
          Autorisé par {{ h.autorise_par }} le {{ formatDate(h.date_autorisation)
          }}<template v-if="h.document">
            :
            <a :href="documentUrl(agent.id, h.document.id)" target="_blank" rel="noopener">{{
              h.document.nom
            }}</a></template
          >
        </div>
        <div
          v-if="h.operation?.statut === 'rejetee' && h.operation.dernier_motif"
          class="motif"
          data-test="heures-rejet"
        >
          Rejetée : « {{ h.operation.dernier_motif }} »
        </div>
        <div v-if="h.statut === 'annulee'" class="sy-muted" data-test="heures-annulation">
          Annulée le {{ formatDate(h.date_annulation?.slice(0, 10)) }}
          <template v-if="h.annule_par_nom">par {{ h.annule_par_nom }}</template> : «
          {{ h.motif_annulation }} »
        </div>
        <div class="actions-ligne sy-no-print">
          <Button
            v-if="peutSoumettre(h)"
            label="Soumettre"
            icon="pi pi-send"
            size="small"
            text
            :loading="soumission === h.id"
            data-test="heures-soumettre"
            @click="soumettreHeures(h)"
          />
          <Button
            v-if="peutCorriger(h)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            data-test="heures-corriger"
            @click="ouvrir(h)"
          />
          <Button
            v-if="peutChanger && h.statut === 'validee'"
            label="Annuler les heures"
            icon="pi pi-times"
            size="small"
            text
            severity="danger"
            data-test="heures-annuler"
            @click="ouvrirAnnulation(h)"
          />
        </div>
      </li>
    </ol>
    <p v-else class="sy-muted" data-test="heures-vide">Aucune heure supplémentaire.</p>
    <div v-if="peutAjouter" class="actions-carte sy-no-print">
      <Button
        label="Ajouter des heures"
        icon="pi pi-plus"
        size="small"
        severity="secondary"
        outlined
        data-test="heures-fiche-ajouter"
        @click="ouvrir(null)"
      />
    </div>

    <HeuresSupDialog
      v-if="peutAjouter || peutChanger"
      v-model:visible="dialogue"
      :agents="[agent]"
      :heures="choisies"
      @enregistre="enregistrees"
    />

    <Dialog
      v-model:visible="annulation"
      modal
      header="Annuler les heures"
      :style="{ width: '30rem' }"
      :breakpoints="{ '640px': '95vw' }"
    >
      <form v-if="annulees" class="form" @submit.prevent="annuler">
        <p class="sy-muted">
          {{ formatDate(annulees.date) }}, {{ horaire(annulees) }}. Les heures restent dans
          l'historique et le journal, mais ne comptent plus. Si la paie les a reçues, le prochain
          relevé les retire.
        </p>
        <label class="field">
          <span>Motif de l'annulation</span>
          <Textarea
            v-model="motif"
            rows="2"
            auto-resize
            :invalid="!!motifErreurs.length"
            data-test="heures-motif-annulation"
          />
          <small v-for="m in motifErreurs" :key="m" class="erreur">{{ m }}</small>
        </label>
      </form>
      <template #footer>
        <Button label="Fermer" severity="secondary" text @click="annulation = false" />
        <Button
          label="Annuler les heures"
          severity="danger"
          icon="pi pi-check"
          :loading="envoi"
          data-test="heures-annuler-confirmer"
          @click="annuler"
        />
      </template>
    </Dialog>
  </section>
</template>

<style scoped>
.titre-carte {
  margin: 0 0 var(--sy-space-4);
}

.cumul {
  margin: 0 0 var(--sy-space-3);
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
