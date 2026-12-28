<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import SelectButton from 'primevue/selectbutton'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import {
  fetchControle,
  fetchFacture,
  fetchLignes,
  fetchReleve,
  retirerLigne,
  soumettreFacture,
  type Controle,
  type Facture,
  type Ligne,
} from '@/features/social/api/factures'
import type { Prestataire } from '@/features/social/api/prestataires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, nomMois } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

import AnnulerFactureDialog from './AnnulerFactureDialog.vue'
import ConfirmerDialog from './ConfirmerDialog.vue'
import ControleFacture from './ControleFacture.vue'
import DecisionDialog from './DecisionDialog.vue'
import EtatFactureTag from './EtatFactureTag.vue'
import FactureDialog from './FactureDialog.vue'
import ImporterLignesDialog from './ImporterLignesDialog.vue'
import LigneDialog from './LigneDialog.vue'

// An invoice: what the provider wrote, its lines by page, and their entry (invoice entry D5, D7, D11).
const props = defineProps<{ id: number; prestataires: Prestataire[] }>()
defineEmits<{ retour: [] }>()

const auth = useAuthStore()
const toast = useToast()
const TAILLE = 50
const facture = ref<Facture | null>(null)
const lignes = ref<Ligne[]>([])
const total = ref(0)
const q = ref('')
const page = ref(1)
const loading = ref(true)
const error = ref<string | null>(null)
const VUES = [
  { value: 'lignes', label: 'Lignes' },
  { value: 'controle', label: 'Contrôle' },
]
const vue = ref('lignes')
/** How many times the invoice was read: its control follows. */
const version = ref(0)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const [lue, page1] = await Promise.all([
      fetchFacture(props.id),
      fetchLignes(props.id, { q: q.value.trim(), page: page.value }),
    ])
    if (call !== latest) return
    facture.value = lue
    version.value++
    lignes.value = page1.results
    total.value = page1.count
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
watch(() => props.id, charger, { immediate: true })
let minuterie: ReturnType<typeof setTimeout> | undefined
onBeforeUnmount(() => clearTimeout(minuterie))
function chercher() {
  clearTimeout(minuterie)
  page.value = 1
  minuterie = setTimeout(charger, 300)
}
function tourner(choisie: number) {
  page.value = choisie
  void charger()
}

const peutEcrire = computed(
  () => auth.can('social.change_facturesoins') && facture.value?.modifiable === true,
)
const ecart = computed(() =>
  facture.value ? Number(facture.value.total_annonce) - Number(facture.value.somme) : 0,
)
const resume = computed(() => {
  const f = facture.value
  if (!f) return []
  return [
    ['Prestataire', f.prestataire_nom],
    ['Mois', nomMois(f.mois)],
    ['Date', formatDate(f.date_facture)],
    ['Total écrit', `${montant(f.total_annonce)} ${f.devise}`],
    ['Somme des lignes', `${montant(f.somme)} ${f.devise}`],
    ...(f.a_payer === null ? [] : [['Montant à payer', `${montant(f.a_payer)} ${f.devise}`]]),
    ...(f.a_payer !== null && f.quote_part
      ? [['Quote-part des agents', `${f.quote_part} % des montants admis`]]
      : []),
    ['Fichier', f.fichier_nom || '—'],
    ['Enregistrée par', f.auteur ?? '—'],
  ]
})

const conteste = computed(() =>
  facture.value?.a_payer ? Number(facture.value.total_annonce) - Number(facture.value.a_payer) : 0,
)

/** A gesture without a form: its refusal is a notice. */
const occupe = ref(false)
async function agir(faire: () => Promise<unknown>) {
  occupe.value = true
  try {
    await faire()
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 8000 })
  } finally {
    occupe.value = false
  }
}
/** What is about to be submitted, read again just before. */
const aSoumettre = ref<Controle | null>(null)
const soumission = ref(false)
function preparer() {
  void agir(async () => {
    aSoumettre.value = await fetchControle(props.id, { anomalie: null, page: 1 })
    soumission.value = true
  })
}

