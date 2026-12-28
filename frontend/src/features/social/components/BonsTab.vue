<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Drawer from 'primevue/drawer'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  fetchBon,
  fetchBons,
  fetchBonsARevoir,
  fetchTypesSoin,
  type Bon,
  type BonDetail,
  type FiltresBons,
  type TypeSoin,
} from '@/features/social/api/bons'
import { fetchPrestataires, type Prestataire } from '@/features/social/api/prestataires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, localDate } from '@/shared/utils/dates'

import BonDialog from './BonDialog.vue'
import BonPanel from './BonPanel.vue'
import StatutBon from './StatutBon.vue'
import TypesSoinDialog from './TypesSoinDialog.vue'
import VerifierDialog from './VerifierDialog.vue'

/**
 * « Social › Bons de soins » (care vouchers D23): the vouchers, newest first, by page, filtered by
 * the server. Social issues and prints; the Direction RH reads. Both check a code (voucher printing
 * D19).
 */
const auth = useAuthStore()
const toast = useToast()

const TAILLE = 25
const bons = ref<Bon[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const VIDES = {
  q: '',
  debut: null as Date | null,
  fin: null as Date | null,
  prestataire: null as number | null,
  type_soin: null as number | null,
  urgence: null as 'oui' | 'non' | null,
  statut: null as FiltresBons['statut'],
}
const filtres = reactive({ ...VIDES })
const page = ref(1)
const filtre = computed(() => Object.values({ ...filtres, q: filtres.q.trim() }).some(Boolean))
const GENRES = [
  { value: 'non', label: 'Bons ordinaires' },
  { value: 'oui', label: 'Urgences' },
]
const STATUTS = [
  { value: 'emis', label: 'Émis' },
  { value: 'utilise', label: 'Utilisés' },
  { value: 'facture', label: 'Facturés' },
  { value: 'expire', label: 'Expirés' },
  { value: 'annule', label: 'Annulés' },
  { value: 'a_revoir', label: 'À revoir' },
]

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const lue = await fetchBons({
      ...filtres,
      q: filtres.q.trim(),
      debut: filtres.debut && localDate(filtres.debut),
      fin: filtres.fin && localDate(filtres.fin),
      page: page.value,
    })
    if (call !== latest) return
    bons.value = lue.results
    // Beside the list: its absence hides the notice only.
    void compterARevoir()
    total.value = lue.count
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}

// The open vouchers whose right has ended since (voucher lifecycle D10).
const aRevoir = ref(0)
async function compterARevoir() {
  try {
    aRevoir.value = (await fetchBonsARevoir()).length
  } catch {
    aRevoir.value = 0
  }
}
function voirARevoir() {
  Object.assign(filtres, VIDES, { statut: 'a_revoir' })
  filtrer()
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

// What the filters and the forms offer.
const prestataires = ref<Prestataire[]>([])
const types = ref<TypeSoin[]>([])
async function chargerListes() {
  try {
    ;[prestataires.value, types.value] = await Promise.all([fetchPrestataires(), fetchTypesSoin()])
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  }
}
onMounted(() => {
  void charger()
  void chargerListes()
})

const compte = computed(() => `${total.value} bon${total.value > 1 ? 's' : ''}`)

const ouvert = ref<Bon | BonDetail | null>(null)
let lecture = 0
/** The row at once, then its prints. */
async function voir(id: number, ligne: Bon | null = null) {
  const call = ++lecture
  if (ligne) ouvert.value = ligne
  try {
    const lu = await fetchBon(id)
    if (call === lecture) ouvert.value = lu
  } catch (e) {
    if (call === lecture)
      toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  }
}
const panneau = computed({
  get: () => ouvert.value !== null,
  set: (v) => {
    if (v) return
    lecture++
    ouvert.value = null
  },
})

const peutEmettre = computed(() => auth.can('social.add_bondesoins'))
const peutImprimer = computed(() => auth.can('social.add_impressionbon'))
const peutGererTypes = computed(
  () => auth.can('social.add_typesoin') && auth.can('social.change_typesoin'),
)
const formulaire = ref(false)
const urgence = ref(false)
const aCorriger = ref<Bon | null>(null)
function saisir(enUrgence: boolean, bon: Bon | null = null) {
  urgence.value = enUrgence
  aCorriger.value = bon
  formulaire.value = true
}
const gestionTypes = ref(false)
const verification = ref(false)

async function change(texte: string) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  const id = ouvert.value?.id
  await Promise.all([charger(), id && voir(id)])
}
async function fait(texte: string, id: number) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  page.value = 1
  await charger()
  await voir(id)
}
</script>

