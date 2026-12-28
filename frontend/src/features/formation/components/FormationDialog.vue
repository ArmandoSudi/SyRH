<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import AutoComplete from 'primevue/autocomplete'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'

import { enregistrerFormation, type Formation } from '@/features/formation/api/catalogue'
import { normalise } from '@/features/referentiels/components/tree'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** A training added to the catalogue, or corrected (training catalogue D1, D2). */
const props = defineProps<{ formation: Formation | null; domaines: string[] }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const TEXTES = [
  { nom: 'competences', libelle: 'Compétences acquises (facultatif)' },
  { nom: 'objectifs', libelle: 'Objectifs (facultatif)' },
] as const
const form = reactive({
  intitule: '',
  domaine: '',
  competences: '',
  objectifs: '',
  duree_heures: null as number | null,
})
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  const f = props.formation
  Object.assign(form, {
    intitule: f?.intitule ?? '',
    domaine: f?.domaine ?? '',
    competences: f?.competences ?? '',
    objectifs: f?.objectifs ?? '',
    duree_heures: f?.duree_heures ?? null,
  })
})

const proposes = ref<string[]>([])
function proposer(texte: string) {
  proposes.value = props.domaines.filter((d) => normalise(d).includes(normalise(texte)))
}

async function enregistrer() {
  const body = { ...form, domaine: form.domaine ?? '' }
  if (!(await envoyer(() => enregistrerFormation(props.formation?.id ?? null, body)))) return
  visible.value = false
  emit('fait', props.formation ? 'Formation corrigée.' : 'Formation ajoutée au catalogue.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="formation ? 'Corriger la formation' : 'Nouvelle formation'"
    :draggable="false"
    :style="{ width: '40rem' }"
    :breakpoints="{ '720px': '94vw' }"
    data-test="formation-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="formation-refus">
        {{ general }}
      </Message>
      <div class="champ">
        <label for="formation-intitule">Intitulé</label>
        <InputText
          id="formation-intitule"
          v-model="form.intitule"
          maxlength="200"
          autocomplete="off"
          :invalid="Boolean(errors.intitule)"
          data-test="formation-intitule"
        />
        <small v-for="m in errors.intitule" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="paire">
        <div class="champ">
          <label for="formation-domaine">Domaine</label>
          <AutoComplete
            v-model="form.domaine"
            input-id="formation-domaine"
            fluid
            dropdown
            :suggestions="proposes"
            :maxlength="80"
            :show-empty-message="false"
            :invalid="Boolean(errors.domaine)"
            data-test="formation-domaine"
            @complete="proposer($event.query)"
          />
          <small v-for="m in errors.domaine" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="formation-duree">Durée habituelle, en heures (facultatif)</label>
          <InputNumber
            v-model="form.duree_heures"
            input-id="formation-duree"
            locale="fr-FR"
            :min="1"
            :max="5000"
            :invalid="Boolean(errors.duree_heures)"
            data-test="formation-duree"
          />
          <small v-for="m in errors.duree_heures" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div v-for="champ in TEXTES" :key="champ.nom" class="champ">
        <label :for="`formation-${champ.nom}`">{{ champ.libelle }}</label>
        <Textarea
          :id="`formation-${champ.nom}`"
          v-model="form[champ.nom]"
          rows="3"
          maxlength="1000"
          :invalid="Boolean(errors[champ.nom])"
        />
        <small v-for="m in errors[champ.nom]" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="formation-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
