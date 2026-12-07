<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'
import { useToast } from 'primevue/usetoast'

import {
  fetchAbsencesPaie,
  soumettreReleve,
  type MoisPaie,
} from '@/features/agents/api/absencesPaie'
import { formatMinutes } from '@/features/agents/api/heuresSup'
import LignesHeuresTable from '@/features/agents/components/LignesHeuresTable.vue'
import LignesPaieTable from '@/features/agents/components/LignesPaieTable.vue'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { decalerMois, formatDate, formatPeriode, nomMois } from '@/shared/utils/dates'

/**
 * The « Relevé pour la paie » page (days of absence for pay D7 to D13, D19, D20, overtime D15 to
 * D17): the days of absence that change each agent's pay in a month and their overtime, the
 * corrections of earlier months, what is not validated yet, and the month's statement, submitted
 * here. Live until then.
 */
const auth = useAuthStore()
const route = useRoute()
const toast = useToast()
const validations = useValidationsStore()

const donnees = ref<MoisPaie | null>(null)
const mois = ref<string | null>(typeof route.query.mois === 'string' ? route.query.mois : null)
const unite = ref<number | null>(null)
const unites = ref<NoeudUnite[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchAbsencesPaie(mois.value, unite.value)
    if (call !== latest) return
    donnees.value = data
    mois.value = data.mois
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}

onMounted(async () => {
  void charger()
  try {
    unites.value = arbreUnites(await fetchUnites())
  } catch {
    unites.value = []
  }
})

