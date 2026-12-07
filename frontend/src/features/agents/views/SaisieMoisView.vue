<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import TreeSelect from 'primevue/treeselect'
import { useToast } from 'primevue/usetoast'

import {
  fetchGrilleMois,
  saisirMois,
  type GrilleMois,
  type RefusSaisie,
} from '@/features/agents/api/absencesPaie'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { messagesErreur } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { decalerMois, formatDate, localDate, nomMois, parseDate } from '@/shared/utils/dates'
import { ApiError } from '@/shared/utils/http'

/**
 * The « Saisie du mois » grid (days of absence for pay D14 to D18): one row per agent of a
 * service, one column per day. Choose a type, click the days, save: consecutive days become
 * one absence, and all of them are submitted together, or none.
 */
const route = useRoute()
const toast = useToast()
const validations = useValidationsStore()

const moisInitial = typeof route.query.mois === 'string' ? route.query.mois : null
const mois = ref<string>(moisInitial ?? localDate(new Date()).slice(0, 7))
const unite = ref<number | null>(null)
const unites = ref<NoeudUnite[]>([])
const grille = ref<GrilleMois | null>(null)
const type = ref<number | null>(null)
/** The clicked days, « agent|date ». */
const choisis = ref(new Set<string>())
const loading = ref(false)
const saving = ref(false)
const error = ref<string | null>(null)
const erreurs = ref<string[]>([])
const refus = ref<RefusSaisie[]>([])
let latest = 0

async function charger() {
  if (!unite.value) {
    grille.value = null
    return
  }
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchGrilleMois(mois.value, unite.value)
    if (call !== latest) return
    grille.value = data
    if (!data.types.some((t) => t.id === type.value)) type.value = null
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}

