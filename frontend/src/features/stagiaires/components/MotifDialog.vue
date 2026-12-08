<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Textarea from 'primevue/textarea'

import type { Stagiaire } from '@/features/stagiaires/api/stagiaires'
import { messagesErreur } from '@/features/validations/components/statuts'

/** A refusal or withdrawal that asks for its reason: cancelling an internship (interns D7) and
 * withdrawing a document (D11). */
const props = defineProps<{
  titre: string
  texte: string
  action: string
  envoyer: (motif: string) => Promise<Stagiaire>
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [stagiaire: Stagiaire] }>()

const motif = ref('')
const erreurs = ref<string[]>([])
const envoi = ref(false)

watch(visible, (open) => {
  if (!open) return
  motif.value = ''
  erreurs.value = []
})

async function confirmer() {
  envoi.value = true
  erreurs.value = []
  try {
    const stagiaire = await props.envoyer(motif.value.trim())
    visible.value = false
    emit('fait', stagiaire)
  } catch (e) {
    erreurs.value = messagesErreur(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :style="{ width: '30rem' }"
    :breakpoints="{ '640px': '95vw' }"
  >
    <form class="form" @submit.prevent="confirmer">
      <p class="sy-muted">{{ texte }}</p>
      <label class="field">
        <span>Motif</span>
        <Textarea
          v-model="motif"
          rows="2"
          auto-resize
          :invalid="!!erreurs.length"
          data-test="motif"
        />
        <small v-for="m in erreurs" :key="m" class="erreur">{{ m }}</small>
      </label>
    </form>
    <template #footer>
      <Button label="Fermer" severity="secondary" text @click="visible = false" />
      <Button
        :label="action"
        severity="danger"
        icon="pi pi-check"
        :loading="envoi"
        data-test="motif-confirmer"
        @click="confirmer"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.form,
.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.field {
  gap: var(--sy-space-1);
}

.form p {
  margin: 0;
}

.erreur {
  color: var(--sy-danger);
}
</style>
