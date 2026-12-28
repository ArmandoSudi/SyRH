<script setup lang="ts">
import { reactive, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import {
  enregistrerListe,
  type Definition,
  type ListeEnregistree,
} from '@/features/listes/api/listes'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** Saves the list on screen, as a new one or over one's own (list builder D8). */
const props = defineProps<{ definition: Definition; liste: ListeEnregistree | null; nom: string }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [liste: ListeEnregistree] }>()

const form = reactive({ nom: '', partagee: false })
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  form.nom = props.nom
  form.partagee = props.liste?.partagee ?? false
})

async function enregistrer(id: number | null) {
  let liste: ListeEnregistree | null = null
  const accepte = await envoyer(async () => {
    liste = await enregistrerListe(id, { ...form, definition: props.definition })
  })
  if (!accepte || !liste) return
  visible.value = false
  emit('fait', liste)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Enregistrer la liste"
    :draggable="false"
    :style="{ width: '30rem' }"
    :breakpoints="{ '600px': '94vw' }"
    data-test="enregistrer-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer(liste?.id ?? null)">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <div class="champ">
        <label for="liste-nom">Nom</label>
        <InputText
          id="liste-nom"
          v-model="form.nom"
          maxlength="120"
          autocomplete="off"
          :invalid="Boolean(errors.nom)"
          data-test="liste-nom"
        />
        <small v-for="m in errors.nom" :key="m" class="erreur">{{ m }}</small>
      </div>
      <label class="case">
        <Checkbox v-model="form.partagee" binary data-test="liste-partagee" />
        La partager avec tous ceux qui ouvrent les agents
      </label>
      <p class="sy-muted note">
        Les colonnes, les filtres et les tris sont gardés, pas les dates ni les résultats.
      </p>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          v-if="liste"
          label="Nouvelle liste"
          severity="secondary"
          outlined
          type="button"
          :disabled="sending"
          data-test="enregistrer-nouvelle"
          @click="enregistrer(null)"
        />
        <Button
          :label="liste ? 'Remplacer' : 'Enregistrer'"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="enregistrer-valider"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.case {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
}
</style>
