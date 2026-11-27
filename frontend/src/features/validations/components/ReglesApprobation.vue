<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  changerRegle,
  listRegles,
  type RegleApprobation,
} from '@/features/validations/api/validations'
import { messagesErreur } from '@/features/validations/components/statuts'

/**
 * Which kinds of operation also need the Direction RH's approval (validation workflow
 * D9, Q20). Everyone reads; the Direction RH changes them. A change applies to the
 * operations submitted afterwards.
 */
const auth = useAuthStore()
const toast = useToast()

const regles = ref<RegleApprobation[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const enCours = ref<number | null>(null)

const peutModifier = computed(() => auth.can('validations.change_regleapprobation'))

async function load() {
  loading.value = true
  error.value = null
  try {
    regles.value = await listRegles()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}

onMounted(load)

async function changer(regle: RegleApprobation, approbation: boolean) {
  enCours.value = regle.id
  try {
    const row = await changerRegle(regle.id, approbation)
    regles.value = regles.value.map((r) => (r.id === row.id ? row : r))
    toast.add({
      severity: 'success',
      summary: 'Règle enregistrée.',
      detail: `${row.type_libelle} : ${approbation ? 'approbation requise' : 'sans approbation'}`,
      life: 4000,
    })
  } catch (e) {
    toast.add({
      severity: 'error',
      summary: "La règle n'a pas pu être enregistrée",
      detail: messagesErreur(e).join(' '),
      life: 8000,
    })
  } finally {
    enCours.value = null
  }
}
</script>

<template>
  <p class="sy-muted intro">
    Chaque saisie est validée par le supérieur hiérarchique de son auteur. Les types cochés doivent
    en plus être approuvés par le directeur pour la Direction RH. Un changement vaut pour les
    saisies soumises ensuite.
  </p>

  <Message v-if="error" severity="error" :closable="false" data-test="regles-error">
    Les règles n'ont pas pu être chargées : {{ error }}
  </Message>

  <DataTable :value="regles" :loading="loading" data-key="id" data-test="regles">
    <Column header="Type d'opération" field="type_libelle" />
    <Column header="Approbation par la Direction RH">
      <template #body="{ data }">
        <ToggleSwitch
          :model-value="data.approbation_direction_rh"
          :disabled="!peutModifier || enCours === data.id"
          :aria-label="`Approbation par la Direction RH : ${data.type_libelle}`"
          data-test="regle-approbation"
          @update:model-value="(v: boolean) => changer(data, v)"
        />
      </template>
    </Column>
  </DataTable>
</template>

<style scoped>
.intro {
  margin: 0 0 var(--sy-space-4);
  max-width: 48rem;
}
</style>
