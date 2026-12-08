<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import TreeSelect from 'primevue/treeselect'

import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import {
  ajouterEngagement,
  ajouterJournalier,
  corrigerEngagement,
  corrigerJournalier,
  fetchDoublons,
  fetchTaches,
  type Engagement,
  type EngagementSaisie,
  type Journalier,
} from '@/features/journaliers/api/journaliers'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { normalise } from '@/features/referentiels/components/tree'
import { identiteDe, identiteSaisie, identiteVide } from '@/features/registres/components/identite'
import IdentiteFields from '@/features/registres/components/IdentiteFields.vue'
import { localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/**
 * One form, three uses (day labourers D1, D2, D4): a new day labourer with their first
 * engagement, the identity of one, or an engagement of theirs, new or corrected. The server
 * checks every rule.
 */
const props = defineProps<{
  mode: 'nouveau' | 'identite' | 'engagement'
  journalier?: Journalier | null
  /** The draft or rejected engagement being corrected. */
  engagement?: Engagement | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [journalier: Journalier, soumis: boolean] }>()

const auth = useAuthStore()

const vide = () => ({
  unite: null as number | null,
  tache: '',
  date_debut: null as Date | null,
  date_fin: null as Date | null,
  taux: null as number | null,
})
const form = reactive(vide())
const personne = ref(identiteVide())
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref<'brouillon' | 'soumettre' | null>(null)
const formulaire = ref<HTMLFormElement | null>(null)

const titre = computed(() => {
  if (props.mode === 'nouveau') return 'Ajouter un journalier'
  if (props.mode === 'identite') return "Corriger l'identité"
  return props.engagement ? "Corriger l'engagement" : 'Ajouter un engagement'
})
const avecIdentite = computed(() => props.mode !== 'engagement')
const avecEngagement = computed(() => props.mode !== 'identite')
/** Only the phone and email still change (D5). */
const identiteFixe = computed(
  () =>
    props.mode === 'identite' &&
    !!props.journalier?.identite_fixe &&
    !auth.can('journaliers.corriger_identite'),
)
/** Only the author submits (validation workflow D7). */
const peutSoumettre = computed(
  () => !props.engagement?.operation || props.engagement.operation.auteur === auth.user?.id,
)

const unites = ref<NoeudUnite[]>([])
const taches = ref<string[]>([])
const tachesProposees = ref<string[]>([])

watch(
  visible,
  (open) => {
    if (!open) return
    const { journalier: j, engagement } = props
    Object.assign(form, vide())
    personne.value = j && props.mode === 'identite' ? identiteDe(j) : identiteVide()
    if (engagement && props.mode === 'engagement') {
      Object.assign(form, {
        unite: engagement.unite,
        tache: engagement.tache,
        date_debut: parseDate(engagement.date_debut),
        date_fin: parseDate(engagement.date_fin),
        taux: engagement.taux ? Number(engagement.taux) : null,
      })
    }
    errors.value = {}
    general.value = null
    if (avecEngagement.value) {
      fetchTaches()
        .then((liste) => (taches.value = liste))
        .catch(() => (taches.value = []))
    }
  },
  { immediate: true },
)

// The services open on the first day (D2).
watch(
  () => [visible.value && avecEngagement.value, form.date_debut?.getTime()] as const,
  async ([actif]) => {
    if (!actif) return
    const date = localDate(form.date_debut ?? new Date())
    try {
      unites.value = arbreUnites(await fetchUnites({ date }))
    } catch {
      // The list stays as it was; the server checks the service.
    }
  },
  { immediate: true },
)

const uniteSelection = computed({
  get: () => (form.unite ? { [String(form.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : undefined
    form.unite = key ? Number(key) : null
  },
})

function proposerTaches(event: AutoCompleteCompleteEvent) {
  const texte = normalise(event.query)
  tachesProposees.value = taches.value.filter((tache) => normalise(tache).includes(texte))
}

const jour = (date: Date | null) => (date ? localDate(date) : null)

function engagementSaisi(soumettre: boolean): EngagementSaisie {
  return {
    unite: form.unite,
    tache: form.tache.trim(),
    date_debut: jour(form.date_debut),
    date_fin: jour(form.date_fin),
    taux: form.taux === null ? null : form.taux.toFixed(2),
    soumettre,
  }
}

async function enregistrer(soumettre = false) {
  sending.value = soumettre ? 'soumettre' : 'brouillon'
  errors.value = {}
  general.value = null
  try {
    let resultat: Journalier
    if (props.mode === 'nouveau') {
      resultat = await ajouterJournalier(
        identiteSaisie(personne.value, identiteFixe.value),
        engagementSaisi(soumettre),
      )
    } else if (props.mode === 'identite') {
      resultat = await corrigerJournalier(
        props.journalier!.id,
        identiteSaisie(personne.value, identiteFixe.value),
      )
    } else if (props.engagement) {
      resultat = await corrigerEngagement(props.engagement, engagementSaisi(soumettre))
    } else {
      resultat = await ajouterEngagement(props.journalier!.id, engagementSaisi(soumettre))
    }
    visible.value = false
    emit('enregistre', resultat, soumettre)
  } catch (e) {
    if (e instanceof ApiError && Object.keys(e.fieldErrors).length) errors.value = e.fieldErrors
    else general.value = e instanceof Error ? e.message : String(e)
    // The form scrolls inside the dialog: bring the first refusal into sight.
    await nextTick()
    formulaire.value?.querySelector('.error, .refus')?.scrollIntoView?.({ block: 'center' })
  } finally {
    sending.value = null
  }
}

const erreur = (champ: string) => errors.value[champ] ?? []
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="titre"
    :style="{ width: '44rem' }"
    :breakpoints="{ '720px': '95vw' }"
    data-test="journalier-dialog"
  >
    <form ref="formulaire" class="form" @submit.prevent>
      <Message
        v-if="general"
        severity="error"
        :closable="false"
        class="refus"
        data-test="journalier-erreur"
      >
        {{ general }}
      </Message>

      <fieldset v-if="avecIdentite" class="bloc">
        <legend>Identité</legend>
        <IdentiteFields
          v-model="personne"
          registre="journalier"
          :errors="errors"
          :fixe="identiteFixe"
          periode="l'engagement"
          :chercher="mode === 'nouveau' ? fetchDoublons : null"
        >
          <template #fixe>Un engagement est validé ou en cours de validation :</template>
        </IdentiteFields>
      </fieldset>

      <fieldset v-if="avecEngagement" class="bloc">
        <legend>Engagement</legend>
        <div class="grille">
          <label class="field">
            <span>Premier jour</span>
            <DatePicker
              v-model="form.date_debut"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              :invalid="!!erreur('date_debut').length"
              data-test="j-debut"
            />
            <small v-for="m in erreur('date_debut')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Dernier jour</span>
            <DatePicker
              v-model="form.date_fin"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              :min-date="form.date_debut ?? undefined"
              :invalid="!!erreur('date_fin').length"
              data-test="j-fin"
            />
            <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Tâche</span>
            <AutoComplete
              v-model="form.tache"
              :suggestions="tachesProposees"
              fluid
              :invalid="!!erreur('tache').length"
              data-test="j-tache"
              @complete="proposerTaches"
            />
            <small v-for="m in erreur('tache')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Service</span>
            <TreeSelect
              v-model="uniteSelection"
              :options="unites"
              selection-mode="single"
              placeholder="Choisir"
              aria-label="Service"
              filter
              :invalid="!!erreur('unite').length"
              data-test="j-unite"
            />
            <small v-for="m in erreur('unite')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Taux journalier en USD</span>
            <InputNumber
              v-model="form.taux"
              locale="fr-FR"
              :min="0"
              :max="99999.99"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              fluid
              :invalid="!!erreur('taux').length"
              data-test="j-taux"
            />
            <small v-for="m in erreur('taux')" :key="m" class="error">{{ m }}</small>
          </label>
        </div>
      </fieldset>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        :label="avecEngagement ? 'Enregistrer le brouillon' : 'Enregistrer'"
        :severity="avecEngagement && peutSoumettre ? 'secondary' : undefined"
        :outlined="avecEngagement && peutSoumettre"
        :loading="sending === 'brouillon'"
        :disabled="!!sending"
        data-test="journalier-enregistrer"
        @click="enregistrer()"
      />
      <Button
        v-if="avecEngagement && peutSoumettre"
        label="Enregistrer et soumettre"
        icon="pi pi-send"
        :loading="sending === 'soumettre'"
        :disabled="!!sending"
        data-test="journalier-soumettre"
        @click="enregistrer(true)"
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

.bloc {
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-md);
  padding: var(--sy-space-2) var(--sy-space-3) var(--sy-space-3);
  margin: 0;
  min-width: 0;
}

.bloc legend {
  padding: 0 var(--sy-space-1);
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

.error {
  color: var(--sy-danger);
}
</style>
