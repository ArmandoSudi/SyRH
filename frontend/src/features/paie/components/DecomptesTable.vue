<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { montant } from '@/features/paie/api/calcul'
import {
  fetchDecomptes,
  type Decomptes,
  type EtatDecompte,
  type Sortant,
} from '@/features/paie/api/decomptes'
import DecompteDetailDialog from '@/features/paie/components/DecompteDetailDialog.vue'
import DecompteDialog from '@/features/paie/components/DecompteDialog.vue'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate, nomMois } from '@/shared/utils/dates'

// « Décomptes finals »: the agents who left and what settles them (final settlement D16).
const auth = useAuthStore()
const toast = useToast()

const donnees = ref<Decomptes | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const recherche = ref('')
const filtre = ref<EtatDecompte | null>(null)
const saisi = ref<Sortant | null>(null)
const vu = ref<Sortant | null>(null)

const peutSaisir = computed(() => auth.can('paie.saisir_decomptes'))

async function load() {
  loading.value = true
  error.value = null
  try {
    donnees.value = await fetchDecomptes()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
onMounted(load)

const lignes = computed(() => donnees.value?.lignes ?? [])
const options = computed(() =>
  (donnees.value?.etats ?? [])
    .map((e) => ({ ...e, nombre: lignes.value.filter((l) => l.etat === e.code).length }))
    .filter((e) => e.nombre)
    .map((e) => ({ value: e.code, label: `${e.libelle} (${e.nombre})` })),
)
const aPreparer = computed(() => lignes.value.filter((l) => l.etat === 'a_preparer').length)

const plat = (texte: string) =>
  texte
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
const visibles = computed(() => {
  const mots = plat(recherche.value).split(/\s+/).filter(Boolean)
  return lignes.value.filter((l) => {
    // The exits from before the first pay of SyRH show only when asked for.
    if (filtre.value ? l.etat !== filtre.value : l.etat === 'ancienne' && !mots.length) return false
    const texte = plat(`${l.matricule} ${l.agent_nom} ${l.sortie.motif}`)
    return mots.every((mot) => texte.includes(mot))
  })
})

const SEVERITES: Record<EtatDecompte, string> = {
  a_preparer: 'warn',
  attente: 'info',
  rejete: 'danger',
  a_payer: 'info',
  paye: 'success',
  annule: 'secondary',
  ancienne: 'secondary',
}
/** Another one, once every one of the agent is paid (D6). */
const complement = (l: Sortant) =>
  l.etat === 'paye' &&
  lignes.value.every((a) => a.agent !== l.agent || ['paye', 'annule'].includes(a.etat)) &&
  lignes.value.find((a) => a.agent === l.agent && a.etat === 'paye') === l

function fait(texte: string) {
  toast.add({ severity: 'success', summary: texte, life: 4000 })
  saisi.value = null
  vu.value = null
  void load()
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="decomptes-error">
    Les décomptes finals n'ont pas pu être chargés : {{ error }}
  </Message>

  <template v-if="donnees">
    <div class="toolbar" role="search" aria-label="Filtrer les décomptes finals">
      <label class="field">
        <span class="sy-muted">Agent ou motif de sortie</span>
        <InputText
          v-model="recherche"
          aria-label="Agent ou motif de sortie"
          class="recherche"
          data-test="decomptes-recherche"
        />
      </label>
      <label class="field">
        <span class="sy-muted">État</span>
        <Select
          v-model="filtre"
          :options="options"
          option-label="label"
          option-value="value"
          placeholder="Tous"
          aria-label="État"
          show-clear
          class="filtre"
          data-test="decomptes-filtre"
        />
      </label>
    </div>
    <p v-if="aPreparer" class="resume" data-test="decomptes-a-preparer">
      {{ aPreparer }} agent{{ aPreparer > 1 ? 's partis attendent' : ' parti attend' }} un décompte
      final.
    </p>

    <DataTable
      :value="visibles"
      :loading="loading"
      paginator
      :rows="25"
      :always-show-paginator="false"
      class="table"
      data-test="decomptes"
    >
      <template #empty>
        <p class="sy-muted empty">
          {{
            lignes.some((l) => l.etat !== 'ancienne')
              ? 'Aucun décompte ne correspond à ces filtres.'
              : "Aucun agent n'a quitté le service depuis la première paie."
          }}
        </p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent } }">
            {{ data.agent_nom }}
          </RouterLink>
          <div class="sy-muted petit sy-num">{{ data.matricule }}</div>
        </template>
      </Column>
      <Column header="Sortie">
        <template #body="{ data }">
          {{ formatDate(data.sortie.date) }}
          <div class="sy-muted petit">{{ data.sortie.motif }}</div>
        </template>
      </Column>
      <Column header="Congé" class="droite">
        <template #body="{ data }">
          <span v-if="data.decompte" class="sy-num">
            {{ data.decompte.jours_conge.toLocaleString('fr-FR') }} j
          </span>
          <span v-else class="sy-muted">—</span>
        </template>
      </Column>
      <Column header="Reste de ses prêts (USD)" class="droite">
        <template #body="{ data }">
          <span v-if="Number(data.prets_reste)" class="sy-num">{{
            montant(data.prets_reste)
          }}</span>
          <span v-else class="sy-muted">—</span>
        </template>
      </Column>
      <Column header="Net à payer (USD)" class="droite">
        <template #body="{ data }">
          <template v-if="data.net !== null">
            <strong class="sy-num">{{ montant(data.net) }}</strong>
            <div v-if="Number(data.reste_du)" class="petit" data-test="decompte-reste-du">
              doit encore <span class="sy-num">{{ montant(data.reste_du) }}</span>
            </div>
          </template>
          <span v-else class="sy-muted">—</span>
        </template>
      </Column>
      <Column header="État">
        <template #body="{ data }">
          <Tag :value="data.etat_libelle" :severity="SEVERITES[data.etat as EtatDecompte]" />
          <div v-if="data.mois" class="sy-muted petit">
            {{ nomMois(data.mois)
            }}<template v-if="data.provisoire"> (clôture en validation)</template>
          </div>
          <div v-if="data.decompte?.motif_rejet" class="petit motif">
            « {{ data.decompte.motif_rejet }} »
          </div>
        </template>
      </Column>
      <Column class="actions-col">
        <template #body="{ data }">
          <Button
            v-if="data.decompte && data.etat !== 'rejete'"
            label="Voir"
            icon="pi pi-angle-right"
            icon-pos="right"
            text
            size="small"
            :aria-label="`Voir le décompte de ${data.agent_nom}`"
            data-test="decompte-voir"
            @click="vu = data"
          />
          <Button
            v-if="peutSaisir && complement(data)"
            label="Compléter"
            icon="pi pi-plus"
            text
            size="small"
            :aria-label="`Préparer un autre décompte pour ${data.agent_nom}`"
            data-test="decompte-completer"
            @click="saisi = data"
          />
          <Button
            v-if="peutSaisir && (!data.decompte || data.etat === 'rejete')"
            :label="data.decompte ? 'Corriger' : 'Préparer'"
            icon="pi pi-pencil"
            size="small"
            severity="secondary"
            outlined
            :aria-label="`${data.decompte ? 'Corriger' : 'Préparer'} le décompte de ${data.agent_nom}`"
            data-test="decompte-preparer"
            @click="saisi = data"
          />
        </template>
      </Column>
    </DataTable>

    <DecompteDialog
      :sortant="saisi"
      :rubriques="donnees.rubriques"
      @close="saisi = null"
      @fait="fait"
    />
    <DecompteDetailDialog
      :sortant="vu"
      :severite="vu ? SEVERITES[vu.etat] : ''"
      :peut-saisir="peutSaisir"
      @close="vu = null"
      @fait="fait"
    />
  </template>
  <p v-else-if="loading" class="sy-muted empty">Chargement des décomptes finals…</p>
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

.recherche,
.filtre {
  width: 16rem;
  max-width: 100%;
}

.resume {
  margin: var(--sy-space-3) 0 0;
}

.table {
  margin-top: var(--sy-space-4);
}

.table :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.table :deep(.p-datatable-tbody > tr > td) {
  vertical-align: top;
}

.table :deep(.droite) {
  text-align: right;
}

.table :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.table :deep(.actions-col) {
  width: 1%;
  white-space: nowrap;
  text-align: right;
}

.petit {
  font-size: 0.8rem;
}

.motif {
  max-width: 22rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
