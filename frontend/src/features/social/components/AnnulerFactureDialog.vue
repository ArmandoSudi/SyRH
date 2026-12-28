<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import { annulerFacture, type Facture } from '@/features/social/api/factures'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// An invoice received by mistake, or twice (invoice entry D7).
const props = defineProps<{ facture: Facture }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const motif = ref('')
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  motif.value = ''
})
async function annuler() {
  if (!(await envoyer(() => annulerFacture(props.facture.id, motif.value.trim())))) return
  visible.value = false
  emit('fait', 'Facture annulée.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Annuler cette facture ?"
    :draggable="false"
    :style="{ width: '32rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="annuler-dialog"
  >
    <form class="form" novalidate @submit.prevent="annuler">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <p>
        L'annulation est définitive. La facture reste consultable, et son numéro peut resservir pour
        une nouvelle.
      </p>
      <div class="champ">
        <label for="annuler-motif">Motif</label>
        <InputText
          id="annuler-motif"
          v-model="motif"
          maxlength="255"
          autofocus
          :invalid="Boolean(errors.motif)"
          data-test="annuler-motif"
        />
        <small v-for="m in errors.motif" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="actions">
        <Button
          label="Ne rien changer"
          severity="secondary"
          text
          type="button"
          @click="visible = false"
        />
        <Button
          label="Annuler la facture"
          severity="danger"
          type="submit"
          :loading="sending"
          data-test="annuler-valider"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
