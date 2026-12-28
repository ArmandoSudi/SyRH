<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import {
  fetchLignesExcel,
  fetchModeleFacture,
  importerLignes,
  type Facture,
} from '@/features/social/api/factures'
import { telecharger } from '@/shared/utils/http'

import ChoixFichier from './ChoixFichier.vue'
import ErreursFichier from './ErreursFichier.vue'
import { useEnvoi } from '@/shared/forms/useEnvoi'
import { useFichier } from './useFichier'

// The lines of an invoice from a file, in place of those already there (invoice entry D6).
const props = defineProps<{ facture: Facture }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const fichier = ref<File | null>(null)
const { errors, general, sending, effacer, envoyer } = useEnvoi()
const { erreurs, envoyerFichier } = useFichier(envoyer)
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  erreurs.value = fichier.value = null
})

async function importer() {
  let nombre = 0
  const fait = await envoyerFichier(async () => {
    nombre = (await importerLignes(props.facture.id, fichier.value!)).nombre
  })
  if (!fait) return
  visible.value = false
  emit('fait', `${nombre} ligne${nombre > 1 ? 's importées' : ' importée'}.`)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Importer les lignes"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '760px': '94vw' }"
    data-test="importer-dialog"
  >
    <form class="form" novalidate @submit.prevent="importer">
      <Message
        v-if="facture.nombre"
        severity="warn"
        :closable="false"
        data-test="importer-remplace"
      >
        Les lignes du fichier remplaceront
        {{ facture.nombre > 1 ? `les ${facture.nombre} lignes` : 'la ligne' }} de cette facture.
      </Message>
      <Button
        :label="facture.nombre ? 'Fichier des lignes actuelles' : 'Modèle vide'"
        icon="pi pi-download"
        severity="secondary"
        outlined
        size="small"
        type="button"
        class="modele"
        data-test="importer-modele"
        @click="
          envoyer(async () =>
            telecharger(
              await (facture.nombre
                ? fetchLignesExcel(facture.id)
                : fetchModeleFacture(facture.prestataire)),
            ),
          )
        "
      />
      <ChoixFichier
        v-model="fichier"
        libelle="Lignes de la facture"
        nom="importer"
        :disabled="sending"
      />
      <Message
        v-if="general || errors.fichier"
        severity="error"
        :closable="false"
        data-test="importer-refus"
      >
        {{ [general, ...(errors.fichier ?? [])].filter(Boolean).join(' ') }}
      </Message>
      <ErreursFichier v-if="erreurs" :erreurs="erreurs" nom="importer" />
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Importer"
          type="submit"
          :disabled="!fichier"
          :loading="sending"
          data-test="importer-valider"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.modele {
  align-self: flex-start;
}
</style>
