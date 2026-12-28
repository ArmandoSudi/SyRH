<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { montant } from '@/features/paie/api/calcul'
import { fetchActes, retirerActe, type Acte, type GrilleDetail } from '@/features/social/api/tarifs'
import { messagesErreur } from '@/features/validations/components/statuts'

import ActeDialog from './ActeDialog.vue'
import ConfirmerDialog from './ConfirmerDialog.vue'

// The acts of a version, by page, filtered by the server (tariff grid D20, D21).
const props = defineProps<{ grille: GrilleDetail; peutAjouter: boolean; peutCorriger: boolean }>()
/** The version's own count and categories change with its acts. */
const emit = defineEmits<{ change: [texte: string] }>()

const TAILLE = 50
const actes = ref<Acte[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const filtres = reactive({ q: '', categorie: null as string | null, page: 1 })
const filtre = computed(() => Boolean(filtres.q.trim() || filtres.categorie))
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const page = await fetchActes(props.grille.id, { ...filtres, q: filtres.q.trim() })
    if (call !== latest) return
    actes.value = page.results
    total.value = page.count
  } catch (e) {
    if (call !== latest) return
    error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}

let minuterie: ReturnType<typeof setTimeout> | undefined
onBeforeUnmount(() => clearTimeout(minuterie))
function filtrer(delai = 0) {
  clearTimeout(minuterie)
  filtres.page = 1
  minuterie = setTimeout(charger, delai)
}
function effacer() {
  Object.assign(filtres, { q: '', categorie: null })
  filtrer()
}
function tourner(page: number) {
  filtres.page = page
  void charger()
}
watch(
  () => props.grille.id,
  () => {
    Object.assign(filtres, { q: '', categorie: null, page: 1 })
    void charger()
  },
  { immediate: true },
)

const formulaire = ref(false)
const aCorriger = ref<Acte | null>(null)
function saisir(acte: Acte | null) {
  aCorriger.value = acte
  formulaire.value = true
}
const confirmation = ref(false)
const aRetirer = ref<Acte | null>(null)
function demander(acte: Acte) {
  aRetirer.value = acte
  confirmation.value = true
}

async function fait(texte: string) {
  emit('change', texte)
  // The last act of the last page withdrawn: that page no longer exists.
  if (texte === RETIRE && actes.value.length === 1 && filtres.page > 1) filtres.page -= 1
  await charger()
}
const RETIRE = 'Acte retiré.'
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les actes">
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="filtres.q"
        placeholder="Code ou libellé"
        aria-label="Rechercher un acte"
        data-test="actes-texte"
        @update:model-value="filtrer(300)"
      />
    </IconField>
    <Select
      v-model="filtres.categorie"
      :options="grille.categories"
      placeholder="Catégorie"
      aria-label="Catégorie"
      show-clear
      class="filtre"
      data-test="actes-categorie"
      @update:model-value="filtrer()"
    />
    <Button
      v-if="filtre"
      label="Effacer les filtres"
      icon="pi pi-filter-slash"
      severity="secondary"
      text
      data-test="actes-effacer"
      @click="effacer"
    />
    <Button
      v-if="peutAjouter"
      label="Ajouter un acte"
      icon="pi pi-plus"
      severity="secondary"
      outlined
      class="ajouter"
      data-test="actes-ajouter"
      @click="saisir(null)"
    />
  </div>

  <Message v-if="error" severity="error" :closable="false" data-test="actes-erreur">
    Les actes n'ont pas pu être chargés : {{ error }}
  </Message>
  <DataTable
    v-else
    :value="actes"
    :loading="loading"
    data-key="id"
    lazy
    size="small"
    :paginator="total > TAILLE"
    :rows="TAILLE"
    :total-records="total"
    :first="(filtres.page - 1) * TAILLE"
    class="liste"
    data-test="actes"
    @page="tourner($event.page + 1)"
  >
    <template #empty>
      <p v-if="!loading" class="sy-muted vide" data-test="actes-vide">
        {{ filtre ? 'Aucun acte ne correspond à ces filtres.' : 'Aucun acte dans cette version.' }}
      </p>
    </template>
    <Column field="code" header="Code" class="code" />
    <Column field="libelle" header="Libellé" />
    <Column field="categorie" header="Catégorie">
      <template #body="{ data }">{{ data.categorie || '—' }}</template>
    </Column>
    <Column header="Prix unitaire" class="prix">
      <template #body="{ data }">{{ montant(data.prix) }} {{ data.devise }}</template>
    </Column>
    <Column v-if="peutCorriger" class="boutons">
      <template #header><span class="sr">Actions</span></template>
      <template #body="{ data }">
        <Button
          icon="pi pi-pencil"
          severity="secondary"
          text
          rounded
          :aria-label="`Corriger l'acte ${data.code}`"
          data-test="acte-corriger"
          @click="saisir(data)"
        />
        <Button
          icon="pi pi-trash"
          severity="secondary"
          text
          rounded
          :aria-label="`Retirer l'acte ${data.code}`"
          data-test="acte-retirer"
          @click="demander(data)"
        />
      </template>
    </Column>
  </DataTable>

  <ActeDialog v-model:visible="formulaire" :grille="grille" :acte="aCorriger" @fait="fait" />
  <ConfirmerDialog
    v-model:visible="confirmation"
    titre="Retirer cet acte ?"
    action="Retirer l'acte"
    :faire="() => retirerActe(aRetirer!.id)"
    @fait="fait(RETIRE)"
  >
    « {{ aRetirer?.code }} — {{ aRetirer?.libelle }} » n'aura plus de prix dans cette version.
  </ConfirmerDialog>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.liste :deep(.code),
.liste :deep(.prix),
.liste :deep(.boutons) {
  white-space: nowrap;
}

.liste :deep(.prix) {
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.liste :deep(.prix .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
