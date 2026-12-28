<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { useEnvoi } from './useEnvoi'

/** Asks for the reason of what cannot be undone; the slot says what follows. */
const props = defineProps<{
  titre: string
  action: string
  faire: (motif: string) => Promise<unknown>
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

const motif = ref('')
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  motif.value = ''
})
async function confirmer() {
  if (!(await envoyer(() => props.faire(motif.value.trim())))) return
  visible.value = false
  emit('fait')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :draggable="false"
    :style="{ width: '32rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="motif-dialog"
  >
    <form class="form" novalidate @submit.prevent="confirmer">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <p><slot /></p>
      <div class="champ">
        <label for="motif-texte">Motif</label>
        <Textarea
          id="motif-texte"
          v-model="motif"
          rows="2"
          maxlength="255"
          :invalid="Boolean(errors.motif)"
          data-test="motif-texte"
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
          :label="action"
          severity="danger"
          type="submit"
          :loading="sending"
          data-test="motif-confirmer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="./form.css"></style>
