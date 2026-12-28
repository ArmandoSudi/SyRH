<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  demarrerPeriode,
  fetchPeriode,
  fetchPeriodes,
  ouvrirPeriode,
  retirerScolarite,
  soumettreCloture,
  verserScolarite,
  type EtatPeriode,
  type PeriodePaie,
  type PeriodePaieDetail,
} from '@/features/paie/api/periodes'
import { fetchCalcul, type Calcul } from '@/features/paie/api/calcul'
import { fetchControle, type Controle } from '@/features/paie/api/controle'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import BulletinButton from '@/features/paie/components/BulletinButton.vue'
import ChiffresMois from '@/features/paie/components/ChiffresMois.vue'
import EnvoiBulletins from '@/features/paie/components/EnvoiBulletins.vue'
import { decalerMois, formatDate, localDate, nomMois } from '@/shared/utils/dates'

// The months of pay, newest first, and the one chosen with its circuit (pay period D10).
// Rémunération and its chef open, start and submit; the circuit closes. The closing shows the month's
// four figures first, then saves them (payroll run D22, D23); it waits for the anomalies of the
// control report (control report D14).
const emit = defineEmits<{ calcul: [mois: string]; controle: [mois: string] }>()
const auth = useAuthStore()
const toast = useToast()
const route = useRoute()

