<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  editerDocument,
  fetchModelesEnUsage,
  preparerDocument,
  type DocumentEdite,
} from '@/features/editions/api/editions'
import { useEnvoi } from '@/shared/forms/useEnvoi'

import TexteDocument from './TexteDocument.vue'

/** A template filled for the agent, completed, then issued (document templates D7, D8). */
const props = defineProps<{ agentId: number }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [document: DocumentEdite] }>()

const modeles = ref<Awaited<ReturnType<typeof fetchModelesEnUsage>>>([])
const modele = ref<number | null>(null)
const pret = ref(false)
const textes = reactive({ titre: '', corps: '', signataire: '' })
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, async (ouvert) => {
  if (!ouvert) return
  effacer()
  modele.value = null
  pret.value = false
  await envoyer(async () => {
    modeles.value = await fetchModelesEnUsage()
  })
})

async function choisir(id: number) {
  pret.value = await envoyer(async () => {
    Object.assign(textes, await preparerDocument(props.agentId, id))
  })
}
const manque = () => Object.values(textes).some((t) => t.includes('[à compléter'))

async function editer() {
  if (modele.value === null) return
  const corps = { ...textes, agent: props.agentId, modele: modele.value }
  let document: DocumentEdite | null = null
  const accepte = await envoyer(async () => {
    document = await editerDocument(corps)
  })
  if (!accepte || !document) return
  visible.value = false
  emit('fait', document)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Éditer un document"
    :draggable="false"
    :style="{ width: '52rem' }"
    :breakpoints="{ '900px': '94vw' }"
    data-test="editer-dialog"
  >
    <form class="form" novalidate @submit.prevent="editer">
      <Message v-if="general" severity="error" :closable="false" data-test="editer-refus">
        {{ general }}
      </Message>
      <div class="champ">
        <label for="editer-modele">Modèle</label>
        <Select
          v-model="modele"
          label-id="editer-modele"
          :options="modeles"
          option-label="nom"
          option-value="id"
          placeholder="Choisir"
          :invalid="Boolean(errors.modele)"
          data-test="editer-modele"
          @update:model-value="choisir"
        />
        <small v-for="m in errors.modele" :key="m" class="erreur">{{ m }}</small>
      </div>
      <template v-if="pret">
        <Message v-if="manque()" severity="warn" :closable="false" data-test="editer-manque">
          Complétez le texte entre crochets : ces informations manquent au dossier.
        </Message>
        <TexteDocument
          v-model:titre="textes.titre"
          v-model:corps="textes.corps"
          v-model:signataire="textes.signataire"
          :errors="errors"
        />
        <p class="sy-muted note">
          Relisez : une fois édité, le document ne change plus. Il se signe sur papier.
        </p>
      </template>
      <div class="actions">
        <Button label="Fermer" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Éditer"
          icon="pi pi-check"
          type="submit"
          :disabled="!pret"
          :loading="sending"
          data-test="editer-valider"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
