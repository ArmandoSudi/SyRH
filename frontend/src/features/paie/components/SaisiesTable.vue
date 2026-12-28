<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import { fetchPeriodes } from '@/features/paie/api/periodes'
import { NATURES, libelleDe } from '@/features/paie/api/rubriques'
import {
  fetchElements,
  retirerSaisie,
  type ElementsMois,
  type SaisiePaie,
} from '@/features/paie/api/saisies'
import QuotesPartsDialog from './QuotesPartsDialog.vue'
import SaisieDialog from '@/features/paie/components/SaisieDialog.vue'
import { normalise } from '@/features/referentiels/components/tree'
import { messagesErreur } from '@/features/validations/components/statuts'
import { nomMois } from '@/shared/utils/dates'

// « Éléments du mois »: what Rémunération types for a month, with the total of each item (typed
// items D26). The Direction RH reads it; a month that takes no change says why.
const auth = useAuthStore()
const toast = useToast()
const mois = ref<string | null>(null)
const choix = ref<{ value: string; label: string }[]>([])
const elements = ref<ElementsMois | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const texte = ref('')
const rubrique = ref<string | null>(null)

const capitale = (nom: string) => nom.charAt(0).toUpperCase() + nom.slice(1)

onMounted(async () => {
  try {
    const periodes = await fetchPeriodes()
    choix.value = periodes.map((p) => ({
      value: p.mois,
      label: `${capitale(nomMois(p.mois))} (${p.etat_libelle.toLowerCase()})`,
    }))
    mois.value = (periodes.find((p) => p.etat === 'en_cours') ?? periodes[0])?.mois ?? null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  if (!mois.value) loading.value = false
})

async function load() {
  const demande = mois.value
  if (!demande) return
  loading.value = true
  error.value = null
  try {
    const recu = await fetchElements(demande)
    if (mois.value === demande) elements.value = recu
  } catch (e) {
    if (mois.value !== demande) return
    elements.value = null
    error.value = messagesErreur(e).join(' ')
  } finally {
    if (mois.value === demande) loading.value = false
  }
}

watch(mois, () => {
  elements.value = null
  rubrique.value = null
  void load()
})

const modifiable = computed(
  () => auth.can('paie.saisir_elements') && elements.value?.blocage === '',
)
const filtres = computed(() =>
  (elements.value?.totaux ?? []).map((t) => ({ value: t.code, label: t.libelle })),
)
// The last entry of the filtered item may have been removed.
watch(filtres, (options) => {
  if (!options.some((o) => o.value === rubrique.value)) rubrique.value = null
})
const visibles = computed(() => {
  const mots = normalise(texte.value).split(/\s+/).filter(Boolean)
  return (elements.value?.saisies ?? []).filter((s) => {
    if (rubrique.value && s.rubrique_code !== rubrique.value) return false
    const contenu = normalise(`${s.matricule} ${s.agent_nom} ${s.motif}`)
    return mots.every((mot) => contenu.includes(mot))
  })
})

const dialogue = ref(false)
const corrigee = ref<SaisiePaie | null>(null)
function ouvrir(saisie: SaisiePaie | null) {
  corrigee.value = saisie
  dialogue.value = true
}
function enregistre(nombre: number) {
  toast.add({
    severity: 'success',
    summary: corrigee.value
      ? 'Saisie corrigée'
      : `${nombre} saisie${nombre > 1 ? 's' : ''} enregistrée${nombre > 1 ? 's' : ''}`,
    life: 4000,
  })
  void load()
}

const quotes = ref(false)
function reprises(summary: string) {
  toast.add({ severity: 'success', summary, life: 8000 })
  void load()
}

const aRetirer = ref<SaisiePaie | null>(null)
const refus = ref<string | null>(null)
const sending = ref(false)
function demander(saisie: SaisiePaie) {
  refus.value = null
  aRetirer.value = saisie
}
async function retirer() {
  if (!aRetirer.value || sending.value) return
  sending.value = true
  refus.value = null
  try {
    await retirerSaisie(aRetirer.value.id)
    aRetirer.value = null
    toast.add({ severity: 'success', summary: 'Saisie retirée', life: 4000 })
    void load()
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="elements-error">
    Les éléments du mois n'ont pas pu être chargés : {{ error }}
  </Message>
  <p v-if="!loading && !error && !choix.length" class="sy-muted empty" data-test="elements-vide">
    Aucun mois de paie n'est encore ouvert.
  </p>

  <template v-if="choix.length">
    <div class="toolbar" role="search" aria-label="Filtrer les éléments du mois">
      <label class="field">
        <span class="sy-muted">Mois</span>
        <Select
          v-model="mois"
          :options="choix"
          option-label="label"
          option-value="value"
          aria-label="Mois"
          data-test="elements-mois"
        />
      </label>
      <label class="field">
        <span class="sy-muted">Rubrique</span>
        <Select
          v-model="rubrique"
          :options="filtres"
          option-label="label"
          option-value="value"
          show-clear
          placeholder="Toutes"
          aria-label="Rubrique"
          data-test="elements-rubrique"
        />
      </label>
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Matricule, nom ou motif"
          aria-label="Rechercher une saisie"
          data-test="elements-search"
        />
      </IconField>
      <span v-if="modifiable" class="ajouter gestes">
        <Button
          label="Quotes-parts des soins"
          icon="pi pi-heart"
          severity="secondary"
          outlined
          data-test="elements-quotes"
          @click="quotes = true"
        />
        <Button
          label="Ajouter"
          icon="pi pi-plus"
          data-test="elements-ajouter"
          @click="ouvrir(null)"
        />
      </span>
    </div>

    <p class="sy-muted note">
      Les primes, les avances et les autres éléments saisis pour ce mois seulement. Ils sont validés
      avec la clôture du mois.
    </p>
    <Message
      v-if="elements?.blocage"
      severity="info"
      :closable="false"
      class="blocage"
      data-test="elements-blocage"
    >
      {{ elements.blocage }} Les saisies ne peuvent pas être modifiées.
    </Message>

    <dl v-if="elements?.totaux.length" class="totaux" data-test="elements-totaux">
      <div v-for="t in elements.totaux" :key="t.code">
        <dt class="sy-muted">{{ t.libelle }}</dt>
        <dd>
          <span class="sy-num" :data-test="`elements-total-${t.code}`"
            >{{ montant(t.montant) }} USD</span
          >
          <span class="sy-muted petit">
            · {{ t.saisies }} agent{{ t.saisies > 1 ? 's' : '' }}
          </span>
        </dd>
      </div>
    </dl>

    <DataTable
      :value="visibles"
      :loading="loading"
      data-key="id"
      paginator
      :rows="25"
      :always-show-paginator="false"
      class="elements"
      data-test="elements"
    >
      <template #empty>
        <p v-if="!loading && !error" class="sy-muted empty">
          {{
            elements?.saisies.length
              ? 'Aucune saisie ne correspond à ces filtres.'
              : 'Aucun élément saisi pour ce mois.'
          }}
        </p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <div>{{ data.agent_nom }}</div>
          <div class="sy-muted sy-num petit">{{ data.matricule }}</div>
        </template>
      </Column>
      <Column header="Rubrique">
        <template #body="{ data }">
          <div>{{ data.rubrique_libelle }}</div>
          <div class="sy-muted petit">{{ libelleDe(NATURES, data.nature) }}</div>
        </template>
      </Column>
      <Column header="Quantité" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{
            data.quantite === null ? '' : Number(data.quantite).toLocaleString('fr-FR')
          }}</span>
        </template>
      </Column>
      <Column header="Taux (USD)" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{
            data.taux_unitaire === null ? '' : montant(data.taux_unitaire)
          }}</span>
        </template>
      </Column>
      <Column header="Montant (USD)" class="droite">
        <template #body="{ data }">
          <strong class="sy-num">{{ montant(data.total) }}</strong>
        </template>
      </Column>
      <Column header="Motif">
        <template #body="{ data }">
          <span class="motif">{{ data.motif }}</span>
        </template>
      </Column>
      <Column v-if="modifiable" class="actions-col">
        <template #body="{ data }">
          <div class="boutons">
            <Button
              icon="pi pi-pencil"
              text
              size="small"
              :aria-label="`Corriger ${data.rubrique_libelle} de ${data.agent_nom}`"
              data-test="elements-corriger"
              @click="ouvrir(data)"
            />
            <Button
              icon="pi pi-trash"
              severity="danger"
              text
              size="small"
              :aria-label="`Retirer ${data.rubrique_libelle} de ${data.agent_nom}`"
              data-test="elements-retirer"
              @click="demander(data)"
            />
          </div>
        </template>
      </Column>
    </DataTable>
  </template>

  <SaisieDialog
    v-if="elements"
    v-model:visible="dialogue"
    :mois="elements.mois"
    :rubriques="elements.rubriques"
    :saisie="corrigee"
    @enregistre="enregistre"
  />

  <QuotesPartsDialog
    v-if="elements"
    v-model:visible="quotes"
    :mois="elements.mois"
    @fait="reprises"
  />

  <Dialog
    :visible="aRetirer !== null"
    modal
    header="Retirer la saisie"
    :draggable="false"
    :style="{ width: '30rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="retirer-dialog"
    @update:visible="aRetirer = null"
  >
    <Message v-if="refus" severity="error" :closable="false" data-test="retirer-refus">
      {{ refus }}
    </Message>
    <p v-if="aRetirer">
      Retirer « {{ aRetirer.rubrique_libelle }} » de <strong>{{ aRetirer.agent_nom }}</strong
      >, {{ montant(aRetirer.total) }} USD ? Le journal d'audit en garde la trace.
    </p>
    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="aRetirer = null" />
      <Button
        label="Retirer"
        icon="pi pi-trash"
        severity="danger"
        :loading="sending"
        data-test="retirer-confirmer"
        @click="retirer"
      />
    </template>
  </Dialog>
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
  font-size: 0.85rem;
}

.search {
  min-width: 16rem;
}

.ajouter {
  margin-left: auto;
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}

.blocage {
  margin-top: var(--sy-space-3);
}

.totaux {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3) var(--sy-space-5, 2rem);
  margin: var(--sy-space-4) 0;
}

.totaux dt {
  font-size: 0.85rem;
}

.totaux dd {
  margin: 0;
  font-weight: 600;
}

.totaux dd .petit {
  font-weight: 400;
}

.elements :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.elements :deep(.droite) {
  text-align: right;
  white-space: nowrap;
}

.elements :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.motif {
  overflow-wrap: anywhere;
}

.boutons {
  display: flex;
  justify-content: flex-end;
}

.petit {
  font-size: 0.8rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}

@media (max-width: 640px) {
  .field,
  .search {
    flex: 1 1 100%;
    min-width: 0;
  }
}

.gestes {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
}
</style>
