<script setup lang="ts">
import { ref, watch } from 'vue'
import AutoComplete from 'primevue/autocomplete'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import { normalise } from '@/features/referentiels/components/tree'
import {
  corrigerActe,
  creerActe,
  DEVISES,
  type Acte,
  type Devise,
  type GrilleDetail,
} from '@/features/social/api/tarifs'

import { useEnvoi } from '@/shared/forms/useEnvoi'

// An act typed or corrected by hand (tariff grid D6 to D10). The currency is never guessed (D8).
const props = defineProps<{ grille: GrilleDetail; acte: Acte | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const vide = () => ({
  code: '',
  libelle: '',
  categorie: '' as string | null,
  prix: null as number | null,
  devise: null as Devise | null,
})
const form = ref(vide())
const { errors, general, sending, effacer, envoyer } = useEnvoi()

watch(
  visible,
  (ouvert) => {
    if (!ouvert) return
    effacer()
    const a = props.acte
    form.value = a
      ? {
          code: a.code,
          libelle: a.libelle,
          categorie: a.categorie,
          prix: Number(a.prix),
          devise: a.devise,
        }
      : vide()
  },
  { immediate: true },
)

const propositions = ref<string[]>([])
function proposer(event: { query: string }) {
  const cherche = normalise(event.query.trim())
  propositions.value = props.grille.categories.filter((c) => normalise(c).includes(cherche))
}

async function enregistrer() {
  const { code, libelle, categorie, prix, devise } = form.value
  const data = {
    code: code.trim(),
    libelle: libelle.trim(),
    categorie: (categorie ?? '').trim(),
    prix: prix === null ? null : prix.toFixed(2),
    devise,
  }
  const { acte, grille } = props
  const fait = await envoyer(() =>
    acte ? corrigerActe(acte.id, data) : creerActe(grille.id, data),
  )
  if (!fait) return
  visible.value = false
  emit('fait', acte ? 'Acte corrigé.' : 'Acte ajouté.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="acte ? `Corriger l'acte ${acte.code}` : 'Ajouter un acte'"
    :draggable="false"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="acte-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false" data-test="acte-refus">
        {{ general }}
      </Message>
      <div class="paire">
        <div class="champ">
          <label for="acte-code">Code</label>
          <InputText
            id="acte-code"
            v-model="form.code"
            maxlength="30"
            autocomplete="off"
            :invalid="Boolean(errors.code)"
            data-test="acte-code"
          />
          <small v-for="m in errors.code" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="acte-categorie">Catégorie (facultatif)</label>
          <AutoComplete
            v-model="form.categorie"
            input-id="acte-categorie"
            :suggestions="propositions"
            dropdown
            fluid
            data-test="acte-categorie"
            @complete="proposer"
          />
          <small v-for="m in errors.categorie" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="champ">
        <label for="acte-libelle">Libellé</label>
        <InputText
          id="acte-libelle"
          v-model="form.libelle"
          maxlength="250"
          autocomplete="off"
          :invalid="Boolean(errors.libelle)"
          data-test="acte-libelle"
        />
        <small v-for="m in errors.libelle" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="paire">
        <div class="champ">
          <label for="acte-prix">Prix unitaire</label>
          <InputNumber
            v-model="form.prix"
            input-id="acte-prix"
            locale="fr-FR"
            :min="0"
            :max="9999999999.99"
            :min-fraction-digits="2"
            :max-fraction-digits="2"
            fluid
            :invalid="Boolean(errors.prix)"
            data-test="acte-prix"
          />
          <small v-for="m in errors.prix" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="acte-devise">Devise</label>
          <Select
            v-model="form.devise"
            label-id="acte-devise"
            :options="DEVISES"
            placeholder="Choisir"
            aria-label="Devise"
            :invalid="Boolean(errors.devise)"
            data-test="acte-devise"
          />
          <small v-for="m in errors.devise" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="acte-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
