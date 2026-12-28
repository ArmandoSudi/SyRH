<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import Tabs from 'primevue/tabs'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  listOperations,
  soumettre,
  type Boite,
  type Operation,
} from '@/features/validations/api/validations'
import { objetOperation } from '@/features/validations/components/objet'
import BonSaisi from '@/features/validations/components/BonSaisi.vue'
import ExclusionSaisie from '@/features/validations/components/ExclusionSaisie.vue'
import FactureSaisie from '@/features/validations/components/FactureSaisie.vue'
import InscriptionSaisie from '@/features/validations/components/InscriptionSaisie.vue'
import PlanSaisie from '@/features/validations/components/PlanSaisie.vue'
import CompteSaisi from '@/features/validations/components/CompteSaisi.vue'
import DecompteSaisi from '@/features/validations/components/DecompteSaisi.vue'
import PretSaisi from '@/features/validations/components/PretSaisi.vue'
import RejetDialog from '@/features/validations/components/RejetDialog.vue'
import ValidationDialog from '@/features/validations/components/ValidationDialog.vue'
import {
  formatAttente,
  messagesErreur,
  statutOperationSeverity,
} from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate, nomMois } from '@/shared/utils/dates'
import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

/**
 * The Validations page (validation workflow D18, D20): what the user must validate,
 * their own entries, and for the Direction RH every pending operation.
 */
const auth = useAuthStore()
const store = useValidationsStore()
const toast = useToast()

const suivi = computed(() => auth.can('validations.suivre_operations'))
const boite = ref<Boite>('a_valider')
const operations = ref<Operation[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

const choisie = ref<Operation | null>(null)
const validation = ref(false)
const rejet = ref(false)
const soumission = ref<number | null>(null)

let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const rows = await listOperations(boite.value)
    if (call !== latest) return
    operations.value = rows
  } catch (e) {
    if (call !== latest) return
    error.value = messagesErreur(e).join(' ')
    operations.value = []
  } finally {
    if (call === latest) loading.value = false
  }
}

watch(boite, () => void charger(), { immediate: true })

/** The page of a month's statement or pay closing, with the right to read it. */
const PAGES_DU_MOIS: Record<string, [page: string, droit: string]> = {
  releve_absences: ['agents-absences-paie', 'agents.view_absences_paie'],
  releve_journaliers: ['journaliers-jours', 'journaliers.view_montants'],
  cloture_paie: ['paie', MODULE_PERMISSIONS.paie],
  bascule_paie: ['paie', 'paie.view_doublepaie'],
}

function pageDuMois(operation: Operation): string | null {
  const [page, droit] = PAGES_DU_MOIS[operation.type_operation] ?? []
  return page && droit && auth.can(droit) ? page : null
}

/** The switch is on its own tab of Paie (parallel run D18). */
const queryDuMois = (operation: Operation) =>
  operation.type_operation === 'bascule_paie' ? { onglet: 'double' } : { mois: operation.mois }

function ouvrirValidation(operation: Operation) {
  choisie.value = operation
  validation.value = true
}

function ouvrirRejet(operation: Operation) {
  choisie.value = operation
  rejet.value = true
}

function apresDecision(operation: Operation, texte: string) {
  toast.add({ severity: 'success', summary: texte, detail: objetOperation(operation), life: 4000 })
  void store.rafraichir()
  void charger()
}

