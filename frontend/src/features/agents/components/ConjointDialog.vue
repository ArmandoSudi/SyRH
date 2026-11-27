<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'

import {
  ajouterConjoint,
  corrigerConjoint,
  type Conjoint,
  type ConjointSaisie,
} from '@/features/agents/api/agents'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/**
 * Adds an agent's wife, or corrects her while she is a draft or rejected (wife D10,
 * D11). The server checks every rule; its messages show under each field.
 */
const props = defineProps<{ agentId: number; conjoint: Conjoint | null }>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [conjoint: Conjoint] }>()

const form = reactive({
  nom: '',
  postnom: '',
  prenom: '',
  date_naissance: null as Date | null,
  lieu_naissance: '',
  date_mariage: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const correction = computed(() => props.conjoint !== null)

watch(visible, (open) => {
  if (!open) return
  const c = props.conjoint
  form.nom = c?.nom ?? ''
  form.postnom = c?.postnom ?? ''
  form.prenom = c?.prenom ?? ''
  form.date_naissance = parseDate(c?.date_naissance)
  form.lieu_naissance = c?.lieu_naissance ?? ''
  form.date_mariage = parseDate(c?.date_mariage)
  errors.value = {}
  general.value = null
})

function saisie(): ConjointSaisie {
  return {
    nom: form.nom.trim(),
    postnom: form.postnom.trim(),
    prenom: form.prenom.trim(),
    date_naissance: form.date_naissance ? localDate(form.date_naissance) : null,
    lieu_naissance: form.lieu_naissance.trim(),
    date_mariage: form.date_mariage ? localDate(form.date_mariage) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const conjoint = props.conjoint
      ? await corrigerConjoint(props.agentId, props.conjoint.id, saisie())
      : await ajouterConjoint(props.agentId, saisie())
    visible.value = false
    emit('enregistre', conjoint)
  } catch (e) {
    if (e instanceof ApiError) {
      const { agent, ...champs } = e.fieldErrors
      errors.value = champs
      const message = agent?.join(' ') ?? (Object.keys(champs).length ? null : e.message)
      general.value = message
    } else {
      general.value = e instanceof Error ? e.message : String(e)
    }
  } finally {
    sending.value = false
  }
}

const erreur = (champ: string) => errors.value[champ] ?? []
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="correction ? 'Corriger l\'épouse' : 'Ajouter l\'épouse'"
    :style="{ width: '36rem' }"
    data-test="conjoint-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Saisissez l'épouse telle qu'elle figure sur l'acte de mariage. Elle compte comme dépendante
        une fois sa saisie validée, l'acte joint.
      </p>
      <div class="grille">
        <label class="field">
          <span>Nom</span>
          <InputText v-model="form.nom" :invalid="!!erreur('nom').length" data-test="c-nom" />
          <small v-for="m in erreur('nom')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Postnom</span>
          <InputText v-model="form.postnom" data-test="c-postnom" />
          <small v-for="m in erreur('postnom')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Prénom</span>
          <InputText v-model="form.prenom" data-test="c-prenom" />
          <small v-for="m in erreur('prenom')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Date de naissance</span>
          <DatePicker
            v-model="form.date_naissance"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :max-date="new Date()"
            :invalid="!!erreur('date_naissance').length"
            data-test="c-naissance"
          />
          <small v-for="m in erreur('date_naissance')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Lieu de naissance</span>
          <InputText
            v-model="form.lieu_naissance"
            :invalid="!!erreur('lieu_naissance').length"
            data-test="c-lieu"
          />
          <small v-for="m in erreur('lieu_naissance')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Date du mariage</span>
          <DatePicker
            v-model="form.date_mariage"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :max-date="new Date()"
            :invalid="!!erreur('date_mariage').length"
            data-test="c-mariage"
          />
          <small v-for="m in erreur('date_mariage')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="conjoint-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="conjoint-enregistrer"
        @click="enregistrer"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.form p {
  margin: 0;
}

.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr));
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.error {
  color: var(--sy-danger);
}
</style>
