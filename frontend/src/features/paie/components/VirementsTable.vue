<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import { fetchPeriodes, type PeriodePaie } from '@/features/paie/api/periodes'
import {
  creerOrdre,
  fetchFichierBanque,
  fetchVirements,
  type Ordre,
  type Virements,
} from '@/features/paie/api/virements'
import OrdreDialog from '@/features/paie/components/OrdreDialog.vue'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, nomMois } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

// « Virements »: the transfer orders of a closed month and their files, one per bank (bank
// transfer D8 to D19).
const emit = defineEmits<{ comptes: [] }>()
const auth = useAuthStore()
const toast = useToast()

const periodes = ref<PeriodePaie[]>([])
const mois = ref<string | null>(null)
const donnees = ref<Virements | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

const etat = computed(() => donnees.value?.etat_du_mois ?? null)
const peutCreer = computed(() => auth.can('paie.creer_virement'))

const capitale = (nom: string) => nom.charAt(0).toUpperCase() + nom.slice(1)
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`
const choixMois = computed(() =>
  periodes.value.map((p) => ({
    value: p.mois,
    label: `${capitale(nomMois(p.mois))} (${p.etat_libelle.toLowerCase()})`,
  })),
)

onMounted(async () => {
  try {
    periodes.value = await fetchPeriodes()
    const premiere = periodes.value.find((p) => p.etat === 'cloturee') ?? periodes.value[0]
    mois.value = premiere?.mois ?? null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  if (!mois.value) loading.value = false
})

let appel = 0
async function load() {
  if (!mois.value) return
  const n = ++appel
  loading.value = true
  error.value = null
  try {
    const recu = await fetchVirements(mois.value)
    if (n === appel) donnees.value = recu
  } catch (e) {
    if (n !== appel) return
    donnees.value = null
    error.value = messagesErreur(e).join(' ')
  } finally {
    if (n === appel) loading.value = false
  }
}
watch(mois, () => {
  donnees.value = null
  void load()
})

const totaux = computed(() => {
  const e = etat.value
  if (!e) return []
  return [
    { cle: 'net', libelle: 'Net à payer du mois', ...e.net },
    { cle: 'vire', libelle: 'Dans un ordre de virement', ...e.vire },
    { cle: 'a_payer', libelle: 'À virer maintenant', ...e.a_payer },
    { cle: 'ecarte', libelle: 'En attente, sans compte utilisable', ...e.ecarte },
  ]
})

// Making the order, confirmed first: it never changes afterwards.
const confirmation = ref(false)
const sending = ref(false)
const refus = ref<string | null>(null)
function demander() {
  refus.value = null
  confirmation.value = true
}
async function creer() {
  if (sending.value || !mois.value || !etat.value) return
  sending.value = true
  refus.value = null
  try {
    const { numero } = await creerOrdre(mois.value, etat.value.a_payer)
    confirmation.value = false
    toast.add({
      severity: 'success',
      summary: `Ordre de virement n° ${numero} créé`,
      detail: 'Téléchargez le fichier de chaque banque.',
      life: 5000,
    })
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    sending.value = false
  }
  await load() // after a refusal too: the figures may have changed
}

const enCours = ref<string | null>(null)
const erreurFichier = ref<string | null>(null)
async function fichier(ordre: Ordre, banque: number) {
  if (enCours.value) return
  enCours.value = `${ordre.id}-${banque}`
  erreurFichier.value = null
  try {
    telecharger(await fetchFichierBanque(ordre.id, banque))
  } catch (e) {
    erreurFichier.value = messagesErreur(e).join(' ')
  } finally {
    enCours.value = null
  }
}

const ouvert = ref<Ordre | null>(null)
function retourFait(texte: string) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  void load()
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="virements-error">
    Les virements n'ont pas pu être chargés : {{ error }}
  </Message>
  <p v-if="!loading && !error && !choixMois.length" class="sy-muted empty">
    Aucun mois de paie n'est ouvert.
  </p>

  <template v-if="choixMois.length">
    <div class="toolbar">
      <label class="field">
        <span class="sy-muted">Mois</span>
        <Select
          v-model="mois"
          :options="choixMois"
          option-label="label"
          option-value="value"
          aria-label="Mois"
          data-test="virements-mois"
        />
      </label>
      <Button
        v-if="peutCreer && etat && !donnees?.empechement"
        :label="
          donnees?.ordres.length ? 'Créer un ordre complémentaire' : 'Créer l\'ordre de virement'
        "
        icon="pi pi-send"
        :disabled="!etat.a_payer.agents || loading"
        class="creer"
        data-test="virements-creer"
        @click="demander"
      />
    </div>

    <Message
      v-if="donnees?.empechement"
      severity="info"
      :closable="false"
      class="message"
      data-test="virements-empechement"
    >
      {{ donnees.empechement }}
      <template v-if="etat">Voici ce que contiendrait l'ordre de virement.</template>
    </Message>
    <p v-if="loading && !donnees" class="sy-muted empty">Chargement des virements…</p>

    <template v-if="etat && donnees">
      <div class="syntheses">
        <table class="synthese" data-test="virements-totaux">
          <thead>
            <tr>
              <th scope="col">Totaux du mois</th>
              <th scope="col" class="droite">Agents</th>
              <th scope="col" class="droite">Montant (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in totaux" :key="t.cle" :data-test="`virements-total-${t.cle}`">
              <th scope="row">{{ t.libelle }}</th>
              <td class="droite sy-num">{{ t.agents }}</td>
              <td class="droite sy-num">{{ montant(t.montant) }}</td>
            </tr>
            <tr v-if="etat.nuls">
              <th scope="row">Net à payer nul</th>
              <td class="droite sy-num">{{ etat.nuls }}</td>
              <td class="droite sy-num">{{ montant('0') }}</td>
            </tr>
          </tbody>
        </table>
        <table v-if="etat.banques.length" class="synthese" data-test="virements-banques">
          <thead>
            <tr>
              <th scope="col">À virer, par banque</th>
              <th scope="col" class="droite">Agents</th>
              <th scope="col" class="droite">Montant (USD)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="b in etat.banques" :key="b.banque">
              <th scope="row">{{ b.nom }} ({{ b.code }})</th>
              <td class="droite sy-num">{{ b.agents }}</td>
              <td class="droite sy-num">{{ montant(b.montant) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <section v-if="donnees.ordres.length" data-test="virements-ordres">
        <h3>Ordres de virement</h3>
        <small v-if="erreurFichier" class="erreur" role="alert">{{ erreurFichier }}</small>
        <article v-for="o in donnees.ordres" :key="o.id" class="ordre" data-test="virements-ordre">
          <header>
            <div>
              <strong>Ordre n° {{ o.numero }}</strong
              >, du {{ formatDate(o.jour)
              }}<template v-if="o.auteur">, par {{ o.auteur }}</template>
              <div class="sy-muted">
                {{ pluriel(o.agents, 'agent') }},
                <span class="sy-num">{{ montant(o.montant) }} USD</span>
              </div>
            </div>
            <Button
              label="Voir les virements"
              icon="pi pi-list"
              size="small"
              severity="secondary"
              outlined
              :aria-label="`Voir les virements de l'ordre n° ${o.numero}`"
              data-test="ordre-ouvrir"
              @click="ouvert = o"
            />
          </header>
          <ul>
            <li v-for="b in o.banques" :key="b.banque">
              <span class="banque">
                {{ b.nom }} ({{ b.code }}) :
                <span class="sy-num">{{ montant(b.montant) }} USD</span>,
                {{ pluriel(b.agents, 'agent')
                }}<span v-if="b.retours" class="erreur"
                  >, {{ b.retours > 1 ? `${b.retours} retournés` : '1 retourné' }}</span
                >
              </span>
              <Button
                label="Excel"
                icon="pi pi-file-excel"
                size="small"
                severity="secondary"
                outlined
                :aria-label="`Télécharger le fichier de ${b.nom}, ordre n° ${o.numero}`"
                :loading="enCours === `${o.id}-${b.banque}`"
                data-test="ordre-fichier"
                @click="fichier(o, b.banque)"
              />
            </li>
          </ul>
        </article>
      </section>

      <section v-if="etat.ecartes.length" data-test="virements-ecartes">
        <h3>En attente ({{ etat.ecartes.length }})</h3>
        <p class="sy-muted">
          Ces agents ne sont dans aucun fichier. Une fois leur compte validé, créez un ordre
          complémentaire.
          <Button
            label="Ouvrir les comptes bancaires"
            size="small"
            severity="secondary"
            outlined
            data-test="virements-vers-comptes"
            @click="emit('comptes')"
          />
        </p>
        <DataTable
          :value="etat.ecartes"
          data-key="bulletin"
          paginator
          :rows="10"
          :always-show-paginator="false"
          class="table"
        >
          <Column header="Agent">
            <template #body="{ data }">
              <div>{{ data.agent_nom }}</div>
              <div class="sy-muted petit sy-num">{{ data.matricule }}</div>
            </template>
          </Column>
          <Column header="Raison">
            <template #body="{ data }">
              {{ data.motif_libelle
              }}<span v-if="data.detail" class="sy-muted"> : {{ data.detail }}</span>
            </template>
          </Column>
          <Column header="Montant (USD)" class="droite">
            <template #body="{ data }">
              <span class="sy-num">{{ montant(data.montant) }}</span>
            </template>
          </Column>
        </DataTable>
      </section>

      <section v-if="etat.virements.length" data-test="virements-a-faire">
        <h3>À virer maintenant ({{ etat.virements.length }})</h3>
        <DataTable
          :value="etat.virements"
          data-key="bulletin"
          paginator
          :rows="10"
          :always-show-paginator="false"
          class="table"
        >
          <Column header="Agent">
            <template #body="{ data }">
              <div>{{ data.agent_nom }}</div>
              <div class="sy-muted petit sy-num">{{ data.matricule }}</div>
            </template>
          </Column>
          <Column header="Compte">
            <template #body="{ data }">
              <strong>{{ data.banque_code }}</strong>
              <span class="sy-num numero">{{ data.numero_compte }}</span>
              <div v-if="data.avis" class="petit avis" data-test="virement-avis">
                {{ data.avis }}
              </div>
            </template>
          </Column>
          <Column header="Montant (USD)" class="droite">
            <template #body="{ data }">
              <span class="sy-num">{{ montant(data.montant) }}</span>
            </template>
          </Column>
        </DataTable>
      </section>
    </template>
  </template>

  <Dialog
    v-model:visible="confirmation"
    modal
    header="Créer l'ordre de virement"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="virements-confirmation"
  >
    <div v-if="etat && mois" class="confirmation">
      <p>
        Paie de <strong>{{ nomMois(mois) }}</strong> : {{ pluriel(etat.a_payer.agents, 'agent') }},
        <strong class="sy-num">{{ montant(etat.a_payer.montant) }} USD</strong>, en
        {{ pluriel(etat.banques.length, 'fichier') }}.
      </p>
      <p v-if="etat.ecarte.agents" class="sy-muted">
        {{ pluriel(etat.ecarte.agents, 'agent') }}
        {{ etat.ecarte.agents > 1 ? 'restent' : 'reste' }} en attente :
        <span class="sy-num">{{ montant(etat.ecarte.montant) }} USD</span>.
      </p>
      <p class="sy-muted">
        L'ordre ne change plus ensuite. SyRH n'envoie rien aux banques : vous leur transmettez les
        fichiers.
      </p>
      <Message v-if="refus" severity="error" :closable="false" data-test="virements-refus">
        {{ refus }}
      </Message>
    </div>
    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="confirmation = false" />
      <Button
        label="Créer l'ordre"
        icon="pi pi-check"
        :loading="sending"
        :disabled="loading || !etat?.a_payer.agents"
        data-test="virements-confirmer"
        @click="creer"
      />
    </template>
  </Dialog>

  <OrdreDialog :ordre="ouvert" @close="ouvert = null" @change="retourFait" />
