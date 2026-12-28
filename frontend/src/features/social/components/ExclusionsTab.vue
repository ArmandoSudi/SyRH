<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import ToggleSwitch from 'primevue/toggleswitch'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchExclusions, type Exclusion } from '@/features/social/api/exclusions'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

import ExclusionDialog from './ExclusionDialog.vue'
import FinExclusionDialog from './FinExclusionDialog.vue'

/** « Social › Exclusions »: who has no medical cover for a time (exclusions D1 to D6). */
const auth = useAuthStore()
const toast = useToast()
const TAILLE = 25
const exclusions = ref<Exclusion[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<string | null>(null)
const q = ref('')
const enCours = ref(false)
const page = ref(1)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const lue = await fetchExclusions({
      q: q.value.trim(),
      enCours: enCours.value,
      page: page.value,
    })
    if (call !== latest) return
    exclusions.value = lue.results
    total.value = lue.count
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
onMounted(charger)
let minuterie: ReturnType<typeof setTimeout> | undefined
onBeforeUnmount(() => clearTimeout(minuterie))
function filtrer(delai = 0) {
  clearTimeout(minuterie)
  page.value = 1
  minuterie = setTimeout(charger, delai)
}
function tourner(choisie: number) {
  page.value = choisie
  void charger()
}

const peutSaisir = computed(() => auth.can('social.add_exclusion'))
const formulaire = ref(false)
const fin = ref(false)
const choisie = ref<Exclusion | null>(null)
function finir(exclusion: Exclusion) {
  choisie.value = exclusion
  fin.value = true
}
function fait(texte: string) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  void charger()
}
const periode = (e: Exclusion) =>
  e.date_fin
    ? `Du ${formatDate(e.date_debut)} au ${formatDate(e.date_fin)}`
    : `Depuis le ${formatDate(e.date_debut)}, sans fin`
</script>

<template>
  <div class="toolbar" role="search" aria-label="Filtrer les exclusions">
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="q"
        placeholder="Matricule ou nom"
        aria-label="Rechercher une exclusion"
        data-test="exclusions-texte"
        @update:model-value="filtrer(300)"
      />
    </IconField>
    <label class="bascule">
      <ToggleSwitch
        v-model="enCours"
        data-test="exclusions-en-cours"
        @update:model-value="filtrer()"
      />
      En cours seulement
    </label>
    <Button
      v-if="peutSaisir"
      label="Nouvelle exclusion"
      icon="pi pi-plus"
      class="ajouter"
      data-test="exclusions-nouvelle"
      @click="formulaire = true"
    />
  </div>
  <p class="sy-muted note">
    Une personne exclue ne reçoit plus de bon de soins. L'exclusion compte une fois approuvée par la
    Direction RH.
  </p>
  <Message v-if="error" severity="error" :closable="false" data-test="exclusions-erreur">
    Les exclusions n'ont pas pu être chargées : {{ error }}
  </Message>
  <DataTable
    v-else
    :value="exclusions"
    :loading="loading"
    data-key="id"
    lazy
    size="small"
    :paginator="total > TAILLE"
    :rows="TAILLE"
    :total-records="total"
    :first="(page - 1) * TAILLE"
    class="liste"
    data-test="exclusions"
    @page="tourner($event.page + 1)"
  >
    <template #empty>
      <p v-if="!loading" class="sy-muted vide" data-test="exclusions-vide">
        {{ q.trim() || enCours ? 'Aucune exclusion ne correspond.' : 'Personne n’est exclu.' }}
      </p>
    </template>
    <Column header="Personne">
      <template #body="{ data }">
        <strong>{{ data.personne }}</strong>
        <span class="bloc sy-muted">Agent : {{ data.agent_nom }}, {{ data.matricule }}</span>
      </template>
    </Column>
    <Column header="Période">
      <template #body="{ data }">{{ periode(data) }}</template>
    </Column>
    <Column header="Motif">
      <template #body="{ data }">
        <span class="motif">{{ data.motif }}</span>
        <span v-if="data.statut === 'rejetee' && data.rejet" class="bloc erreur">
          Rejet : « {{ data.rejet }} »
        </span>
      </template>
    </Column>
    <Column header="Statut">
      <template #body="{ data }">
        <Tag
          :value="data.en_cours ? 'En cours' : data.statut_libelle"
          :severity="data.en_cours ? 'warn' : statutOperationSeverity(data.statut)"
          data-test="exclusion-statut"
        />
      </template>
    </Column>
    <Column v-if="peutSaisir">
      <template #header><span class="sr">Actions</span></template>
      <template #body="{ data }">
        <Button
          v-if="data.statut === 'validee'"
          label="Mettre fin"
          size="small"
          severity="secondary"
          outlined
          class="finir"
          :aria-label="`Mettre fin à l'exclusion : ${data.personne}`"
          data-test="exclusion-finir"
          @click="finir(data)"
        />
      </template>
    </Column>
  </DataTable>
  <template v-if="peutSaisir">
    <ExclusionDialog v-model:visible="formulaire" @fait="fait('Exclusion soumise.')" />
    <FinExclusionDialog
      v-model:visible="fin"
      :exclusion="choisie"
      @fait="fait('Fin de l’exclusion enregistrée.')"
    />
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.bascule {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
}

.note {
  margin: 0 0 var(--sy-space-3);
  font-size: 0.85rem;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.motif {
  display: block;
  min-width: 12rem;
  overflow-wrap: break-word;
}

.finir {
  white-space: nowrap;
}

.erreur {
  color: var(--sy-danger);
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
