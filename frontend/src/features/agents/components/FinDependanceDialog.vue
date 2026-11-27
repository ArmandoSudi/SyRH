<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'

import {
  ajouterFin,
  corrigerFin,
  type FinDependance,
  type FinDependanceSaisie,
  type MotifFin,
} from '@/features/agents/api/agents'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/** The dependant whose status ends: the wife or a child. */
export interface DependantCible {
  type: 'conjoint' | 'enfant'
  id: number
  nom: string
  fin: FinDependance | null
}

/**
 * Records the end of a dependant's status, or corrects it while it is a draft or rejected
 * (end of dependant status D2, D12, D13). Only the causes allowed for the dependant are
 * offered; the server checks every rule.
 */
const props = defineProps<{ agentId: number; dependant: DependantCible | null }>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [fin: FinDependance] }>()

const MOTIFS: Record<DependantCible['type'], { value: MotifFin; label: string; piece: string }[]> =
  {
    conjoint: [
      { value: 'deces', label: 'Décès', piece: 'Acte de décès' },
      { value: 'divorce', label: 'Divorce', piece: 'Jugement de divorce' },
    ],
    enfant: [
      { value: 'deces', label: 'Décès', piece: 'Acte de décès' },
      { value: 'mariage_enfant', label: "Mariage de l'enfant", piece: 'Acte de mariage' },
    ],
  }

const form = reactive({ motif: '' as MotifFin | '', date_fin: null as Date | null })
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const motifs = computed(() => (props.dependant ? MOTIFS[props.dependant.type] : []))
const piece = computed(() => motifs.value.find((m) => m.value === form.motif)?.piece)
const correction = computed(() => !!props.dependant?.fin)

watch(visible, (open) => {
  if (!open) return
  const fin = props.dependant?.fin
  form.motif = fin?.motif ?? ''
  form.date_fin = parseDate(fin?.date_fin)
  errors.value = {}
  general.value = null
})

function saisie(): FinDependanceSaisie {
  const d = props.dependant!
  return {
    conjoint: d.type === 'conjoint' ? d.id : null,
    enfant: d.type === 'enfant' ? d.id : null,
    motif: form.motif,
    date_fin: form.date_fin ? localDate(form.date_fin) : null,
  }
}

async function enregistrer() {
  const d = props.dependant
  if (!d) return
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const fin = d.fin
      ? await corrigerFin(props.agentId, d.fin.id, {
          motif: form.motif,
          date_fin: saisie().date_fin,
        })
      : await ajouterFin(props.agentId, saisie())
    visible.value = false
    emit('enregistre', fin)
  } catch (e) {
    if (e instanceof ApiError) {
      const { motif, date_fin, ...autres } = e.fieldErrors
      errors.value = { ...(motif ? { motif } : {}), ...(date_fin ? { date_fin } : {}) }
      const message = Object.values(autres).flat().join(' ')
      general.value = message || (motif || date_fin ? null : e.message)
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
    :header="correction ? 'Corriger la fin de qualité' : 'Fin de qualité de dépendant'"
    :style="{ width: '32rem' }"
    data-test="fin-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        <strong>{{ dependant?.nom }}</strong> cesse d'être à charge à la date indiquée, une fois la
        saisie validée, la pièce justificative jointe.
      </p>
      <div class="field">
        <span>Motif</span>
        <div class="radios" data-test="fin-motifs">
          <label v-for="m in motifs" :key="m.value" class="radio">
            <RadioButton v-model="form.motif" :value="m.value" :input-id="`fin-motif-${m.value}`" />
            {{ m.label }}
          </label>
        </div>
        <small v-for="m in erreur('motif')" :key="m" class="error">{{ m }}</small>
        <small v-if="piece" class="sy-muted" data-test="fin-piece">
          Pièce à joindre : {{ piece }}.
        </small>
      </div>
      <label class="field">
        <span>Date de fin</span>
        <DatePicker
          v-model="form.date_fin"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :max-date="new Date()"
          :invalid="!!erreur('date_fin').length"
          data-test="fin-date"
        />
        <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
      </label>
      <Message v-if="general" severity="error" :closable="false" data-test="fin-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="fin-enregistrer"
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

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.radios {
  display: flex;
  flex-wrap: wrap;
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
