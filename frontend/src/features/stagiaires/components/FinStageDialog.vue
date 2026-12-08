<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import {
  changerFin,
  type Changement,
  type Stage,
  type Stagiaire,
} from '@/features/stagiaires/api/stagiaires'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/** « Prolonger ou terminer » (interns D6): a new last day with its reason, submitted at once;
 * or the last rejected one, corrected. */
const props = defineProps<{ stage: Stage | null; changement: Changement | null }>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [stagiaire: Stagiaire] }>()

const fin = ref<Date | null>(null)
const motif = ref('')
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const envoi = ref(false)

watch(visible, (open) => {
  if (!open) return
  fin.value = parseDate(props.changement?.date_fin ?? props.stage?.fin)
  motif.value = props.changement?.motif ?? ''
  errors.value = {}
  general.value = null
})

async function enregistrer() {
  if (!props.stage) return
  envoi.value = true
  errors.value = {}
  general.value = null
  try {
    const data = { date_fin: fin.value ? localDate(fin.value) : null, motif: motif.value.trim() }
    const stagiaire = await changerFin(props.stage, data, props.changement)
    visible.value = false
    emit('enregistre', stagiaire)
  } catch (e) {
    if (e instanceof ApiError && Object.keys(e.fieldErrors).length) errors.value = e.fieldErrors
    else general.value = e instanceof Error ? e.message : String(e)
  } finally {
    envoi.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Prolonger ou terminer le stage"
    :style="{ width: '30rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="fin-dialog"
  >
    <form v-if="stage" class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Du {{ formatDate(stage.date_debut) }} au {{ formatDate(stage.fin) }}. Le nouveau dernier
        jour compte une fois validé.
      </p>
      <label class="field">
        <span>Nouveau dernier jour</span>
        <DatePicker
          v-model="fin"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :min-date="parseDate(stage.date_debut) ?? undefined"
          :invalid="!!errors.date_fin"
          data-test="fin-date"
        />
        <small v-for="m in errors.date_fin" :key="m" class="erreur">{{ m }}</small>
      </label>
      <label class="field">
        <span>Motif</span>
        <Textarea
          v-model="motif"
          rows="2"
          auto-resize
          :invalid="!!errors.motif"
          data-test="fin-motif"
        />
        <small v-for="m in errors.motif" :key="m" class="erreur">{{ m }}</small>
      </label>
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
    </form>
    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Soumettre"
        icon="pi pi-send"
        :loading="envoi"
        data-test="fin-soumettre"
        @click="enregistrer"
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
