<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  ajouterClassement,
  corrigerClassement,
  type ClassementHistorique,
  type ClassementPrecedent,
  type ClassementSaisie,
} from '@/features/agents/api/classements'
import { echelonsOfferts, gradesOfferts, type Grille } from '@/features/agents/components/carriere'
import {
  fetchCategories,
  fetchEchelons,
  fetchGrades,
} from '@/features/referentiels/api/referentiels'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, messagesHorsChamps, type FieldErrors } from '@/shared/utils/http'

/**
 * Records a promotion or an échelon advancement, or corrects one while it is a draft or
 * rejected (promotions D2, D13, D14). Only échelons open on the effective date and above
 * the previous classification are offered; the server checks every rule and its
 * messages show under each field.
 */
const props = defineProps<{
  agentId: number
  /** The row being corrected, or null for a new change. */
  classement: ClassementHistorique | null
  /** The classification the change follows. */
  precedent: ClassementPrecedent | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [classement: ClassementHistorique] }>()

const grille = ref<Grille | null>(null)
const grilleErreur = ref<string | null>(null)

const form = reactive({
  grade: null as number | null,
  echelon: null as number | null,
  date_effet: null as Date | null,
  reference_decision: '',
  date_decision: null as Date | null,
})
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref(false)

const correction = computed(() => props.classement !== null)
const jour = computed(() => (form.date_effet ? localDate(form.date_effet) : localDate(new Date())))

const echelons = computed(() =>
  grille.value ? echelonsOfferts(grille.value, props.precedent?.echelon ?? null, jour.value) : [],
)
const grades = computed(() => (grille.value ? gradesOfferts(grille.value, echelons.value) : []))
const echelonsDuGrade = computed(() => echelons.value.filter((e) => e.grade === form.grade))
/** A grade change is a promotion: its decision is required (promotions D4). A grade
 * replaced at a date keeps its code, so its new grid is the same grade (promotions D2). */
const promotion = computed(() => {
  const grade = grille.value?.grades.find((g) => g.id === form.grade)
  return !!grade && !!props.precedent && grade.code !== props.precedent.grade_code
})

async function chargerGrille() {
  if (grille.value) return
  try {
    const [categories, gradesRows, echelonsRows] = await Promise.all([
      fetchCategories({ toutes: true }),
      fetchGrades({ toutes: true }),
      fetchEchelons({ toutes: true }),
    ])
    grille.value = { categories, grades: gradesRows, echelons: echelonsRows }
  } catch (e) {
    grilleErreur.value = e instanceof Error ? e.message : String(e)
  }
}

watch(visible, async (open) => {
  if (!open) return
  const c = props.classement
  form.grade = c?.grade ?? null
  form.echelon = c?.echelon ?? null
  form.date_effet = parseDate(c?.date_effet)
  form.reference_decision = c?.reference_decision ?? ''
  form.date_decision = parseDate(c?.date_decision)
  errors.value = {}
  general.value = null
  await chargerGrille()
})

// A grade or a date that no longer offers the chosen échelon clears it.
watch([() => form.grade, echelons], () => {
  if (!grille.value) return
  if (form.echelon !== null && !echelonsDuGrade.value.some((e) => e.id === form.echelon)) {
    form.echelon = null
  }
})

function saisie(): ClassementSaisie {
  return {
    echelon: form.echelon,
    date_effet: form.date_effet ? localDate(form.date_effet) : null,
    reference_decision: form.reference_decision.trim(),
    date_decision: form.date_decision ? localDate(form.date_decision) : null,
  }
}

async function enregistrer() {
  sending.value = true
  errors.value = {}
  general.value = null
  try {
    const row = props.classement
      ? await corrigerClassement(props.agentId, props.classement.id, saisie())
      : await ajouterClassement(props.agentId, saisie())
    visible.value = false
    emit('enregistre', row)
  } catch (e) {
    if (e instanceof ApiError) {
      const { agent, __all__: tous, ...champs } = e.fieldErrors
      errors.value = champs
      const message = [...(agent ?? []), ...(tous ?? []), ...messagesHorsChamps(e)].join(' ')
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
    :header="correction ? 'Corriger le classement' : 'Nouveau classement'"
    :style="{ width: '38rem' }"
    :breakpoints="{ '640px': '95vw' }"
    data-test="classement-dialog"
  >
    <form class="form" @submit.prevent="enregistrer">
      <p class="sy-muted">
        Une promotion change le grade, un avancement l'échelon dans le même grade. Le nouveau
        classement entre en vigueur à sa date d'effet une fois validé, la décision jointe.
      </p>
      <p v-if="precedent" class="actuel" data-test="classement-precedent">
        Classement précédent :
        <strong>{{ precedent.grade_code }} — {{ precedent.grade_nom }}</strong
        >, échelon {{ precedent.echelon_numero }}, depuis le {{ formatDate(precedent.date_effet) }}
      </p>
      <Message v-if="grilleErreur" severity="error" :closable="false">
        La grille de classification n'a pas pu être chargée : {{ grilleErreur }}
      </Message>
      <div class="grille">
        <label class="field">
          <span>Date d'effet</span>
          <DatePicker
            v-model="form.date_effet"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="!!erreur('date_effet').length"
            data-test="c-date-effet"
          />
          <small v-for="m in erreur('date_effet')" :key="m" class="error">{{ m }}</small>
        </label>
        <span />
        <label class="field">
          <span>Grade</span>
          <Select
            v-model="form.grade"
            :options="grades"
            option-value="id"
            :option-label="(g) => `${g.code} — ${g.nom}`"
            placeholder="Choisir un grade"
            empty-message="Aucun grade supérieur ouvert à cette date"
            data-test="c-grade"
          />
        </label>
        <label class="field">
          <span>Échelon</span>
          <Select
            v-model="form.echelon"
            :options="echelonsDuGrade"
            option-value="id"
            :option-label="(e) => `Échelon ${e.numero}`"
            :disabled="form.grade === null"
            placeholder="Choisir un échelon"
            :invalid="!!erreur('echelon').length"
            data-test="c-echelon"
          />
          <small v-for="m in erreur('echelon')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>
            Référence de la décision
            <em v-if="promotion" class="requis" data-test="c-decision-requise">(obligatoire)</em>
          </span>
          <InputText
            v-model="form.reference_decision"
            :invalid="!!erreur('reference_decision').length"
            data-test="c-reference"
          />
          <small v-for="m in erreur('reference_decision')" :key="m" class="error">{{ m }}</small>
        </label>
        <label class="field">
          <span>
            Date de la décision
            <em v-if="promotion" class="requis">(obligatoire)</em>
          </span>
          <DatePicker
            v-model="form.date_decision"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :max-date="new Date()"
            :invalid="!!erreur('date_decision').length"
            data-test="c-date-decision"
          />
          <small v-for="m in erreur('date_decision')" :key="m" class="error">{{ m }}</small>
        </label>
      </div>
      <Message v-if="general" severity="error" :closable="false" data-test="classement-erreur">
        {{ general }}
      </Message>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        label="Enregistrer"
        icon="pi pi-check"
        :loading="sending"
        data-test="classement-enregistrer"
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

.requis {
  color: var(--sy-muted);
  font-style: normal;
  font-size: 0.85em;
}

.error {
  color: var(--sy-danger);
}
</style>
