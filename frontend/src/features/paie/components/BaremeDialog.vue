<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'

import {
  corrigerBareme,
  creerBareme,
  type Bareme,
  type BaremeSaisi,
} from '@/features/paie/api/baremes'
import type { RubriquePaie } from '@/features/paie/api/rubriques'
import { fetchGrades, type Grade } from '@/features/referentiels/api/referentiels'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/**
 * A new version of an item's scale, prefilled from the one in force, or the correction of a
 * version (pay scales D10). The grid follows the item's kind: an amount per grade open on the
 * effective date, a rate, IPR brackets, or the two family amounts.
 */
const props = defineProps<{
  rubrique: RubriquePaie
  /** The version corrected; null for a new one. */
  version: Bareme | null
  /** What a new version starts from: the version in force. */
  depart: Bareme | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [version: Bareme] }>()

const genre = computed(() => props.rubrique.genre_bareme)
const titre = computed(() =>
  props.version ? 'Corriger une version du barème' : 'Nouvelle version du barème',
)

const dateEffet = ref<Date | null>(null)
const valeurs = reactive({
  taux: null as number | null,
  enfant: null as number | null,
  epouse: null as number | null,
})
const montants = reactive<Record<number, number | null>>({})
const tranches = ref<{ plafond: number | null; taux: number | null }[]>([])
const grades = ref<Grade[]>([])
const errors = ref<FieldErrors>({})
const topError = ref<string | null>(null)
const saving = ref(false)

const num = (v: string | null | undefined) => (v === null || v === undefined ? null : Number(v))

function reset() {
  const source = props.version ?? props.depart
  errors.value = {}
  topError.value = null
  dateEffet.value = props.version ? parseDate(props.version.date_effet) : null
  valeurs.taux = num(source?.taux)
  valeurs.enfant = num(source?.montant_enfant)
  valeurs.epouse = num(source?.montant_epouse)
  for (const key of Object.keys(montants)) delete montants[Number(key)]
  for (const m of source?.montants ?? []) montants[m.grade] = Number(m.montant)
  tranches.value = (source?.tranches ?? []).map((t) => ({
    plafond: num(t.plafond),
    taux: num(t.taux),
  }))
  if (genre.value === 'tranches_ipr' && !tranches.value.length) {
    tranches.value = [{ plafond: null, taux: null }]
  }
}

/** The grades a version must hold: those open on its date, today until a date is chosen. */
async function loadGrades() {
  if (genre.value !== 'par_grade') return
  const jour = localDate(dateEffet.value ?? new Date())
  try {
    grades.value = await fetchGrades({ date: jour })
  } catch {
    topError.value = 'Les grades n’ont pas pu être chargés.'
  }
}

watch(visible, (open) => {
  if (!open) return
  reset()
  void loadGrades()
})
watch(dateEffet, () => void loadGrades())

function ajouterTranche() {
  tranches.value.splice(tranches.value.length - 1, 0, { plafond: null, taux: null })
}

function retirerTranche(index: number) {
  tranches.value.splice(index, 1)
}

function payload(): BaremeSaisi {
  const data: BaremeSaisi = { date_effet: dateEffet.value ? localDate(dateEffet.value) : null }
  if (!props.version) data.rubrique = props.rubrique.id
  if (genre.value === 'taux') data.taux = valeurs.taux
  if (genre.value === 'allocations') {
    data.montant_enfant = valeurs.enfant
    data.montant_epouse = valeurs.epouse
  }
  if (genre.value === 'par_grade') {
    data.montants = grades.value.map((g) => ({ grade: g.id, montant: montants[g.id] ?? null }))
  }
  if (genre.value === 'tranches_ipr') data.tranches = tranches.value.map((t) => ({ ...t }))
  return data
}

const SUR_LE_CHAMP = [
  'date_effet',
  'taux',
  'montant_enfant',
  'montant_epouse',
  'montants',
  'tranches',
]

