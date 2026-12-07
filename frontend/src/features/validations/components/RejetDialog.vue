<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { rejeter, type Operation } from '@/features/validations/api/validations'
import { objetOperation } from '@/features/validations/components/objet'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/** "Rejeter" (validation workflow D7, D20): the reason is mandatory and goes to the author. */
const props = defineProps<{ operation: Operation | null }>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ rejete: [operation: Operation] }>()

const MOTIF_MIN = 10

const motif = ref('')
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

watch(visible, (open) => {
  if (!open) return
  motif.value = ''
  errors.value = {}
  general.value = null
})

async function envoyer() {
  if (!props.operation) return
  if (motif.value.trim().length < MOTIF_MIN) {
    errors.value = { motif: [`Motivez le rejet en ${MOTIF_MIN} caractères au moins.`] }
    return
  }
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const operation = await rejeter(props.operation.id, motif.value.trim())
    visible.value = false
    emit('rejete', operation)
  } catch (e) {
    if (e instanceof ApiError && Object.keys(e.fieldErrors).length > 0) {
      errors.value = e.fieldErrors
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Rejeter la saisie"
    :style="{ width: '32rem' }"
    data-test="rejet-dialog"
  >
    <div class="form">
      <p v-if="operation" class="sy-muted">
        {{ operation.type_libelle }} : {{ objetOperation(operation) }}. La saisie retourne à son
        auteur, {{ operation.auteur?.nom ?? '—' }}, avec votre motif. Il pourra la corriger et la
        soumettre à nouveau.
      </p>
      <label class="field">
        <span>Motif du rejet</span>
        <Textarea
          v-model="motif"
          rows="3"
          auto-resize
          :invalid="!!errors.motif"
          placeholder="Par exemple : la date d'effet ne correspond pas à la décision"
          aria-label="Motif du rejet"
          data-test="rejet-motif"
        />
        <small v-for="m in errors.motif" :key="m" class="error">{{ m }}</small>
      </label>
      <Message v-if="general" severity="error" :closable="false" data-test="rejet-erreur">
        {{ general }}
      </Message>
    </div>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Rejeter"
        icon="pi pi-times"
        severity="danger"
        :loading="sending"
        data-test="rejet-confirmer"
        @click="envoyer"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.error {
  color: var(--sy-danger);
}
</style>