<template>
  <div class="toolbar">
    <Button
      v-if="peutEmettre"
      label="Nouveau bon"
      icon="pi pi-plus"
      data-test="bons-nouveau"
      @click="saisir(false)"
    />
    <Button
      v-if="peutEmettre"
      label="Bon d'urgence"
      icon="pi pi-bolt"
      severity="secondary"
      outlined
      data-test="bons-urgence"
      @click="saisir(true)"
    />
    <Button
      label="Vérifier un bon"
      icon="pi pi-qrcode"
      severity="secondary"
      outlined
      data-test="bons-verifier"
      @click="verification = true"
    />
    <Button
      v-if="peutGererTypes"
      label="Types de soin"
      icon="pi pi-list"
      severity="secondary"
      text
      class="ajouter"
      data-test="bons-types"
      @click="gestionTypes = true"
    />
  </div>
  <div class="toolbar" role="search" aria-label="Filtrer les bons">
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="filtres.q"
        placeholder="Numéro, nom ou matricule"
        aria-label="Rechercher un bon"
        data-test="bons-texte"
        @update:model-value="filtrer(300)"
      />
    </IconField>
    <DatePicker
      v-model="filtres.debut"
      date-format="dd/mm/yy"
      placeholder="Émis depuis le"
      aria-label="Émis depuis le"
      show-icon
      icon-display="input"
      show-button-bar
      class="filtre"
      data-test="bons-debut"
      @update:model-value="filtrer()"
    />
    <DatePicker
      v-model="filtres.fin"
      date-format="dd/mm/yy"
      placeholder="Émis jusqu'au"
      aria-label="Émis jusqu'au"
      show-icon
      icon-display="input"
      show-button-bar
      class="filtre"
      data-test="bons-fin"
      @update:model-value="filtrer()"
    />
    <Select
      v-model="filtres.prestataire"
      :options="prestataires"
      option-label="nom"
      option-value="id"
      placeholder="Prestataire"
      aria-label="Prestataire"
      show-clear
      class="filtre"
      data-test="bons-prestataire"
      @update:model-value="filtrer()"
    />
    <Select
      v-model="filtres.type_soin"
      :options="types"
      option-label="nom"
      option-value="id"
      placeholder="Type de soin"
      aria-label="Type de soin"
      show-clear
      class="filtre"
      data-test="bons-type"
      @update:model-value="filtrer()"
    />
    <Select
      v-model="filtres.urgence"
      :options="GENRES"
      option-label="label"
      option-value="value"
      placeholder="Ordinaires et urgences"
      aria-label="Ordinaires ou urgences"
      show-clear
      class="filtre"
      data-test="bons-genre"
      @update:model-value="filtrer()"
    />
    <Select
      v-model="filtres.statut"
      :options="STATUTS"
      option-label="label"
      option-value="value"
      placeholder="Statut"
      aria-label="Statut"
      show-clear
      class="filtre"
      data-test="bons-statut"
      @update:model-value="filtrer()"
    />
    <Button
      v-if="filtre"
      label="Effacer les filtres"
      icon="pi pi-filter-slash"
      severity="secondary"
      text
      data-test="bons-effacer"
      @click="effacer"
    />
  </div>

  <Message
    v-if="aRevoir && filtres.statut !== 'a_revoir'"
    severity="warn"
    :closable="false"
    class="a-revoir"
    data-test="bons-a-revoir"
  >
    {{
      aRevoir > 1
        ? `Pour ${aRevoir} bons encore ouverts, le droit a pris fin depuis l'émission.`
        : "Pour un bon encore ouvert, le droit a pris fin depuis l'émission."
    }}
    <button type="button" class="lien" data-test="bons-voir-a-revoir" @click="voirARevoir">
      À revoir
    </button>
  </Message>
  <Message v-if="error" severity="error" :closable="false" data-test="bons-erreur">
    Les bons n'ont pas pu être chargés : {{ error }}
  </Message>
  <template v-else>
    <p v-if="!loading" class="sy-muted compte" data-test="bons-compte">{{ compte }}</p>
    <DataTable
      :value="bons"
      :loading="loading"
      data-key="id"
      lazy
      :paginator="total > TAILLE"
      :rows="TAILLE"
      :total-records="total"
      :first="(page - 1) * TAILLE"
      class="liste"
      data-test="bons"
      @page="tourner($event.page + 1)"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide" data-test="bons-vide">
          {{ filtre ? 'Aucun bon ne correspond à ces filtres.' : 'Aucun bon émis.' }}
        </p>
      </template>
      <Column header="Numéro">
        <template #body="{ data }">
          <button type="button" class="lien sy-num" data-test="bon" @click="voir(data.id, data)">
            {{ data.numero }}
          </button>
        </template>
      </Column>
      <Column header="Bénéficiaire">
        <template #body="{ data }">
          {{ data.beneficiaire_nom }}
          <span class="sy-muted bloc">
            <template v-if="data.lien !== 'agent'"
              >{{ data.lien_libelle }} de {{ data.agent_nom }},
            </template>
            <span class="sy-num">{{ data.agent_matricule }}</span>
          </span>
        </template>
      </Column>
      <Column header="Prestataire">
        <template #body="{ data }">
          {{ data.prestataire_nom }}
          <span class="sy-muted bloc">{{ data.type_soin_nom }}</span>
        </template>
      </Column>
      <Column header="Dates">
        <template #body="{ data }">
          <span class="sy-num nowrap">{{ formatDate(data.date_emission) }}</span>
          <span class="sy-muted sy-num bloc nowrap">{{
            data.urgence
              ? `soins du ${formatDate(data.date_soins)}`
              : `jusqu'au ${formatDate(data.date_fin)}`
          }}</span>
        </template>
      </Column>
      <Column header="Statut">
        <template #body="{ data }"><StatutBon :bon="data" /></template>
      </Column>
    </DataTable>
  </template>

  <Drawer
    v-model:visible="panneau"
    position="right"
    :header="ouvert ? `Bon ${ouvert.numero}` : ''"
    :style="{ width: 'min(28rem, 100vw)' }"
    data-test="bon-panneau"
  >
    <BonPanel
      v-if="ouvert"
      :bon="ouvert"
      :peut-imprimer="peutImprimer"
      actions
      @corriger="saisir(true, ouvert)"
      @imprime="voir(ouvert.id)"
      @change="change"
    />
  </Drawer>

  <BonDialog
    v-if="peutEmettre"
    v-model:visible="formulaire"
    :urgence="urgence"
    :bon="aCorriger"
    :prestataires="prestataires"
    :types="types"
    @fait="fait"
  />
  <VerifierDialog v-model:visible="verification" />
  <TypesSoinDialog v-if="peutGererTypes" v-model:visible="gestionTypes" @change="chargerListes" />
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.compte {
  margin: 0 0 var(--sy-space-2);
}

.a-revoir {
  margin-bottom: var(--sy-space-3);
}

.a-revoir .lien {
  text-decoration: underline;
}

.lien {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}

.lien:hover {
  text-decoration: underline;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.nowrap {
  white-space: nowrap;
}
</style>
