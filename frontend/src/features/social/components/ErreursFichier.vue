<script setup lang="ts">
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'

import type { ErreursFichier } from './useFichier'

// What to correct in an imported file, by row and column (tariff grid D13, invoice entry D6).
defineProps<{ erreurs: ErreursFichier; nom: string }>()
</script>

<template>
  <Message severity="error" :closable="false" :data-test="`${nom}-erreurs-titre`">
    {{ erreurs.nombre }} erreur{{ erreurs.nombre > 1 ? 's' : '' }} à corriger dans le fichier : rien
    n'a été enregistré.
    <template v-if="erreurs.nombre > erreurs.erreurs.length">
      Les {{ erreurs.erreurs.length }} premières sont affichées.
    </template>
  </Message>
  <DataTable
    :value="erreurs.erreurs"
    size="small"
    scrollable
    scroll-height="18rem"
    :data-test="`${nom}-erreurs`"
  >
    <Column field="ligne" header="Ligne" class="sy-num" />
    <Column field="colonne" header="Colonne" />
    <Column field="message" header="Erreur" />
  </DataTable>
</template>