</template>

<style scoped>
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: end;
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.field > span:first-child {
  font-size: 0.85rem;
}

.creer {
  margin-left: auto;
}

.message {
  margin-top: var(--sy-space-3);
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.syntheses {
  display: flex;
  flex-wrap: wrap;
  align-items: start;
  gap: var(--sy-space-4) var(--sy-space-5, 2rem);
  margin: var(--sy-space-4) 0;
  overflow-x: auto;
}

.synthese {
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
  white-space: nowrap;
}

h3 {
  margin: var(--sy-space-4) 0 var(--sy-space-2);
  font-size: 1rem;
}

.ordre {
  margin-bottom: var(--sy-space-3);
  padding: var(--sy-space-3);
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
}

.ordre header,
.ordre li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-2);
}

.ordre ul {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin: var(--sy-space-3) 0 0;
  padding: 0;
  list-style: none;
}

.table :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.table :deep(.p-datatable-tbody > tr > td) {
  vertical-align: top;
}

.table :deep(.droite) {
  text-align: right;
  white-space: nowrap;
}

.table :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.numero {
  margin-left: var(--sy-space-2);
  white-space: nowrap;
}

.petit {
  font-size: 0.8rem;
}

.avis {
  color: var(--sy-warning);
}

.erreur {
  color: var(--sy-danger);
}

.confirmation p {
  margin: 0 0 var(--sy-space-3);
}
</style>
