<script setup lang="ts">
import { reactive, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  enregistrerOrganisme,
  TYPES_ORGANISME,
  type Organisme,
  type TypeOrganisme,
} from '@/features/formation/api/catalogue'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** An organisation that gives trainings, added or corrected (training catalogue D3). */
const props = defineProps<{ organisme: Organisme | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const TEXTES = [
  { nom: 'nom', libelle: 'Nom', max: 150, defaut: '' },
  { nom: 'ville', libelle: 'Ville', max: 100, defaut: '' },
  { nom: 'pays', libelle: 'Pays', max: 80, defaut: 'RD Congo' },
  { nom: 'contact', libelle: 'Personne à contacter (facultatif)', max: 150, defaut: '' },
  { nom: 'telephone', libelle: 'Téléphone (facultatif)', max: 20, defaut: '' },
  { nom: 'courriel', libelle: 'Courriel (facultatif)', max: 254, defaut: '' },
] as const
const form = reactive({
  type: null as TypeOrganisme | null,
  nom: '',
  ville: '',
  pays: '',
  contact: '',
  telephone: '',
  courriel: '',
})
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  form.type = props.organisme?.type ?? null
  for (const { nom, defaut } of TEXTES) form[nom] = props.organisme?.[nom] ?? defaut
})

async function enregistrer() {
  if (!(await envoyer(() => enregistrerOrganisme(props.organisme?.id ?? null, { ...form })))) return
  visible.value = false
  emit('fait', props.organisme ? 'Organisme corrigé.' : 'Organisme ajouté.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="organisme ? 'Corriger l’organisme' : 'Nouvel organisme'"
    :draggable="false"
    :style="{ width: '40rem' }"
    :breakpoints="{ '720px': '94vw' }"
    data-test="organisme-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="organisme-refus">
        {{ general }}
      </Message>
      <div class="paire">
        <div class="champ">
          <label for="organisme-type">Type</label>
          <Select
            v-model="form.type"
            label-id="organisme-type"
            aria-label="Type"
            :options="TYPES_ORGANISME"
            option-label="label"
            option-value="value"
            placeholder="Choisir un type"
            :invalid="Boolean(errors.type)"
            data-test="organisme-type"
          />
          <small v-for="m in errors.type" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div v-for="champ in TEXTES" :key="champ.nom" class="champ">
          <label :for="`organisme-${champ.nom}`">{{ champ.libelle }}</label>
          <InputText
            :id="`organisme-${champ.nom}`"
            v-model="form[champ.nom]"
            :maxlength="champ.max"
            :type="champ.nom === 'courriel' ? 'email' : 'text'"
            autocomplete="off"
            :invalid="Boolean(errors[champ.nom])"
            :data-test="`organisme-${champ.nom}`"
          />
          <small v-for="m in errors[champ.nom]" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="organisme-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
