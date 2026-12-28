<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import { fetchFactures, type EtatFacture, type Facture } from '@/features/social/api/factures'
import { fetchPrestataires, type Prestataire } from '@/features/social/api/prestataires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { localDate, nomMois } from '@/shared/utils/dates'

import EtatFactureTag from './EtatFactureTag.vue'
import FactureDetail from './FactureDetail.vue'
import FactureDialog from './FactureDialog.vue'

/**
 * « Social › Factures » (invoice entry D11): the providers' invoices, newest month first. One of them
 * opens in the place of the list.
 */
const props = defineProps<{ ouvrir?: number | null }>()
const auth = useAuthStore()
const toast = useToast()

const TAILLE = 25
const factures = ref<Facture[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const VIDES = {
  q: '',
  prestataire: null as number | null,
  mois: null as Date | null,
  etat: null as EtatFacture | null,
}
const filtres = reactive({ ...VIDES })
const page = ref(1)
const filtre = computed(() => Object.values({ ...filtres, q: filtres.q.trim() }).some(Boolean))
const ETATS = [
  { value: 'saisie', label: 'En saisie' },
  { value: 'soumise', label: 'Soumises' },
  { value: 'a_approuver', label: 'À approuver' },
  { value: 'validee', label: 'Validées' },
  { value: 'rejetee', label: 'Rejetées' },
  { value: 'annulee', label: 'Annulées' },
]

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const lue = await fetchFactures({
      ...filtres,
      q: filtres.q.trim(),
      mois: filtres.mois && localDate(filtres.mois).slice(0, 7),
      page: page.value,
    })
    if (call !== latest) return
    factures.value = lue.results
    total.value = lue.count
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
let minuterie: ReturnType<typeof setTimeout> | undefined
onBeforeUnmount(() => clearTimeout(minuterie))
function filtrer(delai = 0) {
  clearTimeout(minuterie)
  page.value = 1
  minuterie = setTimeout(charger, delai)
}
function effacer() {
  Object.assign(filtres, VIDES)
  filtrer()
}
function tourner(choisie: number) {
  page.value = choisie
  void charger()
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

const ouverte = ref<number | null>(props.ouvrir ?? null)
function fermer() {
  ouverte.value = null
  void charger()
}
const formulaire = ref(false)
function creee(texte: string, facture: Facture) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  ouverte.value = facture.id
}
</script>

<template>
  <FactureDetail
    v-if="ouverte !== null"
    :id="ouverte"
    :prestataires="prestataires"
    @retour="fermer"
  />
  <template v-else>
    <div class="toolbar" role="search" aria-label="Filtrer les factures">
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="filtres.q"
          placeholder="Numéro"
          aria-label="Rechercher une facture"
          data-test="factures-texte"
          @update:model-value="filtrer(300)"
        />
      </IconField>
      <Select
        v-model="filtres.prestataire"
        :options="prestataires"
        option-label="nom"
        option-value="id"
        placeholder="Prestataire"
        aria-label="Prestataire"
        show-clear
        class="filtre"
        data-test="factures-prestataire"
        @update:model-value="filtrer()"
      />
      <DatePicker
        v-model="filtres.mois"
        view="month"
        date-format="MM yy"
        placeholder="Mois"
        aria-label="Mois"
        show-icon
        icon-display="input"
        show-button-bar
        class="filtre"
        data-test="factures-mois"
        @update:model-value="filtrer()"
      />
      <Select
        v-model="filtres.etat"
        :options="ETATS"
        option-label="label"
        option-value="value"
        placeholder="État"
        aria-label="État"
        show-clear
        class="filtre"
        data-test="factures-etat"
        @update:model-value="filtrer()"
      />
      <Button
        v-if="filtre"
        label="Effacer les filtres"
        icon="pi pi-filter-slash"
        severity="secondary"
        text
        data-test="factures-effacer"
        @click="effacer"
      />
      <Button
        v-if="auth.can('social.add_facturesoins')"
        label="Nouvelle facture"
        icon="pi pi-plus"
        class="ajouter"
        data-test="factures-nouvelle"
        @click="formulaire = true"
      />
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="factures-erreur">
      Les factures n'ont pas pu être chargées : {{ error }}
    </Message>
    <DataTable
      v-else
      :value="factures"
      :loading="loading"
      data-key="id"
      lazy
      :paginator="total > TAILLE"
      :rows="TAILLE"
      :total-records="total"
      :first="(page - 1) * TAILLE"
      class="liste"
      data-test="factures"
      @page="tourner($event.page + 1)"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide" data-test="factures-vide">
          {{ filtre ? 'Aucune facture ne correspond à ces filtres.' : 'Aucune facture reçue.' }}
        </p>
      </template>
      <Column header="Numéro">
        <template #body="{ data }">
          <button type="button" class="lien" data-test="facture" @click="ouverte = data.id">
            {{ data.numero }}
          </button>
        </template>
      </Column>
      <Column field="prestataire_nom" header="Prestataire" />
      <Column header="Mois">
        <template #body="{ data }">{{ nomMois(data.mois) }}</template>
      </Column>
      <Column header="Lignes" class="nombre">
        <template #body="{ data }">{{ data.nombre }}</template>
      </Column>
      <Column header="Total écrit" class="nombre">
        <template #body="{ data }">{{ montant(data.total_annonce) }} {{ data.devise }}</template>
      </Column>
      <Column header="À payer" class="nombre">
        <template #body="{ data }">
          {{ data.a_payer === null ? '—' : `${montant(data.a_payer)} ${data.devise}` }}
        </template>
      </Column>
      <Column header="État">
        <template #body="{ data }">
          <EtatFactureTag :facture="data" />
        </template>
      </Column>
    </DataTable>
    <FactureDialog
      v-if="auth.can('social.add_facturesoins')"
      v-model:visible="formulaire"
      :facture="null"
      :prestataires="prestataires"
      @fait="creee"
    />
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped src="./facture.css"></style>
<style scoped>
.toolbar {
  margin-top: 0;
}
</style>
