<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import Select from 'primevue/select'
import SelectButton from 'primevue/selectbutton'
import { useToast } from 'primevue/usetoast'

import { montant } from '@/features/paie/api/calcul'
import {
  fetchConsommation,
  fetchConsommationExcel,
  type Consommation,
  type Demande,
  type Groupe,
  type Rang,
} from '@/features/social/api/consommation'
import { fetchPrestataires, type Prestataire } from '@/features/social/api/prestataires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { localDate, nomMois } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

/** « Social › Consommation »: what the validated invoices cost (medical consumption D3). */
const toast = useToast()
const TAILLE = 50
const GROUPES: { value: Groupe; label: string }[] = [
  { value: 'agent', label: 'Par agent' },
  { value: 'beneficiaire', label: 'Par bénéficiaire' },
  { value: 'prestataire', label: 'Par prestataire' },
  { value: 'mois', label: 'Par mois' },
]
const TITRES: Record<Groupe, string> = {
  agent: 'Agent',
  beneficiaire: 'Bénéficiaire',
  prestataire: 'Prestataire',
  mois: 'Mois',
}
const aujourdhui = new Date()
const filtres = reactive({
  groupe: 'agent' as Groupe,
  du: new Date(aujourdhui.getFullYear(), 0, 1),
  au: new Date(aujourdhui.getFullYear(), aujourdhui.getMonth(), 1),
  prestataire: null as number | null,
})
/** The agent whose family is read (D4). */
const agent = ref<Rang | null>(null)
const demande = computed<Demande>(() => ({
  ...filtres,
  du: localDate(filtres.du).slice(0, 7),
  au: localDate(filtres.au).slice(0, 7),
  agent: agent.value?.agent ?? null,
}))

const lue = ref<Consommation | null>(null)
/** What the rows on screen were read by: the button may already say something else. */
const groupe = ref<Groupe>('agent')
const page = ref(1)
const loading = ref(true)
const error = ref<string | null>(null)
let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  const voulu = demande.value
  try {
    const reponse = await fetchConsommation(voulu, page.value)
    if (call !== latest) return
    lue.value = reponse
    groupe.value = voulu.groupe
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
function relire() {
  page.value = 1
  void charger()
}
function tourner(choisie: number) {
  page.value = choisie
  void charger()
}
function ouvrir(rang: Rang) {
  agent.value = rang
  filtres.groupe = 'beneficiaire'
  relire()
}
function fermer() {
  agent.value = null
  filtres.groupe = 'agent'
  relire()
}

const prestataires = ref<Prestataire[]>([])
onMounted(async () => {
  void charger()
  try {
    prestataires.value = await fetchPrestataires()
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  }
})

const occupe = ref(false)
async function exporter() {
  occupe.value = true
  try {
    telecharger(await fetchConsommationExcel(demande.value))
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 8000 })
  } finally {
    occupe.value = false
  }
}
const nom = (rang: Rang) => (groupe.value === 'mois' ? nomMois(rang.cle) : rang.nom)
const reduit = computed(() => Object.entries(lue.value?.reductions ?? {}).filter(([, v]) => +v > 0))
</script>

