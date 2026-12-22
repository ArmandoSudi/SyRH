<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant, signe } from '@/features/paie/api/calcul'
import {
  annulerDouble,
  demarrerDouble,
  fetchComparaison,
  fetchDouble,
  soumettreBascule,
  type Comparaison,
  type DoublePaie,
  type MoisDouble,
} from '@/features/paie/api/double'
import ComparaisonDouble from '@/features/paie/components/ComparaisonDouble.vue'
import ImportOfficielDialog from '@/features/paie/components/ImportOfficielDialog.vue'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { deMois, formatDate, localDate, nomMois } from '@/shared/utils/dates'

// « Double paie »: the months the official payroll still pays, compared with SyRH's, until the
// approved switch (parallel run D1 to D19).
const auth = useAuthStore()
const toast = useToast()

const donnees = ref<DoublePaie | null>(null)
const error = ref<string | null>(null)
const loading = ref(true)
const debut = ref<string | null>(null)

const double = computed(() => donnees.value?.double ?? null)
const bascule = computed(() => donnees.value?.bascule ?? null)
const approuvee = computed(() => bascule.value?.statut === 'validee')
const manques = computed(() => donnees.value?.manques ?? [])
const peutGerer = computed(() => auth.can('paie.gerer_double_paie'))
const modifiable = computed(() => peutGerer.value && double.value?.verrou === '')
const peutSoumettre = computed(() => modifiable.value && manques.value.length === 0)

