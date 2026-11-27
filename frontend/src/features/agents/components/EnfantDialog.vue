<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'

import {
  ajouterEnfant,
  corrigerEnfant,
  type Enfant,
  type EnfantSaisie,
} from '@/features/agents/api/agents'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/**
 * Adds a child of an agent, or corrects it while it is a draft or rejected (children
 * D12, D13). The server checks every rule; its messages show under each field.
 */
const props = defineProps<{ agentId: number; enfant: Enfant | null }>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [enfant: Enfant] }>()

const SEXES = [
  { value: 'F', label: 'Fille' },
  { value: 'M', label: 'Fils' },
] as const

const form = reactive({
  nom: '',
  postnom: '',
  prenom: '',
  sexe: '' as EnfantSaisie['sexe'],
  date_naissance: null as Date | null,
  lieu_naissance: '',
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const correction = computed(() => props.enfant !== null)

watch(visible, (open) => {
  if (!open) return
  const e = props.enfant
  form.nom = e?.nom ?? ''
  form.postnom = e?.postnom ?? ''
  form.prenom = e?.prenom ?? ''
  form.sexe = e?.sexe ?? ''
  form.date_naissance = parseDate(e?.date_naissance)
  form.lieu_naissance = e?.lieu_naissance ?? ''
  errors.value = {}
  general.value = null
})

function saisie(): EnfantSaisie {
  return {
    nom: form.nom.trim(),
    postnom: form.postnom.trim(),
    prenom: form.prenom.trim(),
    sexe: form.sexe,
    date_naissance: form.date_naissance ? localDate(form.date_naissance) : null,
    lieu_naissance: form.lieu_naissance.trim(),
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const enfant = props.enfant
      ? await corrigerEnfant(props.agentId, props.enfant.id, saisie())
      : await ajouterEnfant(props.agentId, saisie())
    visible.value = false
    emit('enregistre', enfant)
  } catch (e) {
    if (e instanceof ApiError) {
      const { agent, non_field_errors: autres, ...champs } = e.fieldErrors
      errors.value = champs
      const message = [...(agent ?? []), ...(autres ?? [])].join(' ')
      general.value = message || (Object.keys(champs).length ? null : e.message)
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
    :header="correction ? 'Corriger l\'enfant' : 'Ajouter un enfant'"
    :style="{ width: '36rem' }"
    data-test="enfant-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Saisissez l'enfant tel qu'il figure sur l'acte de naissance. Il compte comme dépendant une
        fois sa saisie validée, l'acte joint.
      </p>
      <div class="grille">
        <label class="field">
          <span>Nom</span>
          <InputText v-model="form.nom" :invalid="!!erreur('nom').length" data-test="e-nom" />
          <small v-for="m in erreur('nom')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Postnom</span>
          <InputText v-model="form.postnom" data-test="e-postnom" />
          <small v-for="m in erreur('postnom')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Prénom</span>
          <InputText v-model="form.prenom" data-test="e-prenom" />
          <small v-for="m in erreur('prenom')" :key="m" class="error">{{ m }}</small>
        </label>
        <div class="field">
          <span>Sexe</span>
          <div class="radios" data-test="e-sexe">
            <label v-for="s in SEXES" :key="s.value" class="radio">
              <RadioButton
                v-model="form.sexe"
                :value="s.value"
                :input-id="`enfant-sexe-${s.value}`"
                :data-test="`e-sexe-${s.value}`"
              />
              {{ s.label }}
            </label>
          </div>
          <small v-for="m in erreur('sexe')" :key="m" class="error">{{ m }}</small>
        </div>
        <label class="field">
          <span>Date de naissance</span>
          <DatePicker
            v-model="form.date_naissance"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :max-date="new Date()"
            :invalid="!!erreur('date_naissance').length"
            data-test="e-naissance"
          />
          <small v-for="m in erreur('date_naissance')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>Lieu de naissance</span>
          <InputText
            v-model="form.lieu_naissance"
            :invalid="!!erreur('lieu_naissance').length"
            data-test="e-lieu"
          />
          <small v-for="m in erreur('lieu_naissance')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="enfant-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="enfant-enregistrer"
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

.radios {
  display: flex;
  gap: var(--sy-space-4);
  min-height: 2.5rem;
  align-items: center;
}

.radio {
  display: inline-flex;
  align-items: center;
  gap: var(--sy-space-2);
}

.error {
  color: var(--sy-danger);
}
</style>
