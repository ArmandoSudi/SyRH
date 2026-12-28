<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import { changerDate, type Grille } from '@/features/social/api/tarifs'
import { localDate, parseDate } from '@/shared/utils/dates'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// The start of a version, corrected (tariff grid D3).
const props = defineProps<{ grille: Grille }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const debut = ref<Date | null>(null)
const { errors, general, sending, effacer, envoyer } = useEnvoi()

watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    effacer()
    debut.value = parseDate(props.grille.date_effet)
  },
  { immediate: true },
)

async function enregistrer() {
  const jour = debut.value && localDate(debut.value)
  if (!(await envoyer(() => changerDate(props.grille.id, jour)))) return
  visible.value = false
  emit('fait', 'Date corrigée.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Corriger la date de la version"
    :draggable="false"
    :style="{ width: '28rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="date-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <div class="champ">
        <label for="date-effet">Les prix s'appliquent à partir du</label>
        <DatePicker
          v-model="debut"
          input-id="date-effet"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :show-on-focus="false"
          :invalid="Boolean(errors.date_effet)"
          data-test="date-effet"
        />
        <small v-for="m in errors.date_effet" :key="m" class="erreur" data-test="date-erreur">
          {{ m }}
        </small>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button label="Enregistrer" icon="pi pi-check" type="submit" :loading="sending" />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
