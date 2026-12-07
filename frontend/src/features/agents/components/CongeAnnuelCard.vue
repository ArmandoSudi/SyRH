<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'

import {
  corrigerSoldeInitial,
  enregistrerSoldeInitial,
  fetchConges,
  formatJours,
  type Conges,
} from '@/features/agents/api/conges'
import { useAuthStore } from '@/features/auth/stores/auth'
import { soumettre } from '@/features/validations/api/validations'
import {
  messagesErreur,
  modifiable,
  statutOperationSeverity,
} from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { formatDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * The « Congé annuel » section of the agent's fiche (annual leave D9, D10, D12, D14): for a
 * year, the days carried in, earned, taken, awaiting validation and lost, the balance, and
 * the year's leave with their working days. Administration du personnel records the
 * opening balance here and submits it to the circuit.
 */
const props = defineProps<{ agentId: number }>()

const auth = useAuthStore()
const toast = useToast()
const route = useRoute()
const validations = useValidationsStore()

const donnees = ref<Conges | null>(null)
const annee = ref<number | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const peutAjouter = computed(() => auth.can('agents.add_soldeconge'))
const peutChanger = computed(() => auth.can('agents.change_soldeconge'))

async function charger() {
  loading.value = true
  error.value = null
  try {
    donnees.value = await fetchConges(props.agentId, annee.value ?? undefined)
    annee.value = donnees.value.annee
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
  // The « Planning des congés » page links here (D16).
  if (route.hash === '#conge-annuel') {
    await nextTick()
    document.getElementById('conge-annuel')?.scrollIntoView({ block: 'start' })
  }
}

watch(
  () => props.agentId,
  () => {
    annee.value = null
    void charger()
  },
  { immediate: true },
)

const cetteAnnee = computed(() => Number(donnees.value?.aujourdhui.slice(0, 4)))
/** From the start of the history to next year (D14). */
const annees = computed(() => {
  const d = donnees.value
  if (!d?.premiere_annee) return []
  const rows: number[] = []
  for (let a = cetteAnnee.value + 1; a >= d.premiere_annee; a--) rows.push(a)
  return rows
})

function choisirAnnee(value: number) {
  annee.value = value
  void charger()
}

const conge = computed(() => donnees.value?.conge ?? null)
const enCours = computed(() => donnees.value?.annee === cetteAnnee.value)
/** A past year: its carried days not taken are lost; this year's are only at risk (D8). */
const cloturee = computed(() => (donnees.value?.annee ?? 0) < cetteAnnee.value)
const libelleStatut: Record<string, string> = {
  validee: 'Validé',
  soumise: 'En attente',
  a_approuver: 'En attente',
}

// The opening balance (D10).
const initial = computed(() => donnees.value?.solde_initial ?? null)
const operation = computed(() => initial.value?.operation ?? null)
const peutCorriger = computed(
  () => peutChanger.value && !!operation.value && modifiable(operation.value.statut),
)
const peutSoumettre = computed(
  () =>
    !!operation.value &&
    operation.value.auteur === auth.user?.id &&
    modifiable(operation.value.statut),
)

const dialogue = ref(false)
const form = reactive({ annee: null as number | null, jours: null as number | null, motif: '' })
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const envoi = ref(false)
const soumission = ref(false)

function ouvrir() {
  form.annee = initial.value?.annee ?? cetteAnnee.value
  form.jours = initial.value?.jours ?? null
  form.motif = initial.value?.motif ?? ''
  errors.value = {}
  general.value = null
  dialogue.value = true
}

async function enregistrer() {
  envoi.value = true
  errors.value = {}
  general.value = null
  const data = { annee: form.annee, jours: form.jours, motif: form.motif.trim() }
  try {
    if (initial.value) await corrigerSoldeInitial(props.agentId, data)
    else await enregistrerSoldeInitial(props.agentId, data)
    dialogue.value = false
    toast.add({ severity: 'success', summary: 'Solde initial enregistré.', life: 4000 })
    await charger()
  } catch (e) {
    if (e instanceof ApiError) {
      const { agent, __all__: tous, ...champs } = e.fieldErrors
      errors.value = champs
      const message = [...(agent ?? []), ...(tous ?? []), ...messagesHorsChamps(e)].join(' ')
      general.value = message || (Object.values(champs).some((m) => m.length) ? null : e.message)
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    envoi.value = false
  }
}

async function soumettreSolde() {
  if (!operation.value) return
  soumission.value = true
  try {
    await soumettre(operation.value.id)
    toast.add({ severity: 'success', summary: 'Solde initial soumis.', life: 4000 })
    void validations.rafraichir()
    await charger()
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: 'Le solde initial ne peut pas être soumis',
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    soumission.value = false
  }
}

const erreur = (champ: string) => errors.value[champ] ?? []
</script>

<template>
  <section id="conge-annuel" class="sy-card" data-test="fiche-conge">
    <div class="titre-ligne">
      <h2 class="sy-card-title titre-carte">
        <i class="pi pi-sun" aria-hidden="true" />
        Congé annuel
      </h2>
      <Select
        v-if="annees.length"
        :model-value="annee"
        :options="annees"
        aria-label="Année"
        size="small"
        class="sy-no-print"
        data-test="conge-annee"
        @update:model-value="choisirAnnee"
      />
    </div>
    <Message v-if="error" severity="error" :closable="false">
      Le congé annuel n'a pas pu être chargé : {{ error }}
    </Message>
    <p v-else-if="loading && !donnees" class="sy-muted">Chargement…</p>
    <template v-else-if="donnees">
      <template v-if="conge">
        <dl class="termes" data-test="conge-termes">
          <dt>{{ conge.report_initial ? 'Solde initial' : 'Report' }}</dt>
          <dd class="sy-num" data-test="conge-report">
            {{ formatJours(conge.report) }}
            <span v-if="conge.report > 0" class="sy-muted">
              à prendre avant le 31/12/{{ conge.annee }}
            </span>
          </dd>
          <dt>Acquis</dt>
          <dd class="sy-num" data-test="conge-acquis">
            <template v-if="enCours">
              {{ formatJours(conge.acquis) }} à ce jour
              <span class="sy-muted">({{ conge.mois }} mois)</span> ·
            </template>
            {{ formatJours(conge.droit) }} pour l'année
            <span v-if="conge.bonus" class="sy-muted" data-test="conge-bonus">
              dont {{ formatJours(conge.bonus) }} d'ancienneté
            </span>
          </dd>
          <dt>Pris</dt>
          <dd class="sy-num" data-test="conge-pris">{{ formatJours(conge.pris) }}</dd>
          <dt>En attente</dt>
          <dd class="sy-num" data-test="conge-attente">{{ formatJours(conge.en_attente) }}</dd>
          <template v-if="conge.perdus > 0">
            <dt>{{ cloturee ? 'Perdus' : 'À perdre' }}</dt>
            <dd class="sy-num perdus" data-test="conge-perdus">
              {{ formatJours(conge.perdus) }}
              <span class="sy-muted">
                de report non pris {{ cloturee ? 'au' : "d'ici le" }} 31/12/{{ conge.annee }}
              </span>
            </dd>
          </template>
          <dt>Solde</dt>
          <dd class="sy-num solde" :class="{ negatif: conge.solde < 0 }" data-test="conge-solde">
            {{ formatJours(conge.solde) }}
          </dd>
        </dl>
        <Message v-if="conge.solde < 0" severity="warn" :closable="false" data-test="conge-au-dela">
          Au-delà du solde : {{ formatJours(-conge.solde) }}. Un congé de plus demande l'approbation
          de la Direction RH.
        </Message>
        <ol v-if="conge.conges.length" class="historique" data-test="conge-liste">
          <li v-for="c in conge.conges" :key="c.id" data-test="conge-ligne">
            <span class="genre">{{ c.type_nom }}</span>
            <span class="sy-num">
              du {{ formatDate(c.date_debut) }} au {{ formatDate(c.fin_effective) }}
            </span>
            <span class="sy-muted sy-num">{{ formatJours(c.jours) }} ouvrés</span>
            <Tag
              :value="libelleStatut[c.statut] ?? c.statut"
              :severity="c.statut === 'validee' ? 'success' : 'info'"
            />
          </li>
        </ol>
        <p v-else class="sy-muted" data-test="conge-aucun">Aucun congé sur l'année.</p>
      </template>
      <p v-else-if="donnees.premiere_annee" class="sy-muted" data-test="conge-hors-historique">
        Le congé est calculé à partir de {{ donnees.premiere_annee }}.
      </p>
      <p v-else class="sy-muted" data-test="conge-sans-contrat">
        Aucun contrat validé : le congé annuel ne se calcule pas encore.
      </p>

      <div v-if="initial" class="initial" data-test="conge-initial">
        <span class="sy-muted">Solde initial :</span>
        <span class="sy-num"
          >{{ formatJours(initial.jours) }} au 1er janvier {{ initial.annee }}</span
        >
        <span>« {{ initial.motif }} »</span>
        <Tag
          v-if="operation"
          :value="operation.statut_libelle"
          :severity="statutOperationSeverity(operation.statut)"
          data-test="conge-initial-statut"
        />
        <span
          v-if="operation?.statut === 'rejetee' && operation.dernier_motif"
          class="motif"
          data-test="conge-initial-rejet"
        >
          Rejeté : « {{ operation.dernier_motif }} »
        </span>
      </div>
      <div class="actions-carte sy-no-print">
        <Button
          v-if="!initial && peutAjouter"
          label="Solde initial"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          data-test="conge-initial-ajouter"
          @click="ouvrir"
        />
        <Button
          v-if="peutSoumettre"
          label="Soumettre"
          icon="pi pi-send"
          size="small"
          text
          :loading="soumission"
          data-test="conge-initial-soumettre"
          @click="soumettreSolde"
        />
        <Button
          v-if="peutCorriger"
          label="Corriger"
          icon="pi pi-pencil"
          size="small"
          text
          data-test="conge-initial-corriger"
          @click="ouvrir"
        />
      </div>
    </template>

    <Dialog
      v-model:visible="dialogue"
      modal
      header="Solde initial"
      :style="{ width: '30rem' }"
      :breakpoints="{ '640px': '95vw' }"
      data-test="conge-initial-dialog"
    >
      <form class="form" @submit.prevent="enregistrer">
        <p class="sy-muted">
          Les jours restant à l'agent au 1er janvier de l'année : ils remplacent le report, et rien
          n'est calculé avant. Demi-journées et solde négatif admis.
        </p>
        <div class="grille">
          <label class="field">
            <span>Année</span>
            <InputNumber
              v-model="form.annee"
              :use-grouping="false"
              :min="2000"
              :max="2100"
              :invalid="!!erreur('annee').length"
              data-test="conge-initial-annee"
            />
            <small v-for="m in erreur('annee')" :key="m" class="erreur">{{ m }}</small>
          </label>
          <label class="field">
            <span>Jours</span>
            <InputNumber
              v-model="form.jours"
              :min-fraction-digits="0"
              :max-fraction-digits="1"
              :step="0.5"
              locale="fr-FR"
              :invalid="!!erreur('jours').length"
              data-test="conge-initial-jours"
            />
            <small v-for="m in erreur('jours')" :key="m" class="erreur">{{ m }}</small>
          </label>
        </div>
        <label class="field">
          <span>Motif</span>
          <Textarea
            v-model="form.motif"
            rows="2"
            auto-resize
            :invalid="!!erreur('motif').length"
            data-test="conge-initial-motif"
          />
          <small v-for="m in erreur('motif')" :key="m" class="erreur">{{ m }}</small>
        </label>
        <Message v-if="general" severity="error" :closable="false" data-test="conge-initial-erreur">
          {{ general }}
        </Message>
      </form>
      <template #footer>
        <Button label="Annuler" severity="secondary" text @click="dialogue = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          :loading="envoi"
          data-test="conge-initial-enregistrer"
          @click="enregistrer"
        />
      </template>
    </Dialog>
  </section>
</template>

<style scoped>
.titre-ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-2);
  margin: 0 0 var(--sy-space-4);
}

.titre-carte {
  margin: 0;
}

.termes {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--sy-space-1) var(--sy-space-4);
  margin: 0 0 var(--sy-space-3);
}

.termes dt {
  color: var(--sy-muted);
}

.termes dd {
  margin: 0;
  min-width: 0;
  overflow-wrap: break-word;
}

.solde {
  font-weight: 600;
}

.negatif,
.perdus,
.motif,
.erreur {
  color: var(--sy-danger);
}

.historique {
  list-style: none;
  margin: var(--sy-space-3) 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
}

.historique li,
.initial {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.historique li {
  border-left: 2px solid var(--sy-border);
  padding-left: var(--sy-space-3);
}

.initial {
  margin-top: var(--sy-space-3);
}

.genre {
  font-weight: 600;
}

.actions-carte {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-3);
}

.actions-carte:empty {
  display: none;
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}

.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}
</style>