const decision = ref(false)
function decider(ligne: Ligne) {
  choisie.value = ligne
  decision.value = true
}
const formulaire = ref(false)
const importation = ref(false)
const annulation = ref(false)
const saisieLigne = ref(false)
const confirmation = ref(false)
const choisie = ref<Ligne | null>(null)
function saisir(ligne: Ligne | null) {
  choisie.value = ligne
  saisieLigne.value = true
}
function demander(ligne: Ligne) {
  choisie.value = ligne
  confirmation.value = true
}
async function fait(texte: string) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  // The last line of the last page withdrawn, or fewer lines imported: that page may be gone.
  if (lignes.value.length <= 1 || texte.includes('importée')) page.value = 1
  await charger()
}
</script>

<template>
  <div class="entete">
    <Button
      label="Toutes les factures"
      icon="pi pi-arrow-left"
      severity="secondary"
      text
      data-test="facture-retour"
      @click="$emit('retour')"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="facture-erreur">
    La facture n'a pas pu être chargée : {{ error }}
  </Message>
  <template v-else-if="facture">
    <div class="titre">
      <h3>Facture {{ facture.numero }}</h3>
      <EtatFactureTag :facture="facture" />
      <div v-if="conteste > 0 && facture.etat === 'validee'" class="gestes">
        <Button
          label="Relevé des contestations"
          icon="pi pi-file-pdf"
          severity="secondary"
          outlined
          :loading="occupe"
          data-test="facture-releve"
          @click="agir(async () => telecharger(await fetchReleve(facture!.id)))"
        />
      </div>
      <div v-if="peutEcrire" class="gestes">
        <Button
          label="Corriger"
          icon="pi pi-pencil"
          severity="secondary"
          outlined
          data-test="facture-corriger"
          @click="formulaire = true"
        />
        <Button
          label="Importer les lignes"
          icon="pi pi-upload"
          severity="secondary"
          outlined
          data-test="facture-importer"
          @click="importation = true"
        />
        <Button
          label="Annuler la facture"
          severity="danger"
          text
          data-test="facture-annuler"
          @click="annulation = true"
        />
        <Button
          v-if="facture.peut_soumettre && facture.nombre"
          label="Soumettre"
          icon="pi pi-send"
          :loading="occupe"
          data-test="facture-soumettre"
          @click="preparer"
        />
      </div>
    </div>
    <Message v-if="facture.motif_annulation" severity="error" :closable="false">
      Annulée : « {{ facture.motif_annulation }} »
    </Message>
    <Message
      v-if="facture.etat === 'rejetee' && facture.dernier_motif"
      severity="error"
      :closable="false"
      data-test="facture-rejet"
    >
      Rejetée : « {{ facture.dernier_motif }} »
      {{ facture.peut_soumettre ? 'Corrigez-la, puis soumettez-la à nouveau.' : '' }}
    </Message>
    <dl data-test="facture-resume">
      <div v-for="[libelle, valeur] in resume" :key="libelle">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd>{{ valeur }}</dd>
      </div>
    </dl>
    <Message
      v-if="vue === 'lignes' && facture.nombre && ecart"
      severity="warn"
      :closable="false"
      data-test="facture-ecart"
    >
      Le total écrit et la somme des lignes diffèrent de {{ montant(Math.abs(ecart).toFixed(2)) }}
      {{ facture.devise }}.
    </Message>

    <SelectButton
      v-model="vue"
      :options="VUES"
      option-label="label"
      option-value="value"
      :allow-empty="false"
      aria-label="Afficher"
      data-test="facture-vue"
    />
    <ControleFacture
      v-if="vue === 'controle'"
      :facture="facture"
      :version="version"
      :peut-ecrire="peutEcrire"
      @corriger="saisir"
      @decider="decider"
    />
    <template v-else>
      <div class="toolbar" role="search" aria-label="Chercher une ligne">
        <IconField class="search">
          <InputIcon class="pi pi-search" />
          <InputText
            v-model="q"
            placeholder="Bon, patient ou acte"
            aria-label="Rechercher une ligne"
            data-test="lignes-texte"
            @update:model-value="chercher"
          />
        </IconField>
        <Button
          v-if="peutEcrire"
          label="Ajouter une ligne"
          icon="pi pi-plus"
          class="ajouter"
          data-test="lignes-ajouter"
          @click="saisir(null)"
        />
      </div>
      <p class="sy-muted compte" data-test="lignes-compte">
        {{ total }} ligne{{ total > 1 ? 's' : '' }}
      </p>
      <DataTable
        :value="lignes"
        :loading="loading"
        data-key="id"
        lazy
        size="small"
        :paginator="total > TAILLE"
        :rows="TAILLE"
        :total-records="total"
        :first="(page - 1) * TAILLE"
        class="liste"
        data-test="lignes"
        @page="tourner($event.page + 1)"
      >
        <template #empty>
          <p v-if="!loading" class="sy-muted vide" data-test="lignes-vide">
            {{ q.trim() ? 'Aucune ligne ne correspond.' : 'Aucune ligne pour le moment.' }}
          </p>
        </template>
        <Column header="Bon" class="fixe">
          <template #body="{ data }">{{ data.numero_bon || '—' }}</template>
        </Column>
        <Column field="patient" header="Patient" />
        <Column header="Soins" class="fixe">
          <template #body="{ data }">{{ formatDate(data.date_soins) }}</template>
        </Column>
        <Column header="Acte">
          <template #body="{ data }">
            {{ [data.code, data.libelle].filter(Boolean).join(' — ') }}
          </template>
        </Column>
        <Column header="Quantité" class="nombre">
          <template #body="{ data }">{{ Number(data.quantite).toLocaleString('fr-FR') }}</template>
        </Column>
        <Column header="Prix unitaire" class="nombre">
          <template #body="{ data }">{{ montant(data.prix_unitaire) }}</template>
        </Column>
        <Column header="Montant" class="nombre">
          <template #body="{ data }">{{ montant(data.montant) }}</template>
        </Column>
        <Column v-if="peutEcrire" class="fixe">
          <template #header><span class="sr">Actions</span></template>
          <template #body="{ data }">
            <Button
              icon="pi pi-check-square"
              severity="secondary"
              text
              rounded
              :aria-label="`Décider du montant admis de la ligne ${data.rang}`"
              title="Décider du montant admis"
              data-test="ligne-decider"
              @click="decider(data)"
            />
            <Button
              icon="pi pi-pencil"
              severity="secondary"
              text
              rounded
              :aria-label="`Corriger la ligne ${data.rang}`"
              data-test="ligne-corriger"
              @click="saisir(data)"
            />
            <Button
              icon="pi pi-trash"
              severity="secondary"
              text
              rounded
              :aria-label="`Retirer la ligne ${data.rang}`"
              data-test="ligne-retirer"
              @click="demander(data)"
            />
          </template>
        </Column>
      </DataTable>
    </template>

    <template v-if="peutEcrire">
      <FactureDialog
        v-model:visible="formulaire"
        :facture="facture"
        :prestataires="prestataires"
        @fait="fait"
      />
      <ImporterLignesDialog v-model:visible="importation" :facture="facture" @fait="fait" />
      <AnnulerFactureDialog v-model:visible="annulation" :facture="facture" @fait="fait" />
      <LigneDialog v-model:visible="saisieLigne" :facture="facture" :ligne="choisie" @fait="fait" />
      <DecisionDialog v-model:visible="decision" :facture="facture" :ligne="choisie" @fait="fait" />
      <ConfirmerDialog
        v-model:visible="soumission"
        titre="Soumettre cette facture ?"
        action="Soumettre"
        ordinaire
        :faire="() => soumettreFacture(facture!.id)"
        @fait="fait('Facture soumise.')"
      >
        <template v-if="aSoumettre">
          <strong data-test="soumission-montant">
            {{ montant(aSoumettre.totaux.a_payer) }} {{ facture.devise }} à payer</strong
          >, {{ montant(aSoumettre.totaux.conteste) }} {{ facture.devise }} contestés. Votre
          supérieur la validera ; elle ne changera plus, sauf s'il la rejette.
          <span v-if="aSoumettre.approbation" class="bloc" data-test="soumission-approbation">
            La Direction RH l'approuvera ensuite. {{ aSoumettre.approbation }}
          </span>
        </template>
      </ConfirmerDialog>
      <ConfirmerDialog
        v-model:visible="confirmation"
        titre="Retirer cette ligne ?"
        action="Retirer la ligne"
        :faire="() => retirerLigne(choisie!.id)"
        @fait="fait('Ligne retirée.')"
      >
        {{ choisie?.patient }}, {{ choisie?.libelle || choisie?.code }} ne comptera plus dans cette
        facture.
      </ConfirmerDialog>
    </template>
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped src="./facture.css"></style>
