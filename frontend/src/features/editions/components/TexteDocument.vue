<script setup lang="ts">
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import { useTemplateRef } from 'vue'

import type { FieldErrors } from '@/shared/utils/http'

/** The title, the text and the signatory, of a template or of a document to issue. */
defineProps<{ errors: FieldErrors }>()
const titre = defineModel<string>('titre', { required: true })
const corps = defineModel<string>('corps', { required: true })
const signataire = defineModel<string>('signataire', { required: true })

const cadre = useTemplateRef('cadre')
defineExpose({ zone: () => cadre.value?.querySelector('textarea') ?? null })
</script>

<template>
  <div class="champ">
    <label for="texte-titre">Titre (facultatif)</label>
    <InputText
      id="texte-titre"
      v-model="titre"
      maxlength="200"
      autocomplete="off"
      :invalid="Boolean(errors.titre)"
    />
    <small v-for="m in errors.titre" :key="m" class="erreur">{{ m }}</small>
  </div>
  <div ref="cadre" class="champ">
    <label for="texte-corps">Texte</label>
    <Textarea
      id="texte-corps"
      v-model="corps"
      rows="13"
      maxlength="10000"
      :invalid="Boolean(errors.corps)"
      data-test="texte-corps"
    />
    <small class="sy-muted">
      Une ligne vide sépare deux paragraphes. **Gras** entre deux étoiles, « - » au début d'une
      ligne pour une liste.
    </small>
    <small v-for="m in errors.corps" :key="m" class="erreur">{{ m }}</small>
  </div>
  <div class="champ">
    <label for="texte-signataire">Signataire</label>
    <InputText
      id="texte-signataire"
      v-model="signataire"
      maxlength="200"
      autocomplete="off"
      :invalid="Boolean(errors.signataire)"
    />
    <small v-for="m in errors.signataire" :key="m" class="erreur">{{ m }}</small>
  </div>
</template>

<style scoped src="@/shared/forms/form.css"></style>