async function envoyer(operation: Operation) {
  soumission.value = operation.id
  try {
    await soumettre(operation.id)
    apresDecision(operation, 'Saisie soumise.')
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

const vide = computed(
  () =>
    ({
      a_valider: 'Aucune saisie à valider.',
      mes_saisies: "Vous n'avez encore rien saisi.",
      suivi: 'Aucune saisie en attente.',
    })[boite.value],
)

const ETAPES = { validation: 'Validation', approbation: 'Approbation Direction RH' }
</script>

<template>
  <section class="sy-card">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-check-square" aria-hidden="true" /></span>
        Validations
      </h2>
    </div>

    <Tabs v-model:value="boite">
      <TabList>
        <Tab value="a_valider" data-test="tab-a-valider">
          À valider
          <span v-if="store.aValider" class="compte" data-test="tab-compte">{{
            store.aValider
          }}</span>
        </Tab>
        <Tab value="mes_saisies" data-test="tab-mes-saisies">Mes saisies</Tab>
        <Tab v-if="suivi" value="suivi" data-test="tab-suivi">Suivi</Tab>
      </TabList>
    </Tabs>

    <Message v-if="error" severity="error" :closable="false" data-test="validations-error">
      Les saisies n'ont pas pu être chargées : {{ error }}
    </Message>

    <DataTable
      :value="operations"
      :loading="loading"
      data-key="id"
      class="table"
      data-test="validations"
    >
      <template #empty>
        <p class="sy-muted empty" data-test="validations-vide">{{ vide }}</p>
      </template>
      <Column header="Saisie">
        <template #body="{ data }">
          <div class="saisie" data-test="validation-ligne">
            <strong>{{ data.type_libelle }}</strong>
            <template v-if="data.agent">
              <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent.id } }">
                {{ data.agent.nom }}
              </RouterLink>
              <span class="sy-num sy-muted">{{ data.agent.matricule }}</span>
            </template>
            <RouterLink
              v-else-if="data.stagiaire"
              :to="{ name: 'stagiaires-fiche', params: { id: data.stagiaire.id } }"
              data-test="validation-stagiaire"
            >
              {{ data.stagiaire.nom }}
            </RouterLink>
            <RouterLink
              v-else-if="data.journalier"
              :to="{ name: 'journaliers-fiche', params: { id: data.journalier.id } }"
              data-test="validation-journalier"
            >
              {{ data.journalier.nom }}
            </RouterLink>
            <RouterLink
              v-else-if="data.mois && pageDuMois(data)"
              :to="{ name: pageDuMois(data)!, query: queryDuMois(data) }"
              data-test="validation-mois"
            >
              {{ nomMois(data.mois) }}
            </RouterLink>
            <span v-else-if="data.mois" data-test="validation-mois">{{ nomMois(data.mois) }}</span>
            <CompteSaisi v-if="data.compte" :compte="data.compte" />
            <PretSaisi v-if="data.pret" :pret="data.pret" />
            <DecompteSaisi v-if="data.decompte" :decompte="data.decompte" />
            <BonSaisi v-if="data.bon" :bon="data.bon" />
            <FactureSaisie v-if="data.facture" :facture="data.facture" />
            <ExclusionSaisie v-if="data.exclusion" :exclusion="data.exclusion" />
            <InscriptionSaisie v-if="data.inscription" :inscription="data.inscription" />
            <PlanSaisie v-if="data.plan" :plan="data.plan" />
            <span
              v-if="data.motif_approbation"
              class="motif-approbation"
              data-test="validation-motif-approbation"
            >
              {{ data.motif_approbation }}
            </span>
          </div>
        </template>
      </Column>
      <Column v-if="boite !== 'mes_saisies'" header="Auteur">
        <template #body="{ data }">
          <span>{{ data.auteur?.nom ?? '—' }}</span>
          <span v-if="data.unite" class="bloc sy-muted sy-num">{{ data.unite.code }}</span>
        </template>
      </Column>
      <Column header="Statut">
        <template #body="{ data }">
          <Tag
            :value="
              data.etape && boite !== 'mes_saisies'
                ? ETAPES[data.etape as keyof typeof ETAPES]
                : data.statut_libelle
            "
            :severity="statutOperationSeverity(data.statut)"
            data-test="validation-statut"
          />
          <p v-if="data.dernier_motif" class="motif" data-test="validation-motif">
            « {{ data.dernier_motif }} »
          </p>
        </template>
      </Column>
      <Column header="Date">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{
            formatDate((data.date_soumission ?? data.date_creation).slice(0, 10))
          }}</span>
          <span v-if="data.jours_attente !== null" class="bloc sy-muted" data-test="attente">
            Attente : {{ formatAttente(data.jours_attente) }}
          </span>
        </template>
      </Column>
      <Column header="Pièces">
        <template #body="{ data }">
          <!-- A rejected statement or pay closing has no piece to add: it is submitted again from
               its own page. -->
          <span
            v-if="
              !data.agent && (!data.problemes.length || (data.mois && data.statut === 'rejetee'))
            "
            class="sy-muted"
            >—</span
          >
          <Tag
            v-else-if="data.problemes.length"
            value="Incomplet"
            severity="warn"
            :title="data.problemes.join('\n')"
            data-test="validation-incomplet"
          />
          <Tag v-else-if="data.statut !== 'validee'" value="Complet" severity="success" />
          <RouterLink
            v-if="data.agent"
            class="bloc lien"
            :to="{ name: 'agents-pieces', query: { agent: String(data.agent.id) } }"
          >
            Voir les pièces
          </RouterLink>
        </template>
      </Column>
      <Column class="actions-col">
        <template #body="{ data }">
          <div class="actions">
            <template v-if="data.peut_decider">
              <Button
                :label="data.etape === 'approbation' ? 'Approuver' : 'Valider'"
                icon="pi pi-check"
                size="small"
                data-test="action-valider"
                @click="ouvrirValidation(data)"
              />
              <Button
                label="Rejeter"
                icon="pi pi-times"
                size="small"
                severity="danger"
                outlined
                data-test="action-rejeter"
                @click="ouvrirRejet(data)"
              />
            </template>
            <Button
              v-if="data.peut_soumettre"
              label="Soumettre"
              icon="pi pi-send"
              size="small"
              :loading="soumission === data.id"
              data-test="action-soumettre"
              @click="envoyer(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <ValidationDialog
      v-model:visible="validation"
      :operation="choisie"
      @valide="
        (op) =>
          apresDecision(
            op,
            op.statut === 'a_approuver'
              ? 'Saisie validée : elle attend l\'approbation du directeur.'
              : 'Saisie validée.',
          )
      "
    />
    <RejetDialog
      v-model:visible="rejet"
      :operation="choisie"
      @rejete="(op) => apresDecision(op, 'Saisie rejetée.')"
    />
  </section>
</template>

<style scoped>
.table {
  margin-top: var(--sy-space-4);
}

.table :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.saisie {
  display: flex;
  flex-direction: column;
  gap: 0.1rem;
}

.bloc {
  display: block;
}

.lien {
  font-size: 0.85rem;
  margin-top: var(--sy-space-1);
}

.motif {
  margin: var(--sy-space-1) 0 0;
  font-size: 0.85rem;
  color: var(--sy-muted);
  max-width: 22rem;
}

.nowrap {
  white-space: nowrap;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  justify-content: flex-end;
}

.actions-col {
  width: 1%;
  white-space: nowrap;
}

.compte {
  display: inline-grid;
  place-items: center;
  min-width: 1.4rem;
  height: 1.4rem;
  margin-left: var(--sy-space-2);
  padding: 0 0.35rem;
  border-radius: 999px;
  background: var(--sy-lime);
  color: var(--sy-on-lime);
  font-size: 0.75rem;
  font-weight: 700;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.motif-approbation {
  color: var(--sy-warning);
  font-size: 0.85rem;
}
</style>
