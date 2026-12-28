<script setup lang="ts">
import { watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// Asks before what cannot be undone from the screen; the slot says what follows.
const props = defineProps<{
  titre: string
  action: string
  faire: () => Promise<unknown>
  /** Nothing is lost: an ordinary button, not a red one. */
  ordinaire?: boolean
}>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => ouvert && effacer())

async function confirmer() {
  if (!(await envoyer(props.faire))) return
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
    data-test="confirmer-dialog"
  >
    <div class="form">
      <Message v-if="general || Object.keys(errors).length" severity="error" :closable="false">
        {{ [general, ...Object.values(errors).flat()].filter(Boolean).join(' ') }}
      </Message>
      <p><slot /></p>
      <div class="actions">
        <Button label="Ne rien changer" severity="secondary" text @click="visible = false" />
        <Button
          :label="action"
          :severity="ordinaire ? undefined : 'danger'"
          :loading="sending"
          data-test="confirmer"
          @click="confirmer"
        />
      </div>
    </div>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
