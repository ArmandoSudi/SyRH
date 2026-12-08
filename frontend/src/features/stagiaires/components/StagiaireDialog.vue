<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import TreeSelect from 'primevue/treeselect'

import { searchAgents, type AgentResume } from '@/features/agents/api/agents'
import { agentLibelle } from '@/features/agents/components/documents'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import {
  fetchTypesStage,
  fetchUnites,
  type TypeStage,
} from '@/features/referentiels/api/referentiels'
import { normalise } from '@/features/referentiels/components/tree'
import {
  ajouterStage,
  ajouterStagiaire,
  corrigerStage,
  corrigerStagiaire,
  fetchDoublons,
  fetchEtablissements,
  type Doublon,
  type Identite,
  type Stage,
  type StageSaisie,
  type Stagiaire,
} from '@/features/stagiaires/api/stagiaires'
import { formatDate, localDate, parseDate } from '@/shared/utils/dates'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/**
 * One form, three uses (interns D1, D2, D5): a new intern with their first internship, the
 * identity of an intern, or an internship of theirs, new or corrected. A new intern with the
 * name and birth date of a registered one shows that one first (D4). The server checks every
 * rule.
 */
const props = defineProps<{
  mode: 'nouveau' | 'identite' | 'stage'
  stagiaire?: Stagiaire | null
  /** The draft or rejected internship being corrected. */
  stage?: Stage | null
}>()

const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ enregistre: [stagiaire: Stagiaire, soumis: boolean] }>()

const auth = useAuthStore()

const SEXES = [
  { value: 'F', label: 'Féminin' },
  { value: 'M', label: 'Masculin' },
]

const vide = () => ({
  nom: '',
  postnom: '',
  prenom: '',
  sexe: '' as Identite['sexe'],
  date_naissance: null as Date | null,
  lieu_naissance: '',
  nationalite: 'Congolaise',
  telephone: '',
  courriel: '',
  type: null as number | null,
  etablissement: '',
  filiere: '',
  unite: null as number | null,
  encadreur: null as AgentResume | string | null,
  date_debut: null as Date | null,
  date_fin: null as Date | null,
  prime: null as number | null,
})
const form = reactive(vide())
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const sending = ref<'brouillon' | 'soumettre' | null>(null)
const formulaire = ref<HTMLFormElement | null>(null)

const titre = computed(() => {
  if (props.mode === 'nouveau') return 'Ajouter un stagiaire'
  if (props.mode === 'identite') return "Corriger l'identité"
  return props.stage ? 'Corriger le stage' : 'Ajouter un stage'
})
const avecIdentite = computed(() => props.mode !== 'stage')
const avecStage = computed(() => props.mode !== 'identite')
/** Only the phone and email still change (D5). */
const identiteFixe = computed(
  () =>
    props.mode === 'identite' &&
    !!props.stagiaire?.identite_fixe &&
    !auth.can('stagiaires.corriger_identite'),
)
/** Only the author submits (validation workflow D7). */
const peutSoumettre = computed(
  () => !props.stage?.operation || props.stage.operation.auteur === auth.user?.id,
)

const doublons = ref<Doublon[]>([])
const types = ref<TypeStage[]>([])
const unites = ref<NoeudUnite[]>([])
const ecoles = ref<string[]>([])
const ecolesProposees = ref<string[]>([])
const agents = ref<AgentResume[]>([])

watch(
  visible,
  (open) => {
    if (!open) return
    const { stagiaire: s, stage } = props
    Object.assign(form, vide())
    if (s && props.mode === 'identite') {
      Object.assign(form, {
        nom: s.nom,
        postnom: s.postnom,
        prenom: s.prenom,
        sexe: s.sexe,
        date_naissance: parseDate(s.date_naissance),
        lieu_naissance: s.lieu_naissance,
        nationalite: s.nationalite,
        telephone: s.telephone ?? '',
        courriel: s.courriel ?? '',
      })
    }
    if (stage && props.mode === 'stage') {
      Object.assign(form, {
        type: stage.type,
        etablissement: stage.etablissement,
        filiere: stage.filiere,
        unite: stage.unite,
        encadreur: { ...stage.encadreur, postnom: '', prenom: '' },
        date_debut: parseDate(stage.date_debut),
        date_fin: parseDate(stage.date_fin),
        prime: stage.prime ? Number(stage.prime) : null,
      })
    }
    errors.value = {}
    general.value = null
    doublons.value = []
    if (avecStage.value) {
      fetchEtablissements()
        .then((noms) => (ecoles.value = noms))
        .catch(() => (ecoles.value = []))
    }
  },
  { immediate: true },
)