const periodes = ref<PeriodePaie[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const choisie = ref<PeriodePaieDetail | null>(null)

const SEVERITES: Record<EtatPeriode, string> = {
  ouverte: 'secondary',
  en_cours: 'info',
  cloturee: 'success',
}

/** A date and time of the API as a local dd/mm/yyyy. */
const jour = (iso: string | null) => (iso ? formatDate(localDate(new Date(iso))) : '—')

async function load() {
  loading.value = true
  error.value = null
  try {
    periodes.value = await fetchPeriodes()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
    periodes.value = []
  } finally {
    loading.value = false
  }
}

async function voir(periode: PeriodePaie) {
  try {
    choisie.value = await fetchPeriode(periode.id)
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
}

onMounted(async () => {
  await load()
  // « Validations » links to a month.
  const demandee = periodes.value.find((p) => p.mois === route.query.mois) ?? periodes.value[0]
  if (demandee) await voir(demandee)
})

// The actions, each confirmed in the same dialog, where a refusal shows.
type Action = 'ouvrir' | 'demarrer' | 'soumettre' | 'verser' | 'retirer'
const action = ref<Action>('ouvrir')
const dialogue = ref(false)
const refus = ref<string | null>(null)
const saving = ref(false)
const premierMois = ref<Date | null>(null)

/** Months follow each other: only the first one is chosen (D3). */
const moisSuivant = computed(() =>
  periodes.value[0] ? decalerMois(periodes.value[0].mois, 1) : null,
)
const peutOuvrir = computed(
  () =>
    auth.can('paie.add_periodepaie') &&
    !loading.value &&
    !error.value &&
    !periodes.value.some((p) => p.etat === 'ouverte'),
)
const peutDemarrer = computed(
  () =>
    auth.can('paie.change_periodepaie') &&
    choisie.value?.etat === 'ouverte' &&
    !choisie.value.blocage_demarrage,
)
const peutSoumettre = computed(
  () => auth.can('paie.soumettre_cloture') && choisie.value?.blocage_cloture === '',
)
// The month that pays the year's school bonus (family D6, D13): until its closing is submitted.
const peutChoisirScolarite = computed(
  () =>
    auth.can('paie.change_periodepaie') &&
    choisie.value !== null &&
    // It does not wait for the statement, unlike the closing (variable items D4).
    (choisie.value.blocage_cloture === '' || choisie.value.releve_manquant),
)

const moisVise = computed(() => {
  if (action.value !== 'ouvrir') return choisie.value?.mois ?? null
  if (moisSuivant.value) return moisSuivant.value
  return premierMois.value ? localDate(premierMois.value).slice(0, 7) : null
})

const TEXTES: Record<Action, { titre: string; bouton: string; fait: string }> = {
  ouvrir: { titre: 'Ouvrir un mois de paie', bouton: 'Ouvrir', fait: 'Mois ouvert.' },
  demarrer: {
    titre: 'Démarrer le traitement',
    bouton: 'Démarrer',
    fait: 'Traitement démarré.',
  },
  soumettre: {
    titre: 'Soumettre la clôture',
    bouton: 'Soumettre',
    fait: 'Clôture soumise à la validation.',
  },
  verser: {
    titre: 'Verser la prime de scolarité',
    bouton: 'Verser',
    fait: 'Prime de scolarité ajoutée.',
  },
  retirer: {
    titre: 'Retirer la prime de scolarité',
    bouton: 'Retirer',
    fait: 'Prime de scolarité retirée.',
  },
}

const APPELS = {
  demarrer: demarrerPeriode,
  soumettre: soumettreCloture,
  verser: verserScolarite,
  retirer: retirerScolarite,
}

/** What the closing would save, computed when its dialog opens. */
const simulation = ref<Calcul | null>(null)
const controle = ref<Controle | null>(null)
const aJustifier = computed(() => controle.value?.rapport?.a_justifier ?? 0)
const aSoumettre = computed(() =>
  simulation.value
    ? {
        agents: simulation.value.agents.length,
        total_brut: simulation.value.total.total_brut,
        total_retenues: simulation.value.total.total_retenues,
        net: simulation.value.total.net,
      }
    : null,
)
const peutConfirmer = computed(
  () =>
    action.value !== 'soumettre' ||
    (simulation.value?.problemes === 0 && controle.value !== null && !aJustifier.value),
)

async function simuler(mois: string) {
  simulation.value = null
  controle.value = null
  try {
    simulation.value = await fetchCalcul(mois)
    if (!simulation.value.problemes) controle.value = await fetchControle(mois)
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  }
}

function demander(quoi: Action) {
  action.value = quoi
  if (quoi === 'soumettre') simuler(choisie.value!.mois)
  refus.value = null
  const now = new Date()
  premierMois.value = new Date(now.getFullYear(), now.getMonth(), 1)
  dialogue.value = true
}

async function confirmer() {
  if (!peutConfirmer.value) return
  if (!moisVise.value) {
    refus.value = 'Indiquez le mois.'
    return
  }
  saving.value = true
  refus.value = null
  try {
    choisie.value =
      action.value === 'ouvrir'
        ? await ouvrirPeriode(moisVise.value)
        : await APPELS[action.value](choisie.value!.id)
    dialogue.value = false
    toast.add({
      severity: 'success',
      summary: TEXTES[action.value].fait,
      detail: nomMois(choisie.value.mois),
      life: 4000,
    })
    await load()
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="periodes-error">
    Les mois de paie n'ont pas pu être chargés : {{ error }}
  </Message>

  <div v-if="peutOuvrir" class="barre">
    <Button
      label="Ouvrir un mois"
      icon="pi pi-plus"
      data-test="periode-ouvrir"
      @click="demander('ouvrir')"
    />
  </div>

  <DataTable
    :value="periodes"
    :loading="loading"
    data-key="id"
    class="periodes"
    :row-class="(p: PeriodePaie) => (p.id === choisie?.id ? 'choisie' : '')"
    data-test="periodes"
  >
    <template #empty>
      <p class="sy-muted empty">Aucun mois de paie n'est ouvert.</p>
    </template>
    <Column header="Mois">
      <template #body="{ data }">
        <span class="mois">{{ nomMois(data.mois) }}</span>
        <Tag
          v-if="data.prime_scolarite"
          value="Prime de scolarité"
          severity="warn"
          class="etat"
          data-test="periode-scolarite"
        />
        <Tag
          v-if="data.en_double"
          value="Double paie"
          severity="info"
          class="etat"
          data-test="periode-double"
        />
      </template>
    </Column>
    <Column header="État">
      <template #body="{ data }">
        <Tag
          :value="data.etat_libelle"
          :severity="SEVERITES[data.etat as EtatPeriode]"
          data-test="periode-etat"
        />
      </template>
    </Column>
    <Column header="Clôture">
      <template #body="{ data }">
        <span v-if="data.cloturee_le" class="sy-muted">le {{ jour(data.cloturee_le) }}</span>
        <Tag
          v-else-if="data.cloture"
          :value="data.cloture.statut_libelle"
          :severity="statutOperationSeverity(data.cloture.statut)"
          data-test="periode-cloture"
        />
        <span v-else class="sy-muted">—</span>
      </template>
    </Column>
    <Column class="actions-col">
      <template #body="{ data }">
        <Button
          label="Voir"
          icon="pi pi-angle-right"
          icon-pos="right"
          text
          size="small"
          :aria-label="`Voir la paie de ${nomMois(data.mois)}`"
          data-test="periode-voir"
          @click="voir(data)"
        />
      </template>
    </Column>
  </DataTable>

  <section v-if="choisie" class="detail" data-test="periode-detail">
    <div class="detail-entete">
      <h3>
        Paie de <span data-test="periode-mois">{{ nomMois(choisie.mois) }}</span>
        <Tag :value="choisie.etat_libelle" :severity="SEVERITES[choisie.etat]" class="etat" />
      </h3>
      <Button
        v-if="peutDemarrer"
        label="Démarrer le traitement"
        icon="pi pi-play"
        data-test="periode-demarrer"
        @click="demander('demarrer')"
      />
      <Button
        v-if="peutChoisirScolarite"
        :label="
          choisie.prime_scolarite ? 'Retirer la prime de scolarité' : 'Verser la prime de scolarité'
        "
        :icon="choisie.prime_scolarite ? 'pi pi-times' : 'pi pi-book'"
        severity="secondary"
        outlined
        data-test="periode-choisir-scolarite"
        @click="demander(choisie.prime_scolarite ? 'retirer' : 'verser')"
      />
      <Button
        v-if="peutSoumettre"
        label="Soumettre la clôture"
        icon="pi pi-send"
        data-test="periode-soumettre"
        @click="demander('soumettre')"
      />
    </div>

    <p v-if="choisie.etat === 'cloturee'" class="sy-muted note" data-test="periode-note">
      Mois clôturé le {{ jour(choisie.cloturee_le) }} : il ne change plus. Une correction passe par
      le mois suivant.
    </p>
    <p
      v-else-if="choisie.etat === 'ouverte' && choisie.blocage_demarrage"
      class="sy-muted note"
      data-test="periode-note"
    >
      {{ choisie.blocage_demarrage }}
    </p>
    <p
      v-else-if="choisie.etat === 'en_cours' && choisie.blocage_cloture"
      class="sy-muted note"
      data-test="periode-note"
    >
      {{ choisie.blocage_cloture }}
      <RouterLink
        v-if="choisie.releve_manquant && auth.can('agents.view_absences_paie')"
        :to="{ name: 'agents-absences-paie', query: { mois: choisie.mois } }"
        data-test="periode-lien-releve"
        >Voir le relevé pour la paie</RouterLink
      >
    </p>

    <p v-if="choisie.en_double" class="sy-muted note" data-test="periode-note-double">
      Double paie : la paie officielle paie ce mois. SyRH le calcule pour comparaison, sans virement
      ni courriel ; ses bulletins ne se remettent pas.
    </p>

    <div v-if="choisie.chiffres" class="chiffres" data-test="periode-chiffres">
      <ChiffresMois :chiffres="choisie.chiffres" />
      <Button
        v-if="auth.can('paie.view_calcul')"
        label="Voir le calcul"
        icon="pi pi-calculator"
        text
        size="small"
        data-test="periode-lien-calcul"
        @click="emit('calcul', choisie.mois)"
      />
      <Button
        v-if="auth.can('paie.view_calcul')"
        label="Voir l'état de contrôle"
        icon="pi pi-list-check"
        text
        size="small"
        data-test="periode-lien-controle"
        @click="emit('controle', choisie.mois)"
      />
      <BulletinButton v-if="auth.can('paie.view_calcul')" :mois="choisie.mois" />
    </div>

    <EnvoiBulletins v-if="choisie.etat === 'cloturee'" :periode="choisie.id" :mois="choisie.mois" />

    <p v-if="choisie.prime_scolarite" class="sy-muted note" data-test="periode-note-scolarite">
      La prime de scolarité de {{ choisie.mois.slice(0, 4) }} est versée avec ce mois.
    </p>

    <ol class="historique" data-test="periode-historique">
      <li v-if="choisie.demarree_le">
        <span class="sy-num sy-muted">{{ jour(choisie.demarree_le) }}</span>
        <span>
          Traitement démarré<template v-if="choisie.demarree_par">
            par {{ choisie.demarree_par }}</template
          >
        </span>
      </li>
      <li v-for="d in choisie.decisions" :key="d.id" data-test="periode-decision">
        <span class="sy-num sy-muted">{{ jour(d.date_creation) }}</span>
        <span>
          Clôture {{ d.resultat_libelle.toLowerCase()
          }}<template v-if="d.auteur"> par {{ d.auteur }}</template>
          <span v-if="d.motif" class="motif">« {{ d.motif }} »</span>
        </span>
      </li>
    </ol>
  </section>

  <Dialog
    v-model:visible="dialogue"
    modal
    :header="TEXTES[action].titre"
    :draggable="false"
    :style="{ width: '30rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="periode-dialog"
  >
    <form class="form" novalidate @submit.prevent="confirmer">
      <Message v-if="refus" severity="error" :closable="false" data-test="periode-refus">
        {{ refus }}
      </Message>

      <template v-if="action === 'ouvrir'">
        <p v-if="moisSuivant">
          Ouvrir la paie de <strong>{{ nomMois(moisSuivant) }}</strong
          >, le mois qui suit le dernier ouvert ?
        </p>
        <div v-else class="champ">
          <label for="periode-premier">Premier mois payé avec SyRH</label>
          <DatePicker
            v-model="premierMois"
            input-id="periode-premier"
            view="month"
            date-format="mm/yy"
            :manual-input="false"
            show-icon
            icon-display="input"
            data-test="periode-premier"
          />
          <small class="sy-muted">Les mois suivants s’ouvriront dans l’ordre.</small>
        </div>
      </template>
      <p v-else-if="action === 'demarrer' && choisie">
        Démarrer le traitement de la paie de <strong>{{ nomMois(choisie.mois) }}</strong> ?
      </p>
      <p v-else-if="action === 'verser' && choisie">
        Verser la prime de scolarité de {{ choisie.mois.slice(0, 4) }} avec la paie de
        <strong>{{ nomMois(choisie.mois) }}</strong> ? Elle n’est versée qu’une fois par an. Vous
        pouvez la retirer tant que la clôture n’est pas soumise.
      </p>
      <p v-else-if="action === 'retirer' && choisie">
        Retirer la prime de scolarité de la paie de <strong>{{ nomMois(choisie.mois) }}</strong> ?
        Vous pourrez la verser avec un autre mois.
      </p>
      <template v-else-if="choisie">
        <p>
          Soumettre la clôture de la paie de <strong>{{ nomMois(choisie.mois) }}</strong> à votre
          supérieur ? Les chiffres du mois s'enregistrent et ne peuvent plus être modifiés pendant
          la validation. Une fois clôturé, le mois ne peut pas être rouvert.
        </p>
        <Message
          v-if="choisie.officiel_manquant"
          severity="info"
          :closable="false"
          data-test="periode-sans-officiel"
        >
          Les chiffres de la paie officielle ne sont pas encore importés pour ce mois. Vous pouvez
          clôturer, mais une erreur de SyRH trouvée ensuite se corrigera dans le mois suivant.
        </Message>
        <p v-if="!simulation && !refus" class="sy-muted" data-test="periode-simulation">
          Calcul du mois…
        </p>
        <Message
          v-else-if="simulation?.problemes"
          severity="warn"
          :closable="false"
          data-test="periode-a-completer"
        >
          {{ simulation.problemes }} agent{{ simulation.problemes > 1 ? 's' : '' }} à compléter
          avant la clôture.
          <Button
            label="Voir le calcul"
            link
            size="small"
            data-test="periode-vers-calcul"
            @click="emit('calcul', choisie.mois)"
          />
        </Message>
        <template v-else-if="aSoumettre">
          <ChiffresMois :chiffres="aSoumettre" />
          <p v-if="!controle && !refus" class="sy-muted" data-test="periode-comparaison">
            Comparaison avec le mois précédent…
          </p>
          <Message
            v-else-if="aJustifier"
            severity="warn"
            :closable="false"
            data-test="periode-a-justifier"
          >
            {{ aJustifier }} écart{{ aJustifier > 1 ? 's' : '' }} sans cause enregistrée à corriger
            ou à justifier avant la clôture.
            <Button
              label="Voir l'état de contrôle"
              severity="secondary"
              outlined
              size="small"
              data-test="periode-vers-controle"
              @click="emit('controle', choisie.mois)"
            />
          </Message>
        </template>
      </template>

      <div class="actions">
        <Button
          type="button"
          label="Annuler"
          severity="secondary"
          text
          data-test="periode-annuler"
          @click="dialogue = false"
        />
        <Button
          type="submit"
          :label="TEXTES[action].bouton"
          icon="pi pi-check"
          :loading="saving"
          :disabled="!peutConfirmer"
          data-test="periode-confirmer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.barre {
  display: flex;
  justify-content: flex-end;
  margin-bottom: var(--sy-space-3);
}

.periodes :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

:deep(tr.choisie) {
  background: var(--p-highlight-background, var(--sy-surface-2, rgba(0, 0, 0, 0.04)));
}

.mois::first-letter {
  text-transform: uppercase;
}

.mois {
  display: inline-block;
}

.actions-col {
  width: 6rem;
  text-align: right;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.detail {
  margin-top: var(--sy-space-5, 2rem);
}

.detail-entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-3);
}

.detail-entete h3 {
  margin: 0 auto 0 0;
  font-size: 1rem;
}

.etat {
  margin-left: var(--sy-space-2);
}

.note {
  margin: var(--sy-space-2) 0 0;
}

.chiffres {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
  margin-top: var(--sy-space-3);
}

.historique {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin: var(--sy-space-3) 0 0;
  padding: 0;
  list-style: none;
}

.historique li {
  display: flex;
  gap: var(--sy-space-3);
}

.motif {
  display: block;
  color: var(--sy-muted);
  font-size: 0.85rem;
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}

.champ {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.champ label {
  font-size: 0.85rem;
  font-weight: 500;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}
</style>