onMounted(async () => {
  try {
    unites.value = arbreUnites(await fetchUnites())
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
})

const uniteSelection = computed({
  get: () => (unite.value ? { [String(unite.value)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : null
    unite.value = key ? Number(key) : null
    void charger()
  },
})

function decaler(pas: number) {
  mois.value = decalerMois(mois.value, pas)
  void charger()
}

const INITIALES = ['D', 'L', 'M', 'M', 'J', 'V', 'S']

/** The month's days; Sundays and holidays cannot be clicked. */
const jours = computed(() => {
  const g = grille.value
  if (!g) return []
  const feries = new Map(g.jours_feries.map((f) => [f.date, f.nom]))
  const rows = []
  const d = parseDate(`${g.mois}-01`)!
  for (const m = d.getMonth(); d.getMonth() === m; d.setDate(d.getDate() + 1)) {
    const date = localDate(d)
    rows.push({
      date,
      numero: d.getDate(),
      initiale: INITIALES[d.getDay()]!,
      repos: feries.get(date) ?? (d.getDay() === 0 ? 'Dimanche' : null),
    })
  }
  return rows
})

/** Each agent's cells: the absence already recorded on the day, if any. */
const lignes = computed(() =>
  (grille.value?.agents ?? []).map((a) => ({
    ...a,
    cases: jours.value.map((j) => ({
      ...j,
      cle: `${a.id}|${j.date}`,
      absence: a.absences.find((r) => r.date_debut <= j.date && j.date <= r.fin_effective) ?? null,
    })),
  })),
)

function basculer(cle: string) {
  if (!choisis.value.delete(cle)) choisis.value.add(cle)
}

function effacer() {
  choisis.value.clear()
  erreurs.value = []
  refus.value = []
}

const agentsChoisis = computed(() => {
  const parAgent = new Map<number, string[]>()
  for (const cle of choisis.value) {
    const [agent, jour] = cle.split('|') as [string, string]
    parAgent.set(Number(agent), [...(parAgent.get(Number(agent)) ?? []), jour])
  }
  return [...parAgent].map(([agent, j]) => ({ agent, jours: j.sort() }))
})

const compte = computed(() => {
  const n = choisis.value.size
  const a = agentsChoisis.value.length
  if (!n) return 'Aucun jour choisi.'
  return `${n} jour${n > 1 ? 's' : ''} pour ${a} agent${a > 1 ? 's' : ''}`
})

async function enregistrer() {
  if (!type.value || !choisis.value.size) return
  saving.value = true
  erreurs.value = []
  refus.value = []
  try {
    const { absences: n } = await saisirMois(mois.value, type.value, agentsChoisis.value)
    const valide = grille.value?.types.find((t) => t.id === type.value)?.avec_validation === false
    const s = n > 1 ? 's' : ''
    toast.add({
      severity: 'success',
      summary: valide
        ? `${n} absence${s} enregistrée${s}.`
        : `${n} absence${s} soumise${s} à validation.`,
      life: 4000,
    })
    effacer()
    void validations.rafraichir()
    await charger()
  } catch (e) {
    const body = e instanceof ApiError ? (e.body as { agents?: RefusSaisie[] } | undefined) : null
    if (body?.agents) refus.value = body.agents
    else erreurs.value = messagesErreur(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="page">
    <RouterLink :to="{ name: 'agents-absences-paie', query: { mois } }" class="retour">
      <i class="pi pi-arrow-left" aria-hidden="true" /> Absences pour la paie
    </RouterLink>
    <div class="toolbar">
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Choisir un service"
        aria-label="Service"
        filter
        :disabled="choisis.size > 0"
        class="filtre"
        data-test="saisie-unite"
      />
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          :disabled="choisis.size > 0"
          data-test="saisie-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="saisie-mois">{{ nomMois(mois) }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          :disabled="choisis.size > 0"
          data-test="saisie-suivant"
          @click="decaler(1)"
        />
      </div>
      <Select
        v-model="type"
        :options="grille?.types ?? []"
        option-label="nom"
        option-value="id"
        placeholder="Type d'absence"
        aria-label="Type d'absence"
        :disabled="!grille"
        class="filtre"
        data-test="saisie-type"
      >
        <template #option="{ option }">
          <span>
            {{ option.nom }} <span class="sy-muted">· {{ option.effet_paie_libelle }}</span>
          </span>
        </template>
      </Select>
      <div class="actions">
        <span class="sy-muted" aria-live="polite" data-test="saisie-compte">{{ compte }}</span>
        <Button
          v-if="choisis.size"
          label="Tout effacer"
          severity="secondary"
          text
          :disabled="saving"
          data-test="saisie-effacer"
          @click="effacer"
        />
        <Button
          label="Enregistrer et soumettre"
          icon="pi pi-send"
          :loading="saving"
          :disabled="!type || !choisis.size"
          data-test="saisie-enregistrer"
          @click="enregistrer"
        />
      </div>
    </div>

    <p class="sy-muted note">
      Choisissez un type, puis cliquez sur les jours d'absence. Des jours qui se suivent forment une
      seule absence ; un dimanche ou un jour férié entre deux jours ne les sépare pas. Un type qui
      exige une pièce, la maladie, la maternité et le congé annuel se saisissent sur la fiche de
      l'agent.
    </p>
    <Message
      v-if="grille?.releve_soumis"
      severity="info"
      :closable="false"
      data-test="saisie-correction"
    >
      Le relevé de ce mois est déjà soumis : une fois validés, ces jours arriveront en correction
      dans le suivant.
    </Message>
    <Message v-if="error" severity="error" :closable="false">
      La grille n'a pas pu être chargée : {{ error }}
    </Message>
    <Message
      v-for="m in erreurs"
      :key="m"
      severity="error"
      :closable="false"
      data-test="saisie-erreur"
    >
      {{ m }}
    </Message>
    <Message v-if="refus.length" severity="error" :closable="false" data-test="saisie-refus">
      Rien n'a été enregistré. À corriger :
      <ul class="refus">
        <li v-for="r in refus" :key="r.agent">
          <strong>{{ r.nom }}</strong> : {{ r.erreurs.join(' ') }}
        </li>
      </ul>
    </Message>

    <p v-if="!unite" class="sy-muted" data-test="saisie-sans-service">
      Choisissez un service pour afficher ses agents.
    </p>
    <p v-else-if="loading && !grille" class="sy-muted">Chargement…</p>
    <p v-else-if="grille && !lignes.length" class="sy-muted">
      Aucun agent en service dans ce service ce mois-ci.
    </p>
    <div v-else-if="grille" class="sy-card grille-wrap" :class="{ chargement: loading }">
      <table class="grille" data-test="saisie-grille">
        <thead>
          <tr>
            <th scope="col" class="agent">Agent</th>
            <th
              v-for="j in jours"
              :key="j.date"
              scope="col"
              class="jour"
              :class="{ repos: j.repos }"
              :title="j.repos ?? undefined"
            >
              <span class="initiale">{{ j.initiale }}</span>
              <span class="sy-num">{{ j.numero }}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="a in lignes"
            :key="a.id"
            :class="{ refuse: refus.some((r) => r.agent === a.id) }"
          >
            <th scope="row" class="agent">
              <span class="nom" :title="a.nom">{{ a.nom }}</span>
              <span class="sy-muted matricule">{{ a.matricule }}</span>
            </th>
            <td
              v-for="c in a.cases"
              :key="c.date"
              :class="{
                repos: c.repos,
                prise: c.absence,
                attente: c.absence && c.absence.statut !== 'validee',
              }"
              :title="
                c.absence
                  ? `${c.absence.type_nom} du ${formatDate(c.absence.date_debut)} au ${formatDate(c.absence.fin_effective)}`
                  : (c.repos ?? undefined)
              "
            >
              <button
                v-if="!c.absence && !c.repos"
                type="button"
                class="case"
                :class="{ choisi: choisis.has(c.cle) }"
                :aria-pressed="choisis.has(c.cle)"
                :aria-label="`${a.nom}, ${formatDate(c.date)}`"
                :disabled="saving || loading"
                :data-test="`case-${a.id}-${c.date}`"
                @click="basculer(c.cle)"
              >
                <i v-if="choisis.has(c.cle)" class="pi pi-check" aria-hidden="true" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <ul v-if="lignes.length" class="legende" aria-label="Légende">
      <li><span class="carre choisi" /> Jour choisi</li>
      <li><span class="carre prise" /> Absence validée</li>
      <li><span class="carre prise attente" /> Brouillon ou en attente de validation</li>
      <li><span class="carre repos" /> Dimanche ou jour férié</li>
    </ul>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.retour {
  align-self: flex-start;
}

.toolbar,
.actions,
.legende {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
}

.actions {
  margin-left: auto;
}

.filtre {
  min-width: 11rem;
  max-width: 18rem;
}

.mois {
  display: flex;
  align-items: center;
  gap: var(--sy-space-1);
}

.titre-mois {
  min-width: 9rem;
  text-align: center;
  font-weight: 600;
  text-transform: capitalize;
}

.note {
  margin: 0;
}

.refus {
  margin: var(--sy-space-1) 0 0;
  padding-left: 1.25rem;
}

.grille-wrap {
  overflow-x: auto;
  padding: 0;
}

.chargement {
  opacity: 0.6;
}

.grille {
  border-collapse: collapse;
  font-size: 0.8rem;
}

.grille th,
.grille td {
  border: 1px solid var(--sy-border);
}

.agent {
  position: sticky;
  left: 0;
  z-index: 1;
  min-width: 12rem;
  max-width: 16rem;
  padding: var(--sy-space-1) var(--sy-space-2);
  background: var(--sy-surface);
  font-weight: normal;
  text-align: left;
}

.refuse .agent {
  box-shadow: inset 3px 0 0 var(--p-red-500);
}

.nom,
.matricule {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nom {
  font-weight: 600;
}

.matricule {
  font-size: 0.75rem;
}

.jour {
  width: 1.9rem;
  min-width: 1.9rem;
  padding: 2px 0;
  font-weight: normal;
  text-align: center;
}

.jour span {
  display: block;
}

.initiale {
  color: var(--sy-muted);
  font-size: 0.7rem;
}

td {
  position: relative;
  height: 2.75rem;
  padding: 0;
}

.case {
  position: absolute;
  inset: 0;
  width: 100%;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.case:hover:not(.choisi, :disabled) {
  background: var(--sy-surface-3);
}

.case:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}

.choisi {
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
}

.repos {
  background: var(--sy-surface-3);
}

.prise {
  background: var(--sy-violet);
}

.prise.attente {
  background: repeating-linear-gradient(45deg, var(--sy-violet) 0 3px, transparent 3px 7px);
}

.legende {
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 0.85rem;
}

.legende li {
  display: flex;
  align-items: center;
  gap: var(--sy-space-1);
}

.carre {
  display: inline-block;
  width: 1rem;
  height: 1rem;
  border: 1px solid var(--sy-border);
  border-radius: 2px;
}

@media (max-width: 640px) {
  .agent {
    min-width: 8.5rem;
    max-width: 8.5rem;
  }

  .actions {
    margin-left: 0;
  }
}
</style>