const capitale = (nom: string) => nom.charAt(0).toUpperCase() + nom.slice(1)
const jour = (iso: string | null) => (iso ? formatDate(localDate(new Date(iso))) : '—')
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`
const choixMois = computed(() =>
  (donnees.value?.mois_possibles ?? []).map((m) => ({ value: m, label: capitale(nomMois(m)) })),
)
const ETATS = { ouverte: 'Ouverte', en_cours: 'En cours', cloturee: 'Clôturée' }

function recevoir(recues: DoublePaie) {
  donnees.value = recues
  debut.value = recues.mois_possibles[0] ?? null
}

async function charger() {
  try {
    recevoir(await fetchDouble())
    error.value = null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
onMounted(charger)

// The comparison of a month.
const comparaison = ref<Comparaison | null>(null)
const moisCompare = ref<string | null>(null)
const comparant = ref(false)
const refusComparaison = ref<string | null>(null)
let appel = 0

async function comparer(mois: string) {
  const n = ++appel
  if (moisCompare.value !== mois) comparaison.value = null
  moisCompare.value = mois
  comparant.value = true
  refusComparaison.value = null
  try {
    const recue = await fetchComparaison(mois)
    if (n === appel) comparaison.value = recue
  } catch (e) {
    if (n === appel) refusComparaison.value = messagesErreur(e).join(' ')
  } finally {
    if (n === appel) comparant.value = false
  }
}

function apresExplication() {
  void charger()
  if (moisCompare.value) void comparer(moisCompare.value)
}

// The import of a month.
const importe = ref<MoisDouble | null>(null)

function apresImport(recue: Comparaison) {
  importe.value = null
  appel++ // an older comparison still on its way is not the right one any more
  comparant.value = false
  refusComparaison.value = null
  comparaison.value = recue
  moisCompare.value = recue.mois
  toast.add({
    severity: 'success',
    summary: 'Paie officielle importée',
    detail: `${pluriel(recue.officiel!.agents, 'agent')}, ${pluriel(recue.ecarts, 'écart')}`,
    life: 5000,
  })
  void charger()
}

// The actions confirmed in a dialog, where a refusal shows.
type Action = 'demarrer' | 'annuler' | 'soumettre'
const TEXTES: Record<Action, { titre: string; bouton: string; fait: string }> = {
  demarrer: {
    titre: 'Démarrer la double paie',
    bouton: 'Démarrer',
    fait: 'Double paie démarrée.',
  },
  annuler: {
    titre: 'Annuler la double paie',
    bouton: 'Annuler la double paie',
    fait: 'Double paie annulée.',
  },
  soumettre: {
    titre: 'Soumettre la bascule',
    bouton: 'Soumettre',
    fait: 'Bascule soumise à la validation.',
  },
}
const action = ref<Action>('demarrer')
const dialogue = ref(false)
const refus = ref<string[]>([])
const saving = ref(false)

function demander(quoi: Action) {
  action.value = quoi
  refus.value = []
  dialogue.value = true
}

async function confirmer() {
  if (saving.value) return
  saving.value = true
  refus.value = []
  try {
    if (action.value === 'demarrer') recevoir(await demarrerDouble(debut.value!))
    else if (action.value === 'annuler') {
      recevoir(await annulerDouble())
      comparaison.value = null
      moisCompare.value = null
    } else {
      await soumettreBascule()
      await charger()
    }
    dialogue.value = false
    toast.add({ severity: 'success', summary: TEXTES[action.value].fait, life: 4000 })
  } catch (e) {
    refus.value = messagesErreur(e)
  } finally {
    saving.value = false
  }
}
/** The month SyRH would pay first: the one after the last closed. */
const dernierClos = computed(
  () => (donnees.value?.mois ?? []).filter((m) => m.etat === 'cloturee').pop()?.mois ?? null,
)
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="double-error">
    La double paie n'a pas pu être chargée : {{ error }}
  </Message>
  <p v-if="loading" class="sy-muted">Chargement…</p>

  <section v-if="donnees && !double" class="bloc" data-test="double-aucune">
    <p>
      Pendant la double paie, la paie officielle continue de payer les agents et SyRH calcule les
      mêmes mois. Les deux sont comparées rubrique par rubrique, jusqu'à la bascule approuvée par la
      Direction RH.
    </p>
    <p class="sy-muted">
      Les mois de la double paie ne donnent dans SyRH ni virement ni courriel, et leurs bulletins
      portent une mention.
    </p>
    <p v-if="!peutGerer" class="sy-muted">Aucune double paie n'est en cours.</p>
    <p v-else-if="!choixMois.length" class="sy-muted" data-test="double-sans-mois">
      Ouvrez d'abord un mois dans « Périodes » : la double paie commence par un mois qui n'est pas
      clôturé.
    </p>
    <div v-else class="debut">
      <label class="field">
        <span class="sy-muted">Premier mois</span>
        <Select
          v-model="debut"
          :options="choixMois"
          option-label="label"
          option-value="value"
          aria-label="Premier mois"
          data-test="double-debut"
        />
      </label>
      <Button
        label="Démarrer la double paie"
        icon="pi pi-play"
        data-test="double-demarrer"
        @click="demander('demarrer')"
      />
    </div>
  </section>

  <div v-if="donnees && double" class="bloc">
    <div class="entete">
      <p data-test="double-entete">
        <strong>Double paie depuis {{ nomMois(double.premier_mois) }}</strong>
        <span class="sy-muted"
          >, démarrée le {{ jour(double.demarree_le)
          }}<template v-if="double.demarree_par"> par {{ double.demarree_par }}</template>
        </span>
      </p>
      <Button
        v-if="peutGerer && double.annulable"
        label="Annuler la double paie"
        icon="pi pi-times"
        severity="danger"
        text
        size="small"
        data-test="double-annuler"
        @click="demander('annuler')"
      />
    </div>
    <Message
      v-if="approuvee && bascule"
      severity="success"
      :closable="false"
      data-test="double-approuvee"
    >
      <strong>Bascule approuvée</strong> : SyRH paie les agents depuis {{ nomMois(bascule.mois) }}.
      Les mois de la double paie restent consultables et ne changent plus.
    </Message>

    <DataTable :value="donnees.mois" data-key="mois" class="mois" data-test="double-mois">
      <template #empty>
        <p class="sy-muted">Aucun mois de la double paie n'est ouvert.</p>
      </template>
      <Column header="Mois">
        <template #body="{ data }: { data: MoisDouble }">
          <div>{{ capitale(nomMois(data.mois)) }}</div>
          <Tag
            :value="ETATS[data.etat]"
            :severity="data.etat === 'cloturee' ? 'success' : 'secondary'"
          />
        </template>
      </Column>
      <Column header="Paie officielle">
        <template #body="{ data }: { data: MoisDouble }">
          <template v-if="data.officiel">
            <div class="sy-num">
              {{ pluriel(data.officiel.agents, 'agent') }}, {{ montant(data.officiel.net) }} USD
            </div>
            <div class="sy-muted petit" data-test="double-importe">
              Importée le {{ jour(data.officiel.importe_le)
              }}<template v-if="data.officiel.importe_par">
                par {{ data.officiel.importe_par }}</template
              >
            </div>
          </template>
          <span v-else class="sy-muted" data-test="double-a-importer">À importer</span>
        </template>
      </Column>
      <Column header="Comparaison">
        <template #body="{ data }: { data: MoisDouble }">
          <template v-if="data.comparaison">
            <Tag
              v-if="data.comparaison.a_expliquer"
              severity="danger"
              :value="`${pluriel(data.comparaison.a_expliquer, 'écart')} à expliquer`"
              data-test="double-reste"
            />
            <Tag
              v-else
              severity="success"
              :value="
                data.comparaison.ecarts
                  ? `${pluriel(data.comparaison.ecarts, 'écart')}, tout est expliqué`
                  : 'Aucun écart'
              "
              data-test="double-reste"
            />
          </template>
          <span v-else-if="data.officiel" class="sy-muted">
            Au jour le jour, jusqu'à la clôture
          </span>
          <span v-else class="sy-muted">—</span>
        </template>
      </Column>
      <Column>
        <template #body="{ data }: { data: MoisDouble }">
          <div class="boutons">
            <Button
              v-if="modifiable"
              :label="data.officiel ? 'Importer à nouveau' : 'Importer'"
              icon="pi pi-upload"
              size="small"
              severity="secondary"
              outlined
              :aria-label="`Importer la paie officielle ${deMois(data.mois)}`"
              data-test="double-importer"
              @click="importe = data"
            />
            <Button
              v-if="data.officiel"
              label="Comparer"
              icon="pi pi-arrow-right-arrow-left"
              size="small"
              :severity="moisCompare === data.mois ? undefined : 'secondary'"
              :outlined="moisCompare !== data.mois"
              :aria-label="`Comparer la paie ${deMois(data.mois)}`"
              data-test="double-comparer"
              @click="comparer(data.mois)"
            />
          </div>
        </template>
      </Column>
    </DataTable>

    <section v-if="!approuvee" class="bascule" data-test="double-bascule">
      <h3>Bascule vers la paie de SyRH</h3>
      <template v-if="bascule">
        <p>
          <Tag
            :value="bascule.statut_libelle"
            :severity="statutOperationSeverity(bascule.statut)"
          />
          Soumise le {{ jour(bascule.soumise_le)
          }}<template v-if="bascule.soumise_par"> par {{ bascule.soumise_par }}</template
          >, pour payer avec SyRH à partir {{ deMois(bascule.mois) }}.
        </p>
        <p v-if="bascule.motif_rejet" data-test="double-rejet">« {{ bascule.motif_rejet }} »</p>
        <table v-else class="synthese" data-test="double-resume">
          <thead>
            <tr>
              <th scope="col">Mois comparés</th>
              <th scope="col" class="droite">Net officiel</th>
              <th scope="col" class="droite">Net SyRH</th>
              <th scope="col" class="droite">Écart</th>
              <th scope="col">Écarts expliqués</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in bascule.resume" :key="m.mois">
              <th scope="row">{{ capitale(nomMois(m.mois)) }}</th>
              <td class="droite sy-num">{{ montant(m.totaux.officiel.net) }}</td>
              <td class="droite sy-num">{{ montant(m.totaux.syrh.net) }}</td>
              <td class="droite sy-num">{{ signe(m.totaux.ecart) }}</td>
              <td>
                {{ m.causes.map((c) => `${c.libelle} : ${c.ecarts}`).join(', ') || 'Aucun écart' }}
              </td>
            </tr>
          </tbody>
        </table>
      </template>
      <template v-if="!double.verrou">
        <template v-if="manques.length">
          <p class="sy-muted">Avant de la soumettre :</p>
          <ul data-test="double-manques">
            <li v-for="m in manques" :key="m">{{ m }}</li>
          </ul>
        </template>
        <p v-else class="sy-muted">
          Les deux derniers mois clôturés sont comparés et expliqués : la bascule peut être soumise.
        </p>
        <Button
          v-if="peutSoumettre"
          label="Soumettre la bascule"
          icon="pi pi-send"
          data-test="double-soumettre"
          @click="demander('soumettre')"
        />
      </template>
    </section>

    <section v-if="moisCompare" class="detail">
      <h3 data-test="double-titre">Comparaison {{ deMois(moisCompare) }}</h3>
      <Message
        v-if="refusComparaison"
        severity="error"
        :closable="false"
        data-test="double-refus-comparaison"
      >
        {{ refusComparaison }}
      </Message>
      <p v-else-if="!comparaison" class="sy-muted">Comparaison des deux paies…</p>
      <ComparaisonDouble
        v-if="comparaison"
        :key="comparaison.mois"
        :comparaison="comparaison"
        :modifiable="modifiable"
        :loading="comparant"
        @change="apresExplication"
      />
    </section>
  </div>

  <ImportOfficielDialog
    :mois="importe?.mois ?? null"
    :remplace="Boolean(importe?.officiel)"
    @close="importe = null"
    @importe="apresImport"
  />

  <Dialog
    v-model:visible="dialogue"
    modal
    :header="TEXTES[action].titre"
    :draggable="false"
    :style="{ width: '32rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="double-dialog"
  >
    <form class="form" novalidate @submit.prevent="confirmer">
      <Message v-if="refus.length" severity="error" :closable="false" data-test="double-refus">
        <div v-for="m in refus" :key="m">{{ m }}</div>
      </Message>
      <template v-if="action === 'demarrer' && debut">
        <p>
          Démarrer la double paie avec <strong>{{ nomMois(debut) }}</strong> ? Ce mois et les
          suivants resteront payés par la paie officielle, jusqu'à la bascule.
        </p>
        <p class="sy-muted">
          SyRH refusera leurs virements et leurs envois par courriel. Vous pouvez annuler tant
          qu'aucun de ces mois n'est clôturé.
        </p>
      </template>
      <p v-else-if="action === 'annuler'">
        Annuler la double paie ? Les chiffres officiels importés et les explications seront
        supprimés, et SyRH paiera ces mois.
      </p>
      <template v-else-if="dernierClos">
        <p>
          Soumettre à votre supérieur, puis à la Direction RH, le passage à la paie de SyRH ? Une
          fois approuvé, SyRH paie les mois qui suivent <strong>{{ nomMois(dernierClos) }}</strong
          >, et la paie officielle doit s'arrêter.
        </p>
        <p class="sy-muted">
          Les imports et les explications sont bloqués pendant la validation. L'approbation ne
          s'annule pas.
        </p>
      </template>
      <div class="boutons droite">
        <Button type="button" label="Fermer" severity="secondary" text @click="dialogue = false" />
        <Button
          type="submit"
          :label="TEXTES[action].bouton"
          :severity="action === 'annuler' ? 'danger' : undefined"
          :loading="saving"
          data-test="double-confirmer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.bloc,
.bascule,
.detail,
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.bloc {
  gap: var(--sy-space-4);
}

.bascule {
  align-items: flex-start;
}

.bloc p,
.form p,
h3,
ul {
  margin: 0;
}

.debut,
.entete,
.boutons {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-2);
}

.entete {
  align-items: center;
  justify-content: space-between;
}

.boutons,
.boutons.droite {
  justify-content: flex-end;
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.field > span:first-child {
  font-size: 0.85rem;
}

.detail {
  padding-top: var(--sy-space-4);
  border-top: 1px solid var(--sy-border);
}

.petit {
  font-size: 0.8rem;
}

@media (max-width: 640px) {
  /* The table scrolls rather than squeezing its columns into tall rows. */
  .mois :deep(td) {
    min-width: 11rem;
  }
}

.synthese {
  display: block;
  max-width: 100%;
  overflow-x: auto;
  border-collapse: collapse;
  font-size: 0.9rem;
}

.synthese th,
.synthese td {
  padding: 0.3rem 0.6rem;
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
  font-weight: 400;
}

.synthese thead th {
  font-weight: 600;
}

.synthese .droite {
  text-align: right;
}
</style>
