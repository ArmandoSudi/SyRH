<script setup lang="ts">
import { ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import DatePicker from 'primevue/datepicker'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'

import type { Doublon, Registre } from '@/features/registres/api/registres'
import type { IdentiteForm } from '@/features/registres/components/identite'
import { formatDate, localDate } from '@/shared/utils/dates'
import type { FieldErrors } from '@/shared/utils/http'

/**
 * The identity and contact details of an intern or a day labourer. For a new one, the people
 * already registered with the same name and birth date are shown (interns D4).
 */
const props = defineProps<{
  registre: Registre
  errors: FieldErrors
  /** Only the phone and email still change (interns D5). */
  fixe: boolean
  /** « le stage », « l'engagement ». */
  periode: string
  /** Looks for duplicates; null when the person is already registered. */
  chercher: ((nom: string, naissance: string) => Promise<Doublon[]>) | null
}>()
const form = defineModel<IdentiteForm>({ required: true })

const SEXES = [
  { value: 'F', label: 'Féminin' },
  { value: 'M', label: 'Masculin' },
]
const erreur = (champ: string) => props.errors[champ] ?? []

const doublons = ref<Doublon[]>([])
let recherche = 0
async function chercherDoublons() {
  const call = ++recherche
  const { nom, date_naissance } = form.value
  if (!props.chercher || !nom.trim() || !date_naissance) {
    doublons.value = []
    return
  }
  try {
    const rows = await props.chercher(nom.trim(), localDate(date_naissance))
    if (call === recherche) doublons.value = rows
  } catch {
    if (call === recherche) doublons.value = []
  }
}
let timer: ReturnType<typeof setTimeout> | undefined
watch(
  () => [form.value.nom, form.value.date_naissance],
  () => {
    clearTimeout(timer)
    timer = setTimeout(() => void chercherDoublons(), 300)
  },
)
</script>

<template>
  <div>
    <p v-if="fixe" class="sy-muted note" data-test="identite-fixe">
      <slot name="fixe" /> seuls le Chef de service et la Direction RH corrigent l'identité. Le
      téléphone et le courriel restent modifiables.
    </p>
    <div class="grille">
      <label
        v-for="[cle, libelle] in [
          ['nom', 'Nom'],
          ['postnom', 'Postnom (facultatif)'],
          ['prenom', 'Prénom (facultatif)'],
        ] as const"
        :key="cle"
        class="field"
      >
        <span>{{ libelle }}</span>
        <InputText
          v-model="form[cle]"
          maxlength="100"
          :disabled="fixe"
          :invalid="!!erreur(cle).length"
          :data-test="`s-${cle}`"
        />
        <small v-for="m in erreur(cle)" :key="m" class="error">{{ m }}</small>
      </label>
      <label class="field">
        <span>Sexe</span>
        <Select
          v-model="form.sexe"
          :options="SEXES"
          option-label="label"
          option-value="value"
          placeholder="Choisir"
          aria-label="Sexe"
          :disabled="fixe"
          :invalid="!!erreur('sexe').length"
          data-test="s-sexe"
        />
        <small v-for="m in erreur('sexe')" :key="m" class="error">{{ m }}</small>
      </label>
      <label class="field">
        <span>Date de naissance</span>
        <DatePicker
          v-model="form.date_naissance"
          date-format="dd/mm/yy"
          show-icon
          icon-display="input"
          :max-date="new Date()"
          :disabled="fixe"
          :invalid="!!erreur('date_naissance').length"
          data-test="s-naissance"
        />
        <small v-for="m in erreur('date_naissance')" :key="m" class="error">{{ m }}</small>
      </label>
      <label
        v-for="[cle, libelle] in [
          ['lieu_naissance', 'Lieu de naissance'],
          ['nationalite', 'Nationalité'],
        ] as const"
        :key="cle"
        class="field"
      >
        <span>{{ libelle }}</span>
        <InputText
          v-model="form[cle]"
          :disabled="fixe"
          :invalid="!!erreur(cle).length"
          :data-test="`s-${cle}`"
        />
        <small v-for="m in erreur(cle)" :key="m" class="error">{{ m }}</small>
      </label>
      <label
        v-for="[cle, libelle] in [
          ['telephone', 'Téléphone (facultatif)'],
          ['courriel', 'Courriel (facultatif)'],
        ] as const"
        :key="cle"
        class="field"
      >
        <span>{{ libelle }}</span>
        <InputText v-model="form[cle]" :invalid="!!erreur(cle).length" :data-test="`s-${cle}`" />
        <small v-for="m in erreur(cle)" :key="m" class="error">{{ m }}</small>
      </label>
    </div>
    <Message
      v-if="doublons.length"
      severity="warn"
      :closable="false"
      class="doublons"
      :data-test="`${registre}-doublons`"
    >
      Déjà au registre avec ce nom et cette date de naissance. S'il s'agit de la même personne,
      ajoutez {{ periode }} sur sa fiche.
      <RouterLink
        v-for="d in doublons"
        :key="d.id"
        :to="{ name: `${registre}s-fiche`, params: { id: d.id } }"
        class="doublon"
      >
        {{ d.nom }}, né(e) le {{ formatDate(d.date_naissance) }} à {{ d.lieu_naissance }}
      </RouterLink>
    </Message>
  </div>
</template>

<style scoped>
.note {
  margin: 0 0 var(--sy-space-3);
}

.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr));
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  min-width: 0;
}

.doublons {
  margin-top: var(--sy-space-3);
}

.doublon {
  display: block;
  margin-top: var(--sy-space-1);
  color: inherit;
  font-weight: 600;
}

.error {
  color: var(--sy-danger);
}
</style>
