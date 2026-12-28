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
import { fetchComptes, type AgentCompte, type ComptesAgents } from '@/features/paie/api/comptes'
import CompteDialog from '@/features/paie/components/CompteDialog.vue'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

// « Comptes bancaires »: where each agent is paid (bank transfer D1 to D5).
const auth = useAuthStore()
const toast = useToast()

const donnees = ref<ComptesAgents | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const recherche = ref('')
const filtre = ref<string | null>(null)
const ouvert = ref<AgentCompte | null>(null)

const peutSaisir = computed(() => auth.can('agents.add_comptebancaire'))

async function load() {
  loading.value = true
  error.value = null
  try {
    donnees.value = await fetchComptes()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
onMounted(load)

const FILTRES: Record<string, { libelle: string; garde: (a: AgentCompte) => boolean }> = {
  sans: { libelle: 'Sans compte validé', garde: (a) => !a.compte },
  attente: {
    libelle: 'En attente de validation',
    garde: (a) => Boolean(a.saisie && a.saisie.statut !== 'rejetee'),
  },
  rejete: { libelle: 'À corriger', garde: (a) => a.saisie?.statut === 'rejetee' },
}
const agents = computed(() => donnees.value?.agents ?? [])
const options = computed(() =>
  Object.entries(FILTRES).map(([value, f]) => ({
    value,
    label: `${f.libelle} (${agents.value.filter(f.garde).length})`,
  })),
)
const sansCompte = computed(() => agents.value.filter((a) => !a.sorti && !a.compte).length)

const plat = (texte: string) =>
  texte
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
const visibles = computed(() => {
  const mots = plat(recherche.value).split(/\s+/).filter(Boolean)
  return agents.value.filter((a) => {
    if (filtre.value && !FILTRES[filtre.value]!.garde(a)) return false
    const texte = plat(
      [a.matricule, a.agent_nom, a.compte?.numero, a.compte?.banque_code, a.saisie?.numero]
        .filter(Boolean)
        .join(' '),
    )
    return mots.every((mot) => texte.includes(mot))
  })
})

function fait(texte: string) {
  toast.add({ severity: 'success', summary: texte, detail: ouvert.value?.agent_nom, life: 4000 })
  ouvert.value = null
  void load()
}
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="comptes-error">
    Les comptes bancaires n'ont pas pu être chargés : {{ error }}
  </Message>

  <template v-if="donnees">
    <div class="toolbar" role="search" aria-label="Filtrer les agents">
      <label class="field">
        <span class="sy-muted">Agent ou numéro de compte</span>
        <InputText
          v-model="recherche"
          aria-label="Agent ou numéro de compte"
          class="recherche"
          data-test="comptes-recherche"
        />
      </label>
      <label class="field">
        <span class="sy-muted">Compte</span>
        <Select
          v-model="filtre"
          :options="options"
          option-label="label"
          option-value="value"
          placeholder="Tous"
          aria-label="Compte"
          show-clear
          class="filtre"
          data-test="comptes-filtre"
        />
      </label>
    </div>
    <Message
      v-if="sansCompte"
      severity="warn"
      :closable="false"
      class="message"
      data-test="comptes-sans"
    >
      {{ sansCompte }} {{ sansCompte > 1 ? "agents n'ont" : "agent n'a" }} pas de compte validé :
      {{ sansCompte > 1 ? 'leur' : 'sa' }} paie ne peut pas être virée.
    </Message>

    <DataTable
      :value="visibles"
      :loading="loading"
      data-key="agent"
      paginator
      :rows="25"
      :always-show-paginator="false"
      class="table"
      data-test="comptes"
    >
      <template #empty>
        <p class="sy-muted empty">Aucun agent ne correspond à ces filtres.</p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <RouterLink :to="{ name: 'agents-fiche', params: { id: data.agent } }">
            {{ data.agent_nom }}
          </RouterLink>
          <div class="sy-muted petit">
            <span class="sy-num">{{ data.matricule }}</span
            ><template v-if="data.unite_nom">, {{ data.unite_nom }}</template
            ><template v-if="data.sorti">, sorti</template>
          </div>
        </template>
      </Column>
      <Column header="Compte en vigueur">
        <template #body="{ data }">
          <div v-if="data.compte" data-test="compte-actuel">
            <strong>{{ data.compte.banque_code }}</strong>
            <span class="sy-num numero">{{ data.compte.numero }}</span>
            <div class="sy-muted petit">depuis le {{ formatDate(data.compte.date_effet) }}</div>
          </div>
          <span v-else class="sy-muted">Aucun</span>
        </template>
      </Column>
      <Column header="Nouveau compte">
        <template #body="{ data }">
          <div v-if="data.a_venir" data-test="compte-a-venir">
            <strong>{{ data.a_venir.banque_code }}</strong>
            <span class="sy-num numero">{{ data.a_venir.numero }}</span>
            <div class="sy-muted petit">
              validé, à partir du {{ formatDate(data.a_venir.date_effet) }}
            </div>
          </div>
          <div v-if="data.saisie" data-test="compte-saisie">
            <strong>{{ data.saisie.banque_code }}</strong>
            <span class="sy-num numero">{{ data.saisie.numero }}</span>
            <Tag
              :value="data.saisie.statut_libelle"
              :severity="statutOperationSeverity(data.saisie.statut)"
            />
            <div class="sy-muted petit">
              à partir du {{ formatDate(data.saisie.date_effet)
              }}<template v-if="data.saisie.auteur">, par {{ data.saisie.auteur }}</template>
            </div>
            <div v-if="data.saisie.motif" class="petit motif">« {{ data.saisie.motif }} »</div>
          </div>
          <span v-if="!data.saisie && !data.a_venir" class="sy-muted">—</span>
        </template>
      </Column>
      <Column v-if="peutSaisir" class="actions-col">
        <template #body="{ data }">
          <Button
            v-if="!data.saisie || data.saisie.statut === 'rejetee'"
            :label="data.saisie ? 'Corriger' : data.compte ? 'Changer' : 'Enregistrer'"
            :icon="data.saisie || data.compte ? 'pi pi-pencil' : 'pi pi-plus'"
            size="small"
            severity="secondary"
            outlined
            :aria-label="`${data.saisie ? 'Corriger' : data.compte ? 'Changer' : 'Enregistrer'} le compte de ${data.agent_nom}`"
            data-test="compte-ouvrir"
            @click="ouvert = data"
          />
        </template>
      </Column>
    </DataTable>
  </template>
  <p v-else-if="loading" class="sy-muted empty">Chargement des comptes…</p>

  <CompteDialog
    :agent="ouvert"
    :banques="donnees?.banques ?? []"
    @close="ouvert = null"
    @fait="fait"
  />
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

.recherche {
  width: 17rem;
  max-width: 100%;
}

.filtre {
  width: 17rem;
  max-width: 100%;
}

.message {
  margin-top: var(--sy-space-3);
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

.table :deep(.actions-col) {
  width: 1%;
  white-space: nowrap;
  text-align: right;
}

.numero {
  margin: 0 var(--sy-space-2);
  white-space: nowrap;
}

.petit {
  font-size: 0.8rem;
}

.motif {
  max-width: 24rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