// The types and units open on the first day (D2).
watch(
  () => [visible.value && avecStage.value, form.date_debut?.getTime()] as const,
  async ([actif]) => {
    if (!actif) return
    const date = localDate(form.date_debut ?? new Date())
    const [t, u] = await Promise.allSettled([fetchTypesStage({ date }), fetchUnites({ date })])
    if (t.status === 'fulfilled') types.value = t.value
    if (u.status === 'fulfilled') unites.value = arbreUnites(u.value)
  },
  { immediate: true },
)

// D4: the same name and birth date.
let recherche = 0
async function chercherDoublons() {
  const call = ++recherche
  if (props.mode !== 'nouveau' || !form.nom.trim() || !form.date_naissance) {
    doublons.value = []
    return
  }
  try {
    const rows = await fetchDoublons(form.nom.trim(), localDate(form.date_naissance))
    if (call === recherche) doublons.value = rows
  } catch {
    if (call === recherche) doublons.value = []
  }
}
let timer: ReturnType<typeof setTimeout> | undefined
watch(
  () => [form.nom, form.date_naissance],
  () => {
    clearTimeout(timer)
    timer = setTimeout(() => void chercherDoublons(), 300)
  },
)

const uniteSelection = computed({
  get: () => (form.unite ? { [String(form.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : undefined
    form.unite = key ? Number(key) : null
  },
})

function proposerEcoles(event: AutoCompleteCompleteEvent) {
  const texte = normalise(event.query)
  ecolesProposees.value = ecoles.value.filter((nom) => normalise(nom).includes(texte))
}

let demande = 0
async function proposerAgents(event: AutoCompleteCompleteEvent) {
  const call = ++demande
  try {
    const page = await searchAgents({ q: event.query, taille: 20 })
    if (call === demande) agents.value = page.results
  } catch {
    if (call === demande) agents.value = []
  }
}

const jour = (date: Date | null) => (date ? localDate(date) : null)

function identite(): Partial<Identite> {
  const contact = { telephone: form.telephone.trim(), courriel: form.courriel.trim() }
  if (identiteFixe.value) return contact
  return {
    nom: form.nom.trim(),
    postnom: form.postnom.trim(),
    prenom: form.prenom.trim(),
    sexe: form.sexe,
    date_naissance: jour(form.date_naissance),
    lieu_naissance: form.lieu_naissance.trim(),
    nationalite: form.nationalite.trim(),
    ...contact,
  }
}

function stageSaisi(soumettre: boolean): StageSaisie {
  const { encadreur } = form
  return {
    type: form.type,
    etablissement: form.etablissement.trim(),
    filiere: form.filiere.trim(),
    unite: form.unite,
    encadreur: encadreur && typeof encadreur === 'object' ? encadreur.id : null,
    date_debut: jour(form.date_debut),
    date_fin: jour(form.date_fin),
    prime: form.prime === null ? null : form.prime.toFixed(2),
    soumettre,
  }
}

async function enregistrer(soumettre = false) {
  sending.value = soumettre ? 'soumettre' : 'brouillon'
  errors.value = {}
  general.value = null
  try {
    let resultat: Stagiaire
    if (props.mode === 'nouveau') {
      resultat = await ajouterStagiaire(identite(), stageSaisi(soumettre))
    } else if (props.mode === 'identite') {
      resultat = await corrigerStagiaire(props.stagiaire!.id, identite())
    } else if (props.stage) {
      resultat = await corrigerStage(props.stage, stageSaisi(soumettre))
    } else {
      resultat = await ajouterStage(props.stagiaire!.id, stageSaisi(soumettre))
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
    data-test="stagiaire-dialog"
  >
    <form ref="formulaire" class="form" @submit.prevent>
      <Message
        v-if="general"
        severity="error"
        :closable="false"
        class="refus"
        data-test="stagiaire-erreur"
      >
        {{ general }}
      </Message>

      <fieldset v-if="avecIdentite" class="bloc">
        <legend>Identité</legend>
        <p v-if="identiteFixe" class="sy-muted note" data-test="identite-fixe">
          Un stage est validé ou en cours de validation : seuls le Chef de service et la Direction
          RH corrigent l'identité. Le téléphone et le courriel restent modifiables.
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
              :disabled="identiteFixe"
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
              :disabled="identiteFixe"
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
              :disabled="identiteFixe"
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
              :disabled="identiteFixe"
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
            <InputText
              v-model="form[cle]"
              :invalid="!!erreur(cle).length"
              :data-test="`s-${cle}`"
            />
            <small v-for="m in erreur(cle)" :key="m" class="error">{{ m }}</small>
          </label>
        </div>
        <Message
          v-if="doublons.length"
          severity="warn"
          :closable="false"
          class="doublons"
          data-test="stagiaire-doublons"
        >
          Déjà au registre avec ce nom et cette date de naissance. S'il s'agit de la même personne,
          ajoutez le stage sur sa fiche.
          <RouterLink
            v-for="d in doublons"
            :key="d.id"
            :to="{ name: 'stagiaires-fiche', params: { id: d.id } }"
            class="doublon"
          >
            {{ d.nom }}, né(e) le {{ formatDate(d.date_naissance) }} à {{ d.lieu_naissance }}
          </RouterLink>
        </Message>
      </fieldset>

      <fieldset v-if="avecStage" class="bloc">
        <legend>Stage</legend>
        <div class="grille">
          <label class="field">
            <span>Premier jour</span>
            <DatePicker
              v-model="form.date_debut"
              date-format="dd/mm/yy"
              show-icon
              icon-display="input"
              :invalid="!!erreur('date_debut').length"
              data-test="s-debut"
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
              data-test="s-fin"
            />
            <small v-for="m in erreur('date_fin')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Type de stage</span>
            <Select
              v-model="form.type"
              :options="types"
              option-label="nom"
              option-value="id"
              placeholder="Choisir"
              aria-label="Type de stage"
              :invalid="!!erreur('type').length"
              data-test="s-type"
            />
            <small v-for="m in erreur('type')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Établissement</span>
            <AutoComplete
              v-model="form.etablissement"
              :suggestions="ecolesProposees"
              fluid
              :invalid="!!erreur('etablissement').length"
              data-test="s-etablissement"
              @complete="proposerEcoles"
            />
            <small v-for="m in erreur('etablissement')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Filière (facultatif)</span>
            <InputText v-model="form.filiere" maxlength="150" data-test="s-filiere" />
            <small v-for="m in erreur('filiere')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Unité d'accueil</span>
            <TreeSelect
              v-model="uniteSelection"
              :options="unites"
              selection-mode="single"
              placeholder="Choisir"
              aria-label="Unité d'accueil"
              filter
              :invalid="!!erreur('unite').length"
              data-test="s-unite"
            />
            <small v-for="m in erreur('unite')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Encadreur</span>
            <AutoComplete
              v-model="form.encadreur"
              :suggestions="agents"
              :option-label="agentLibelle"
              force-selection
              fluid
              placeholder="Matricule ou nom"
              :invalid="!!erreur('encadreur').length"
              data-test="s-encadreur"
              @complete="proposerAgents"
            />
            <small v-for="m in erreur('encadreur')" :key="m" class="error">{{ m }}</small>
          </label>
          <label class="field">
            <span>Prime mensuelle en USD (facultatif)</span>
            <InputNumber
              v-model="form.prime"
              locale="fr-FR"
              :min="0"
              :max="999999.99"
              :min-fraction-digits="2"
              :max-fraction-digits="2"
              fluid
              :invalid="!!erreur('prime').length"
              data-test="s-prime"
            />
            <small v-for="m in erreur('prime')" :key="m" class="error">{{ m }}</small>
          </label>
        </div>
      </fieldset>
    </form>

    <template #footer>
      <Button label="Annuler" severity="secondary" text @click="visible = false" />
      <Button
        :label="avecStage ? 'Enregistrer le brouillon' : 'Enregistrer'"
        :severity="avecStage && peutSoumettre ? 'secondary' : undefined"
        :outlined="avecStage && peutSoumettre"
        :loading="sending === 'brouillon'"
        :disabled="!!sending"
        data-test="stagiaire-enregistrer"
        @click="enregistrer()"
      />
      <Button
        v-if="avecStage && peutSoumettre"
        label="Enregistrer et soumettre"
        icon="pi pi-send"
        :loading="sending === 'soumettre'"
        :disabled="!!sending"
        data-test="stagiaire-soumettre"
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