async function save() {
  errors.value = {}
  topError.value = null
  saving.value = true
  try {
    const version = props.version
      ? await corrigerBareme(props.version.id, payload())
      : await creerBareme(payload())
    visible.value = false
    emit('enregistre', version)
  } catch (e) {
    if (e instanceof ApiError && e.status === 400) {
      const placed: FieldErrors = {}
      const ailleurs: string[] = []
      for (const [name, messages] of Object.entries(e.fieldErrors)) {
        if (SUR_LE_CHAMP.includes(name)) placed[name] = messages
        else ailleurs.push(...messages)
      }
      errors.value = placed
      topError.value = ailleurs.join(' ') || null
    } else if (e instanceof ApiError && e.status === 403) {
      topError.value = e.message
    } else if (!(e instanceof ApiError && e.status === 401)) {
      topError.value = 'Enregistrement impossible pour le moment. Réessayez dans un instant.'
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="bareme-dialog"
  >
    <form class="form" novalidate @submit.prevent="save">
      <p class="sous-titre" data-test="bareme-rubrique">
        {{ rubrique.code }} — {{ rubrique.libelle }}
      </p>
      <p v-if="!version" class="sy-muted explication">
        La version en vigueur s’applique jusqu’à la veille de la date d’effet ; la nouvelle à partir
        de ce jour.
      </p>

      <Message v-if="topError" severity="error" :closable="false" data-test="bareme-erreur">
        {{ topError }}
      </Message>

      <div class="champ">
        <label for="bareme-date_effet">Date d’effet <span aria-hidden="true">*</span></label>
        <DatePicker
          v-model="dateEffet"
          input-id="bareme-date_effet"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :show-on-focus="false"
          :invalid="Boolean(errors.date_effet)"
          data-test="bareme-date_effet"
        />
        <small v-for="m in errors.date_effet" :key="m" class="erreur" data-test="erreur-date_effet">
          {{ m }}
        </small>
      </div>

      <div v-if="genre === 'taux'" class="champ">
        <label for="bareme-taux">Taux (%) <span aria-hidden="true">*</span></label>
        <InputNumber
          v-model="valeurs.taux"
          input-id="bareme-taux"
          :min-fraction-digits="0"
          :max-fraction-digits="2"
          suffix=" %"
          locale="fr-FR"
          :invalid="Boolean(errors.taux)"
          data-test="bareme-taux"
        />
        <small v-for="m in errors.taux" :key="m" class="erreur" data-test="erreur-taux">
          {{ m }}
        </small>
      </div>

      <template v-if="genre === 'allocations'">
        <div class="champ">
          <label for="bareme-enfant"
            >Par enfant à charge (USD) <span aria-hidden="true">*</span></label
          >
          <InputNumber
            v-model="valeurs.enfant"
            input-id="bareme-enfant"
            :max-fraction-digits="2"
            locale="fr-FR"
            :invalid="Boolean(errors.montant_enfant)"
            data-test="bareme-enfant"
          />
          <small v-for="m in errors.montant_enfant" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="bareme-epouse">Pour l’épouse (USD) <span aria-hidden="true">*</span></label>
          <InputNumber
            v-model="valeurs.epouse"
            input-id="bareme-epouse"
            :max-fraction-digits="2"
            locale="fr-FR"
            :invalid="Boolean(errors.montant_epouse)"
            data-test="bareme-epouse"
          />
          <small v-for="m in errors.montant_epouse" :key="m" class="erreur">{{ m }}</small>
        </div>
      </template>

      <div v-if="genre === 'par_grade'" class="champ">
        <span class="label">Montant par grade (USD)</span>
        <small class="sy-muted aide"
          >Les grades ouverts à la date d’effet, chacun obligatoire.</small
        >
        <table class="grille" data-test="bareme-grades">
          <tbody>
            <tr v-for="g in grades" :key="g.id">
              <th scope="row">
                <label :for="`bareme-grade-${g.id}`">
                  <span class="sy-num">{{ g.code }}</span>
                  <span class="sy-muted nom">{{ g.nom }}</span>
                </label>
              </th>
              <td>
                <InputNumber
                  v-model="montants[g.id]"
                  :input-id="`bareme-grade-${g.id}`"
                  :max-fraction-digits="2"
                  locale="fr-FR"
                  :data-test="`bareme-grade-${g.code}`"
                />
              </td>
            </tr>
          </tbody>
        </table>
        <small v-for="m in errors.montants" :key="m" class="erreur" data-test="erreur-montants">
          {{ m }}
        </small>
      </div>

      <div v-if="genre === 'tranches_ipr'" class="champ">
        <span class="label">Tranches de l’IPR</span>
        <small class="sy-muted aide">
          Le taux de la tranche où tombe le salaire de base s’applique à tout le salaire de base. La
          dernière tranche n’a pas de plafond.
        </small>
        <table class="grille" data-test="bareme-tranches">
          <thead>
            <tr>
              <th scope="col">Tranche</th>
              <th scope="col">Plafond (USD)</th>
              <th scope="col">Taux (%)</th>
              <th scope="col"><span class="sr-only">Retirer</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(t, i) in tranches" :key="i" data-test="tranche">
              <td class="sy-num">{{ i + 1 }}</td>
              <td>
                <span v-if="i === tranches.length - 1" class="sy-muted">au-delà</span>
                <InputNumber
                  v-else
                  v-model="t.plafond"
                  :max-fraction-digits="2"
                  locale="fr-FR"
                  :aria-label="`Plafond de la tranche ${i + 1}`"
                  data-test="tranche-plafond"
                />
              </td>
              <td>
                <InputNumber
                  v-model="t.taux"
                  :max-fraction-digits="2"
                  locale="fr-FR"
                  :aria-label="`Taux de la tranche ${i + 1}`"
                  data-test="tranche-taux"
                />
              </td>
              <td>
                <Button
                  v-if="i < tranches.length - 1"
                  type="button"
                  icon="pi pi-trash"
                  text
                  severity="secondary"
                  :aria-label="`Retirer la tranche ${i + 1}`"
                  data-test="tranche-retirer"
                  @click="retirerTranche(i)"
                />
              </td>
            </tr>
          </tbody>
        </table>
        <Button
          type="button"
          label="Ajouter une tranche"
          icon="pi pi-plus"
          text
          class="ajouter-tranche"
          data-test="tranche-ajouter"
          @click="ajouterTranche"
        />
        <small v-for="m in errors.tranches" :key="m" class="erreur" data-test="erreur-tranches">
          {{ m }}
        </small>
      </div>

      <div class="actions">
        <Button
          type="button"
          label="Annuler"
          severity="secondary"
          text
          data-test="bareme-annuler"
          @click="visible = false"
        />
        <Button
          type="submit"
          label="Enregistrer"
          icon="pi pi-check"
          :loading="saving"
          data-test="bareme-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.sous-titre {
  margin: 0;
  font-weight: 600;
}

.explication {
  margin: 0;
  font-size: 0.85rem;
}

.champ {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.champ label,
.label {
  font-size: 0.85rem;
  font-weight: 500;
}

.champ > :deep(.p-inputnumber),
.champ > :deep(.p-datepicker) {
  width: 100%;
}

.aide {
  font-size: 0.8rem;
}

.erreur {
  color: var(--p-red-500, #d33);
  font-size: 0.8rem;
}

.grille {
  width: 100%;
  border-collapse: collapse;
}

.grille th,
.grille td {
  padding: var(--sy-space-1) var(--sy-space-2) var(--sy-space-1) 0;
  text-align: left;
  vertical-align: middle;
  font-weight: normal;
}

.grille thead th {
  font-size: 0.8rem;
}

.grille th label {
  display: flex;
  flex-direction: column;
  font-weight: normal;
}

.grille .nom {
  font-size: 0.8rem;
}

.grille :deep(.p-inputnumber input) {
  width: 100%;
}

.ajouter-tranche {
  align-self: flex-start;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-2);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
</style>
