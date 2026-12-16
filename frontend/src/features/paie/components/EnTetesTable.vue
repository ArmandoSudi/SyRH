<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchEnTetes, type EnTete } from '@/features/paie/api/bulletins'
import EnTeteDialog from '@/features/paie/components/EnTeteDialog.vue'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

// What heads the payslips, version after version (payslip D16 to D19). Rémunération and its chef add
// and correct; a version that a closed month prints is locked, and says why.
const auth = useAuthStore()
const toast = useToast()
const peutAjouter = computed(() => auth.can('paie.add_entetebulletin'))
const peutCorriger = computed(() => auth.can('paie.change_entetebulletin'))

const versions = ref<EnTete[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const dialogue = ref(false)
const corrigee = ref<EnTete | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    versions.value = await fetchEnTetes()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}

function ouvrir(version: EnTete | null) {
  corrigee.value = version
  dialogue.value = true
}

async function enregistre() {
  toast.add({ severity: 'success', summary: 'En-tête enregistré.', life: 3000 })
  await load()
}

onMounted(load)
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="en-tetes-error">
    Les en-têtes n'ont pas pu être chargés : {{ error }}
  </Message>

  <div class="barre">
    <p class="sy-muted note">
      L'adresse et le logo en haut des bulletins de paie. Un mois prend l'en-tête en vigueur son
      dernier jour. Une fois le mois clôturé, son en-tête ne change plus.
    </p>
    <Button
      v-if="peutAjouter"
      label="Nouvel en-tête"
      icon="pi pi-plus"
      class="ajouter"
      data-test="en-tete-ajouter"
      @click="ouvrir(null)"
    />
  </div>

  <DataTable
    :value="versions"
    :loading="loading"
    data-key="id"
    class="en-tetes"
    data-test="en-tetes"
  >
    <template #empty>
      <p v-if="!loading && !error" class="sy-muted empty" data-test="en-tetes-vide">
        Aucun en-tête : les bulletins portent le logo de l'ARPTC, sans adresse.
      </p>
    </template>
    <Column header="Date d'effet">
      <template #body="{ data }">
        <span class="sy-num">{{ formatDate(data.date_effet) }}</span>
      </template>
    </Column>
    <Column header="Adresse">
      <template #body="{ data }">
        <span class="adresse" data-test="en-tete-adresse">{{ data.adresse }}</span>
      </template>
    </Column>
    <Column header="Logo">
      <template #body="{ data }">{{ data.logo ? 'Autre logo' : "Logo de l'ARPTC" }}</template>
    </Column>
    <Column v-if="peutCorriger" class="actions-col">
      <template #body="{ data }">
        <span v-if="data.correction_refusee" class="sy-muted verrou" data-test="en-tete-verrou">
          <i class="pi pi-lock" aria-hidden="true" /> {{ data.correction_refusee }}
        </span>
        <Button
          v-else
          icon="pi pi-pencil"
          text
          severity="secondary"
          :aria-label="`Corriger l'en-tête du ${formatDate(data.date_effet)}`"
          data-test="en-tete-corriger"
          @click="ouvrir(data)"
        />
      </template>
    </Column>
  </DataTable>

  <EnTeteDialog
    v-model:visible="dialogue"
    :version="corrigee"
    :depart="versions[0] ?? null"
    @enregistre="enregistre"
  />
</template>

<style scoped>
.barre {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--sy-space-4);
  margin-bottom: var(--sy-space-4);
}

.note {
  margin: 0;
  max-width: 44rem;
  font-size: 0.85rem;
}

.ajouter {
  flex-shrink: 0;
}

.en-tetes :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

.adresse {
  white-space: pre-line;
}

.verrou {
  display: inline-block;
  max-width: 24rem;
  font-size: 0.85rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