<template>
  <div class="toolbar" role="search" aria-label="Choisir la consommation à lire">
    <SelectButton
      v-model="filtres.groupe"
      :options="agent ? GROUPES.filter((g) => g.value !== 'agent') : GROUPES"
      option-label="label"
      option-value="value"
      :allow-empty="false"
      aria-label="Regrouper"
      class="groupes"
      data-test="consommation-groupe"
      @update:model-value="relire"
    />
  </div>
  <div class="toolbar">
    <div class="champ">
      <label for="consommation-du">Factures de</label>
      <DatePicker
        v-model="filtres.du"
        input-id="consommation-du"
        view="month"
        date-format="MM yy"
        :max-date="filtres.au"
        :manual-input="false"
        show-icon
        icon-display="input"
        data-test="consommation-du"
        @update:model-value="relire"
      />
    </div>
    <div class="champ">
      <label for="consommation-au">à</label>
      <DatePicker
        v-model="filtres.au"
        input-id="consommation-au"
        view="month"
        date-format="MM yy"
        :min-date="filtres.du"
        :manual-input="false"
        show-icon
        icon-display="input"
        data-test="consommation-au"
        @update:model-value="relire"
      />
    </div>
    <Select
      v-model="filtres.prestataire"
      :options="prestataires"
      option-label="nom"
      option-value="id"
      placeholder="Tous les prestataires"
      show-clear
      filter
      class="filtre"
      aria-label="Prestataire"
      data-test="consommation-prestataire"
      @update:model-value="relire"
    />
    <Button
      label="Excel"
      icon="pi pi-file-excel"
      severity="secondary"
      outlined
      class="ajouter"
      :loading="occupe"
      :disabled="!lue?.count"
      data-test="consommation-excel"
      @click="exporter"
    />
  </div>

  <div v-if="agent" class="famille" data-test="consommation-agent">
    <Button
      label="Tous les agents"
      icon="pi pi-arrow-left"
      severity="secondary"
      text
      data-test="consommation-retour"
      @click="fermer"
    />
    <strong>{{ agent.nom }}</strong> <span class="sy-muted sy-num">{{ agent.detail }}</span>
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="consommation-erreur">
    La consommation n'a pas pu être lue : {{ error }}
  </Message>
  <template v-else>
    <dl v-if="lue" data-test="consommation-totaux">
      <div>
        <dt class="sy-muted">{{ agent ? 'Soins admis en USD' : 'Dépense en USD' }}</dt>
        <dd class="total">{{ montant(lue.totaux.USD) }} USD</dd>
      </div>
      <div>
        <dt class="sy-muted">{{ agent ? 'Soins admis en CDF' : 'Dépense en CDF' }}</dt>
        <dd class="total">{{ montant(lue.totaux.CDF) }} CDF</dd>
      </div>
      <div v-for="[devise, valeur] in reduit" :key="devise" data-test="consommation-reduction">
        <dt class="sy-muted">Réductions des factures</dt>
        <dd>{{ montant(valeur) }} {{ devise }}, déjà déduits</dd>
      </div>
    </dl>
    <DataTable
      :value="lue?.results ?? []"
      :loading="loading"
      data-key="cle"
      lazy
      size="small"
      :paginator="(lue?.count ?? 0) > TAILLE"
      :rows="TAILLE"
      :total-records="lue?.count ?? 0"
      :first="(page - 1) * TAILLE"
      class="liste"
      data-test="consommation"
      @page="tourner($event.page + 1)"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide" data-test="consommation-vide">
          Aucune facture validée pour cette période.
        </p>
      </template>
      <Column :header="TITRES[groupe]">
        <template #body="{ data }">
          <button
            v-if="groupe === 'agent' && data.agent"
            type="button"
            class="lien"
            :aria-label="`${data.nom} : voir ses bénéficiaires`"
            data-test="consommation-ouvrir"
            @click="ouvrir(data)"
          >
            {{ data.nom }}
          </button>
          <template v-else>{{ nom(data) }}</template>
          <span v-if="data.detail" class="bloc sy-muted">{{ data.detail }}</span>
        </template>
      </Column>
      <Column field="bons" header="Bons" class="nombre" />
      <Column field="actes" header="Actes" class="nombre" />
      <Column header="USD" class="nombre">
        <template #body="{ data }">{{ montant(data.montants.USD) }}</template>
      </Column>
      <Column header="CDF" class="nombre">
        <template #body="{ data }">{{ montant(data.montants.CDF) }}</template>
      </Column>
    </DataTable>
    <p class="sy-muted note">
      Montants admis des factures validées, selon le mois de la facture. Les deux devises ne
      s'additionnent pas.
    </p>
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped src="./facture.css"></style>
<style scoped>
.groupes {
  flex-wrap: wrap;
  max-width: 100%;
}

.champ {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
}

.famille {
  margin: var(--sy-space-3) 0;
}

.total {
  font-size: 1.15rem;
  font-weight: 600;
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}
</style>
