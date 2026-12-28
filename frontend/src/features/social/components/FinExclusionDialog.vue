<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import { finirExclusion, type Exclusion } from '@/features/social/api/exclusions'
import { localDate, parseDate } from '@/shared/utils/dates'

import { useEnvoi } from '@/shared/forms/useEnvoi'

/** The last day of a validated exclusion, or an earlier one (exclusions D4). */
const props = defineProps<{ exclusion: Exclusion | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

const fin = ref<Date | null>(null)
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  fin.value = new Date()
})
async function enregistrer() {
  const jour = fin.value && localDate(fin.value)
  if (!(await envoyer(() => finirExclusion(props.exclusion!.id, jour)))) return
  visible.value = false
  emit('fait')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Mettre fin à l'exclusion"
    :draggable="false"
    :style="{ width: '30rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="fin-dialog"
  >
    <form v-if="exclusion" class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <p>{{ exclusion.personne }} pourra de nouveau recevoir un bon le lendemain de ce jour.</p>
      <div class="champ">
        <label for="fin-jour">Dernier jour de l'exclusion</label>
        <DatePicker
          v-model="fin"
          input-id="fin-jour"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :min-date="parseDate(exclusion.date_debut) ?? undefined"
          :invalid="Boolean(errors.date_fin)"
          data-test="fin-jour"
        />
        <small v-for="m in errors.date_fin" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="fin-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
