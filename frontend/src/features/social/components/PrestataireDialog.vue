<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  corrigerPrestataire,
  creerPrestataire,
  TYPES,
  type Prestataire,
  type TypePrestataire,
} from '@/features/social/api/prestataires'
import { localDate } from '@/shared/utils/dates'

import ChampsConvention, { type FormConvention } from './ChampsConvention.vue'
import { useEnvoi } from '@/shared/forms/useEnvoi'

// A new provider with its first agreement, saved together (hospitals and providers D19), or the
// correction of one (D5).
const props = defineProps<{ prestataire: Prestataire | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string, id: number] }>()

const TEXTES = [
  { nom: 'code', libelle: 'Code', max: 20 },
  { nom: 'nom', libelle: 'Nom', max: 150 },
  { nom: 'ville', libelle: 'Ville', max: 100 },
  { nom: 'adresse', libelle: 'Adresse (facultatif)', max: 200 },
  { nom: 'contact', libelle: 'Personne à contacter (facultatif)', max: 150 },
  { nom: 'telephone', libelle: 'Téléphone (facultatif)', max: 20 },
  { nom: 'courriel', libelle: 'Courriel (facultatif)', max: 254 },
] as const
const vide = { code: '', nom: '', ville: '', adresse: '', contact: '', telephone: '', courriel: '' }

const form = reactive({ type: null as TypePrestataire | null, ...vide })
const avecConvention = ref(true)
const convention = ref<FormConvention>({ numero: '', debut: null, fin: null })
const { errors, general, sending, effacer, envoyer } = useEnvoi()

watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    effacer()
    const p = props.prestataire
    form.type = p?.type ?? null
    for (const { nom } of TEXTES) form[nom] = p?.[nom] ?? ''
    avecConvention.value = true
    convention.value = { numero: '', debut: null, fin: null }
  },
  { immediate: true },
)

async function enregistrer() {
  const ancien = props.prestataire
  const { numero, debut, fin } = convention.value
  const premiere = avecConvention.value
    ? {
        numero: numero.trim(),
        date_debut: debut && localDate(debut),
        date_fin: fin && localDate(fin),
      }
    : null
  let id = 0
  const fait = await envoyer(async () => {
    const recu = ancien
      ? await corrigerPrestataire(ancien.id, { ...form })
      : await creerPrestataire({ ...form, convention: premiere })
    id = recu.id
  })
  if (!fait) return
  visible.value = false
  emit('fait', ancien ? 'Prestataire corrigé.' : 'Prestataire enregistré.', id)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="prestataire ? 'Corriger le prestataire' : 'Nouveau prestataire'"
    :draggable="false"
    :style="{ width: '44rem' }"
    :breakpoints="{ '760px': '94vw' }"
    data-test="prestataire-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="prestataire-refus">
        {{ general }}
      </Message>
      <div class="paire">
        <div class="champ">
          <label for="prestataire-type">Type</label>
          <Select
            v-model="form.type"
            label-id="prestataire-type"
            aria-label="Type"
            :options="TYPES"
            option-label="label"
            option-value="value"
            placeholder="Choisir un type"
            :invalid="Boolean(errors.type)"
            data-test="prestataire-type"
          />
          <small v-for="m in errors.type" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div v-for="champ in TEXTES" :key="champ.nom" class="champ">
          <label :for="`prestataire-${champ.nom}`">{{ champ.libelle }}</label>
          <InputText
            :id="`prestataire-${champ.nom}`"
            v-model="form[champ.nom]"
            :maxlength="champ.max"
            :type="champ.nom === 'courriel' ? 'email' : 'text'"
            autocomplete="off"
            :invalid="Boolean(errors[champ.nom])"
            :data-test="`prestataire-${champ.nom}`"
          />
          <small
            v-for="m in errors[champ.nom]"
            :key="m"
            class="erreur"
            :data-test="`erreur-${champ.nom}`"
            >{{ m }}</small
          >
        </div>
      </div>
      <template v-if="!prestataire">
        <label class="case">
          <Checkbox v-model="avecConvention" binary data-test="prestataire-avec-convention" />
          Enregistrer aussi sa convention
        </label>
        <ChampsConvention
          v-if="avecConvention"
          v-model="convention"
          :errors="errors"
          prefixe="convention."
        />
      </template>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="prestataire-enregistrer"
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