const uniteSelection = computed({
  get: () => (unite.value ? { [String(unite.value)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : null
    unite.value = key ? Number(key) : null
    void charger()
  },
})

function decaler(pas: number) {
  if (!mois.value) return
  mois.value = decalerMois(mois.value, pas)
  void charger()
}

const titreMois = computed(() => (mois.value ? nomMois(mois.value) : ''))
const statut = computed(() => donnees.value?.releve?.statut)

// The submission covers the whole ARPTC, so its dialog counts without the service filter (D20).
const dialog = ref(false)
const entier = ref<MoisPaie | null>(null)
const sending = ref(false)
const erreurs = ref<string[]>([])

async function preparer() {
  sending.value = true
  erreurs.value = []
  try {
    entier.value = await fetchAbsencesPaie(mois.value, null)
    dialog.value = true
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    sending.value = false
  }
}

async function soumettre() {
  if (!entier.value) return
  sending.value = true
  erreurs.value = []
  try {
    await soumettreReleve(entier.value.mois)
    dialog.value = false
    toast.add({
      severity: 'success',
      summary: 'Relevé soumis.',
      detail: titreMois.value,
      life: 4000,
    })
    void validations.rafraichir()
    await charger()
  } catch (e) {
    erreurs.value = messagesErreur(e)
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <div class="page">
    <div class="toolbar">
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Tous les services"
        aria-label="Service"
        show-clear
        filter
        class="filtre"
        data-test="paie-unite"
      />
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          data-test="paie-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="paie-mois">{{ titreMois }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          data-test="paie-suivant"
          @click="decaler(1)"
        />
      </div>
      <div class="actions">
        <Button
          v-if="auth.can('agents.add_absence')"
          :as="RouterLink"
          :to="{ name: 'agents-saisie-mois', query: mois ? { mois } : {} }"
          class="lien-bouton"
          label="Saisie du mois"
          icon="pi pi-table"
          severity="secondary"
          outlined
          data-test="paie-saisie"
        />
        <Button
          v-if="donnees?.peut_soumettre"
          label="Soumettre le relevé"
          icon="pi pi-send"
          :loading="sending"
          :disabled="loading"
          data-test="paie-soumettre"
          @click="preparer"
        />
      </div>
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="paie-erreur">
      La page n'a pas pu être chargée : {{ error }}
    </Message>
    <template v-else-if="donnees">
      <div class="etat" data-test="paie-etat">
        <template v-if="donnees.releve">
          <Tag
            :value="donnees.releve.statut_libelle"
            :severity="statutOperationSeverity(donnees.releve.statut)"
          />
          <span>
            Relevé soumis le {{ formatDate(donnees.releve.date_soumission?.slice(0, 10)) }} par
            {{ donnees.releve.auteur ?? '—' }}.
            <template v-if="statut === 'validee'">
              Chiffres transmis à la paie ; un changement ultérieur est corrigé dans le relevé
              suivant.
            </template>
          </span>
        </template>
        <template v-else>
          <Tag value="Non soumis" severity="secondary" />
          <span v-if="donnees.blocage">{{ donnees.blocage }}</span>
        </template>
      </div>
      <Message
        v-if="donnees.releve?.motif_rejet"
        severity="warn"
        :closable="false"
        data-test="paie-rejet"
      >
        Relevé rejeté : « {{ donnees.releve.motif_rejet }} » Les chiffres ci-dessous sont ceux du
        jour.
      </Message>
      <p class="sy-muted note">
        Jours du lundi au samedi, sans les jours fériés ; un mois complet d'absence compte
        {{ donnees.base }} jours. Les absences rémunérées n'y figurent pas.
      </p>

      <section class="sy-card" :class="{ chargement: loading }">
        <h2 class="sy-card-title">Jours d'absence du mois</h2>
        <LignesPaieTable
          :lignes="donnees.lignes"
          vide="Aucune absence qui change la paie ce mois-ci."
          data-test="paie-liste"
        />
      </section>

      <section class="sy-card" :class="{ chargement: loading }">
        <h2 class="sy-card-title">Heures supplémentaires du mois</h2>
        <LignesHeuresTable
          :lignes="donnees.heures"
          vide="Aucune heure supplémentaire validée ce mois-ci."
          data-test="paie-heures"
        />
      </section>

      <section
        v-if="donnees.corrections.length || donnees.corrections_heures.length"
        class="sy-card"
        data-test="paie-corrections"
      >
        <h2 class="sy-card-title">Corrections des mois précédents</h2>
        <LignesPaieTable
          v-if="donnees.corrections.length"
          :lignes="donnees.corrections"
          vide=""
          correction
        />
        <template v-if="donnees.corrections_heures.length">
          <h3 class="sous-titre">Heures supplémentaires</h3>
          <LignesHeuresTable :lignes="donnees.corrections_heures" vide="" correction />
        </template>
      </section>

      <section
        v-if="donnees.en_attente.length || donnees.heures_en_attente.length"
        class="sy-card"
        data-test="paie-attente"
      >
        <h2 class="sy-card-title">Pas encore validées</h2>
        <p class="sy-muted note">
          Elles ne sont pas comptées. Validées après l'envoi du relevé, elles arrivent en correction
          dans le suivant.
        </p>
        <ul class="attente">
          <li v-for="a in donnees.en_attente" :key="a.id">
            <RouterLink :to="{ name: 'agents-fiche', params: { id: a.agent }, hash: '#absences' }">
              {{ a.agent_nom }}
            </RouterLink>
            <span> {{ a.type_nom }} {{ formatPeriode(a.date_debut, a.fin_effective) }} </span>
            <Tag :value="a.statut_libelle" severity="warn" />
          </li>
          <li v-for="h in donnees.heures_en_attente" :key="`h${h.id}`">
            <RouterLink
              :to="{ name: 'agents-fiche', params: { id: h.agent }, hash: '#heures-sup' }"
            >
              {{ h.agent_nom }}
            </RouterLink>
            <span>
              {{ formatMinutes(h.minutes) }} supplémentaires, travail du {{ formatDate(h.date) }}
            </span>
            <Tag :value="h.statut_libelle" severity="warn" />
          </li>
        </ul>
      </section>
    </template>
    <p v-else class="sy-muted">Chargement…</p>

    <Dialog
      v-model:visible="dialog"
      modal
      header="Soumettre le relevé du mois"
      :style="{ width: '34rem' }"
      data-test="releve-dialog"
    >
      <div v-if="entier" class="form">
        <p>
          <strong class="capitale">{{ nomMois(entier.mois) }}</strong
          >, pour toute l'ARPTC. Une fois soumis, les chiffres ne changent plus.
        </p>
        <p>
          Agents absents : <strong>{{ entier.lignes.length }}</strong> · Agents avec des heures
          supplémentaires : <strong>{{ entier.heures.length }}</strong> · Corrections :
          <strong>{{ entier.corrections.length + entier.corrections_heures.length }}</strong>
        </p>
        <Message
          v-if="entier.en_attente.length || entier.heures_en_attente.length"
          severity="warn"
          :closable="false"
          data-test="releve-avertissement"
        >
          Pas encore validées, donc pas comptées :
          <ul class="liste-attente">
            <li v-for="a in entier.en_attente" :key="a.id">
              {{ a.agent_nom }} : {{ a.type_nom }}
              {{ formatPeriode(a.date_debut, a.fin_effective) }}
            </li>
            <li v-for="h in entier.heures_en_attente" :key="`h${h.id}`">
              {{ h.agent_nom }} : {{ formatMinutes(h.minutes) }} supplémentaires, travail du
              {{ formatDate(h.date) }}
            </li>
          </ul>
        </Message>
        <Message
          v-for="m in erreurs"
          :key="m"
          severity="error"
          :closable="false"
          data-test="releve-erreur"
        >
          {{ m }}
        </Message>
      </div>
      <template #footer>
        <Button label="Annuler" severity="secondary" text @click="dialog = false" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          :loading="sending"
          data-test="releve-confirmer"
          @click="soumettre"
        />
      </template>
    </Dialog>
  </div>
</template>

<style scoped>
.page,
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}

.toolbar,
.mois,
.actions,
.etat {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
}

.mois {
  flex-wrap: nowrap;
  gap: var(--sy-space-1);
}

.actions {
  margin-left: auto;
}

.filtre {
  min-width: 11rem;
  max-width: 18rem;
}

.titre-mois {
  min-width: 9rem;
  text-align: center;
  font-weight: 600;
  text-transform: capitalize;
}

.lien-bouton {
  text-decoration: none;
}

.capitale {
  text-transform: capitalize;
}

.note {
  margin: 0;
}

.sous-titre {
  margin: var(--sy-space-4) 0 var(--sy-space-2);
  font-size: 1rem;
}

.chargement {
  opacity: 0.6;
}

.attente {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin: var(--sy-space-3) 0 0;
  padding: 0;
  list-style: none;
}

.attente li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.liste-attente {
  max-height: 12rem;
  margin: var(--sy-space-1) 0 0;
  padding-left: 1.25rem;
  overflow-y: auto;
}

@media (max-width: 640px) {
  .actions {
    margin-left: 0;
  }
}
</style>
