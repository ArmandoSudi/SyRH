<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Drawer from 'primevue/drawer'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { normalise } from '@/features/referentiels/components/tree'
import {
  ETAT_SEVERITE,
  ETATS,
  fetchPrestataires,
  TYPES,
  type Convention,
  type EtatConvention,
  type Prestataire,
  type TypePrestataire,
} from '@/features/social/api/prestataires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

import ConventionDialog from './ConventionDialog.vue'
import PrestataireDialog from './PrestataireDialog.vue'
import PrestatairePanel from './PrestatairePanel.vue'

/**
 * « Social › Prestataires » (hospitals and providers D17, D18): the hospitals, pharmacies,
 * laboratories and opticians, with the state of their agreement today. Social adds and corrects;
 * the Direction RH reads.
 */
const auth = useAuthStore()
const toast = useToast()

const prestataires = ref<Prestataire[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const rows = await fetchPrestataires()
    if (call === latest) prestataires.value = rows
  } catch (e) {
    if (call !== latest) return
    error.value = messagesErreur(e).join(' ')
    prestataires.value = []
  } finally {
    if (call === latest) loading.value = false
  }
}
onMounted(charger)

const filtres = reactive({
  texte: '',
  type: null as TypePrestataire | null,
  etat: null as EtatConvention | null,
})
const filtre = computed(() => Boolean(filtres.texte.trim() || filtres.type || filtres.etat))
function effacer() {
  Object.assign(filtres, { texte: '', type: null, etat: null })
}

const visibles = computed(() => {
  const cherche = normalise(filtres.texte.trim())
  return prestataires.value.filter(
    (p) =>
      (!filtres.type || p.type === filtres.type) &&
      (!filtres.etat || p.etat === filtres.etat) &&
      (!cherche || [p.code, p.nom, p.ville].some((t) => normalise(t).includes(cherche))),
  )
})
const compte = computed(() => {
  const n = visibles.value.length
  return `${n} prestataire${n > 1 ? 's' : ''}`
})

/** The date that explains the state; the next agreement when several are to come. */
function echeance(p: Prestataire): string {
  const memes = p.conventions.filter((c) => c.etat === p.etat)
  const c = p.etat === 'a_venir' ? memes[memes.length - 1] : memes[0]
  if (!c) return ''
  if (p.etat === 'a_venir') return `à partir du ${formatDate(c.date_debut)}`
  if (p.etat === 'terminee') return `le ${formatDate(c.date_fin)}`
  return c.date_fin ? `jusqu'au ${formatDate(c.date_fin)}` : 'sans fin'
}

const ouvertId = ref<number | null>(null)
const ouvert = computed(() => prestataires.value.find((p) => p.id === ouvertId.value) ?? null)
const panneau = computed({
  get: () => ouvert.value !== null,
  set: (v) => {
    if (!v) ouvertId.value = null
  },
})

const peutAjouter = computed(() => auth.can('social.add_prestataire'))
const peutCorriger = computed(() => auth.can('social.change_prestataire'))
const peutAjouterConvention = computed(() => auth.can('social.add_convention'))

const formulaire = ref(false)
const aCorriger = ref<Prestataire | null>(null)
function saisir(prestataire: Prestataire | null) {
  aCorriger.value = prestataire
  formulaire.value = true
}

const formulaireConvention = ref(false)
const convention = ref<Convention | null>(null)
function saisirConvention(choisie: Convention | null) {
  convention.value = choisie
  formulaireConvention.value = true
}

async function fait(texte: string, id?: number) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  await charger()
  if (id) ouvertId.value = id
}
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les prestataires">
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="filtres.texte"
        placeholder="Code, nom ou ville"
        aria-label="Rechercher un prestataire"
        data-test="prestataires-texte"
      />
    </IconField>
    <Select
      v-model="filtres.type"
      :options="TYPES"
      option-label="label"
      option-value="value"
      placeholder="Type"
      aria-label="Type"
      show-clear
      class="filtre"
      data-test="prestataires-type"
    />
    <Select
      v-model="filtres.etat"
      :options="ETATS"
      option-label="label"
      option-value="value"
      placeholder="Convention"
      aria-label="Convention"
      show-clear
      class="filtre"
      data-test="prestataires-etat"
    />
    <Button
      v-if="filtre"
      label="Effacer les filtres"
      icon="pi pi-filter-slash"
      severity="secondary"
      text
      data-test="prestataires-effacer"
      @click="effacer"
    />
    <Button
      v-if="peutAjouter"
      label="Ajouter un prestataire"
      icon="pi pi-plus"
      class="ajouter"
      data-test="prestataires-ajouter"
      @click="saisir(null)"
    />
  </div>

  <Message v-if="error" severity="error" :closable="false" data-test="prestataires-erreur">
    Les prestataires n'ont pas pu être chargés : {{ error }}
  </Message>
  <template v-else>
    <p v-if="!loading" class="sy-muted compte" data-test="prestataires-compte">{{ compte }}</p>
    <DataTable
      :value="visibles"
      :loading="loading"
      data-key="id"
      class="liste"
      data-test="prestataires"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide">
          {{
            filtre
              ? 'Aucun prestataire ne correspond à ces filtres.'
              : 'Aucun prestataire enregistré.'
          }}
        </p>
      </template>
      <Column header="Nom">
        <template #body="{ data }">
          <button type="button" class="lien" data-test="prestataire" @click="ouvertId = data.id">
            {{ data.nom }}
          </button>
          <span class="sy-muted sy-num bloc">{{ data.code }}</span>
        </template>
      </Column>
      <Column header="Type" field="type_libelle" />
      <Column header="Ville" field="ville" />
      <Column header="Convention">
        <template #body="{ data }">
          <Tag :value="data.etat_libelle" :severity="ETAT_SEVERITE[data.etat as EtatConvention]" />
          <span class="sy-muted sy-num bloc">{{ echeance(data) }}</span>
        </template>
      </Column>
    </DataTable>
  </template>

  <Drawer
    v-model:visible="panneau"
    position="right"
    :header="ouvert?.nom"
    class="prestataire-drawer"
    data-test="prestataire-panneau"
  >
    <PrestatairePanel
      v-if="ouvert"
      :prestataire="ouvert"
      :peut-corriger="peutCorriger"
      :peut-ajouter="peutAjouterConvention"
      @corriger="saisir(ouvert)"
      @convention="saisirConvention"
    />
  </Drawer>

  <PrestataireDialog v-model:visible="formulaire" :prestataire="aCorriger" @fait="fait" />
  <ConventionDialog
    v-if="ouvert"
    v-model:visible="formulaireConvention"
    :prestataire="ouvert"
    :convention="convention"
    @fait="fait"
  />
</template>

<style scoped>
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-4);
}

.search {
  min-width: 16rem;
}

.search :deep(input) {
  width: 100%;
}

.filtre {
  min-width: 11rem;
}

.ajouter {
  margin-left: auto;
}

.compte {
  margin: 0 0 var(--sy-space-2);
}

.vide {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

.lien {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.lien:hover {
  text-decoration: underline;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

@media (max-width: 640px) {
  .search,
  .filtre {
    flex: 1 1 100%;
    min-width: 0;
  }
}
</style>

<style>
/* Teleported to the body: out of reach of the scoped styles. */
.prestataire-drawer.p-drawer {
  width: min(28rem, 100vw);
}
</style>
