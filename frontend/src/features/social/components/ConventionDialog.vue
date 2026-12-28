<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import {
  corrigerConvention,
  creerConvention,
  type Convention,
  type Prestataire,
} from '@/features/social/api/prestataires'
import { localDate, parseDate } from '@/shared/utils/dates'

import ChampsConvention, { type FormConvention } from './ChampsConvention.vue'
import { useEnvoi } from '@/shared/forms/useEnvoi'

// Another agreement of a provider, or the correction of one: a typing error, or an earlier end
// (hospitals and providers D7, D9, D10).
const props = defineProps<{ prestataire: Prestataire; convention: Convention | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const form = ref<FormConvention>({ numero: '', debut: null, fin: null })
const { errors, general, sending, effacer, envoyer } = useEnvoi()

watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    effacer()
    form.value = {
      numero: props.convention?.numero ?? '',
      debut: parseDate(props.convention?.date_debut),
      fin: parseDate(props.convention?.date_fin),
    }
  },
  { immediate: true },
)

async function enregistrer() {
  const { numero, debut, fin } = form.value
  const data = {
    numero: numero.trim(),
    date_debut: debut && localDate(debut),
    date_fin: fin && localDate(fin),
  }
  const { convention, prestataire } = props
  const fait = await envoyer(() =>
    convention ? corrigerConvention(convention.id, data) : creerConvention(prestataire.id, data),
  )
  if (!fait) return
  visible.value = false
  emit('fait', convention ? 'Convention corrigée.' : 'Convention enregistrée.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="convention ? 'Corriger la convention' : 'Nouvelle convention'"
    :draggable="false"
    :style="{ width: '34rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="convention-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="convention-refus">
        {{ general }}
      </Message>
      <p>{{ prestataire.nom }}</p>
      <ChampsConvention v-model="form" :errors="errors" />
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="convention-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
