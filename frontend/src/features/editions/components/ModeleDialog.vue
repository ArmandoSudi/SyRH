<script setup lang="ts">
import { nextTick, reactive, ref, useTemplateRef, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  enregistrerModele,
  essayerModele,
  fetchChamps,
  GENRES,
  type Champ,
  type ModeleDocument,
  type ModeleSaisie,
} from '@/features/editions/api/editions'
import { useEnvoi } from '@/shared/forms/useEnvoi'
import { telecharger } from '@/shared/utils/http'

import TexteDocument from './TexteDocument.vue'

/** A template added or corrected; « Essayer » gives its PDF before saving (document templates D2,
 * D5). */
const props = defineProps<{ modele: ModeleDocument | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

const form = reactive<ModeleSaisie>({
  code: '',
  nom: '',
  genre: null,
  titre: '',
  corps: '',
  signataire: '',
  actif: true,
})
const champs = ref<Champ[]>([])
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, async (ouvert) => {
  if (!ouvert) return
  effacer()
  const m = props.modele
  Object.assign(form, {
    code: m?.code ?? '',
    nom: m?.nom ?? '',
    genre: m?.genre ?? null,
    titre: m?.titre ?? '',
    corps: m?.corps ?? '',
    signataire: m?.signataire ?? '',
    actif: m?.actif ?? true,
  })
  if (!champs.value.length) {
    await envoyer(async () => {
      champs.value = await fetchChamps()
    })
  }
})

/** Puts the field where the cursor is in the text. */
const texte = useTemplateRef('texte')
async function inserer(champ: Champ | null) {
  if (!champ) return
  const zone = texte.value?.zone()
  const debut = zone?.selectionStart ?? form.corps.length
  const fin = zone?.selectionEnd ?? debut
  const mot = `{{${champ.nom}}}`
  form.corps = form.corps.slice(0, debut) + mot + form.corps.slice(fin)
  await nextTick()
  zone?.focus()
  zone?.setSelectionRange(debut + mot.length, debut + mot.length)
}

const essayer = () => envoyer(async () => telecharger(await essayerModele(form)))
async function enregistrer() {
  if (!(await envoyer(() => enregistrerModele(props.modele?.id ?? null, { ...form })))) return
  visible.value = false
  emit('fait')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="modele ? 'Corriger le modèle' : 'Nouveau modèle'"
    :draggable="false"
    :style="{ width: '52rem' }"
    :breakpoints="{ '900px': '94vw' }"
    data-test="modele-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="modele-refus">
        {{ general }}
      </Message>
      <div class="paire">
        <div class="champ">
          <label for="modele-nom">Nom</label>
          <InputText
            id="modele-nom"
            v-model="form.nom"
            maxlength="120"
            autocomplete="off"
            :invalid="Boolean(errors.nom)"
            data-test="modele-nom"
          />
          <small v-for="m in errors.nom" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="modele-genre">Genre</label>
          <Select
            v-model="form.genre"
            label-id="modele-genre"
            :options="GENRES"
            option-label="label"
            option-value="value"
            :invalid="Boolean(errors.genre)"
            data-test="modele-genre"
          />
          <small v-for="m in errors.genre" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="modele-code">Code, au début des numéros</label>
          <InputText
            id="modele-code"
            v-model="form.code"
            maxlength="6"
            autocomplete="off"
            :disabled="Boolean(modele?.documents)"
            :invalid="Boolean(errors.code)"
            data-test="modele-code"
          />
          <small v-for="m in errors.code" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <Select
        :model-value="null"
        :options="champs"
        option-label="libelle"
        filter
        :filter-fields="['libelle', 'nom']"
        placeholder="Insérer un champ dans le texte"
        aria-label="Insérer un champ dans le texte"
        data-test="modele-champ"
        @update:model-value="inserer"
      >
        <template #option="{ option }">
          <span class="option">
            {{ option.libelle }}
            <small class="sy-muted">{{ option.exemple }}</small>
          </span>
        </template>
      </Select>
      <TexteDocument
        ref="texte"
        v-model:titre="form.titre"
        v-model:corps="form.corps"
        v-model:signataire="form.signataire"
        :errors="errors"
      />
      <div class="actions">
        <Button
          label="Essayer (PDF)"
          icon="pi pi-file-pdf"
          severity="secondary"
          outlined
          type="button"
          :disabled="sending"
          data-test="modele-essayer"
          @click="essayer"
        />
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="modele-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.option {
  display: flex;
  flex-direction: column;
}
</style>
