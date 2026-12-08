<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import {
  enregistrerJours,
  exportJoursUrl,
  fetchJours,
  soumettreReleve,
  type LigneGrille,
  type MoisJournaliers,
  type RefusJours,
} from '@/features/journaliers/api/journaliers'
import LignesReleveTable from '@/features/journaliers/components/LignesReleveTable.vue'
import { formatUsd } from '@/features/registres/api/registres'
import { messagesErreur, statutOperationSeverity } from '@/features/validations/components/statuts'
import { useValidationsStore } from '@/features/validations/stores/validations'
import { decalerMois, formatDate, localDate, nomMois, parseDate } from '@/shared/utils/dates'
import { ApiError } from '@/shared/utils/http'

/**
 * « Jours prestés » (day labourers D9 to D14): one row per day labourer, one box per day, saved
 * together; below, the month's statement for pay, live until it is submitted.
 */
const route = useRoute()
const toast = useToast()
const validations = useValidationsStore()

const donnees = ref<MoisJournaliers | null>(null)
const mois = ref<string | null>(typeof route.query.mois === 'string' ? route.query.mois : null)
/** The boxes changed and not saved yet, « journalier|date ». */
const changes = ref(new Map<string, boolean>())
const loading = ref(true)
const saving = ref(false)
const error = ref<string | null>(null)
const erreurs = ref<string[]>([])
const refus = ref<RefusJours[]>([])
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchJours(mois.value)
    if (call !== latest) return
    donnees.value = data
    mois.value = data.mois
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
onMounted(charger)

function decaler(pas: number) {
  if (!mois.value) return
  mois.value = decalerMois(mois.value, pas)
  void charger()
}

const INITIALES = ['D', 'L', 'M', 'M', 'J', 'V', 'S']

/** The month's days; Sundays and holidays are marked but open (D9). */
const jours = computed(() => {
  const d = donnees.value
  if (!d) return []
  const feries = new Map(d.jours_feries.map((f) => [f.date, f.nom]))
  const rows = []
  const jour = parseDate(`${d.mois}-01`)!
  for (const m = jour.getMonth(); jour.getMonth() === m; jour.setDate(jour.getDate() + 1)) {
    const date = localDate(jour)
    rows.push({
      date,
      numero: jour.getDate(),
      initiale: INITIALES[jour.getDay()]!,
      repos: feries.get(date) ?? (jour.getDay() === 0 ? 'Dimanche' : null),
    })
  }
  return rows
})

const centimes = (montant: string) => Math.round(Number(montant) * 100)

/** A day's box: the engagement that pays it, whether it is worked, and whether it can change. */
function casesDe(j: LigneGrille) {
  const aujourdhui = localDate(new Date())
  return jours.value.map((jour) => {
    const cle = `${j.id}|${jour.date}`
    const enregistre = j.engagements.find((e) => e.jours.includes(jour.date))
    const ouvert = j.engagements.find((e) => e.du <= jour.date && jour.date <= e.au)
    const engagement = enregistre ?? ouvert
    return {
      ...jour,
      cle,
      engagement,
      enregistre: !!enregistre,
      preste: changes.value.get(cle) ?? !!enregistre,
      modifiable: !!engagement && !!donnees.value?.peut_saisir,
      ferme:
        jour.date > aujourdhui ||
        !j.engagements.some((e) => e.debut <= jour.date && jour.date <= e.fin),
    }
  })
}
const lignes = computed(() =>
  (donnees.value?.journaliers ?? []).map((j) => {
    const cases = casesDe(j)
    const prestes = cases.filter((c) => c.preste)
    const total = prestes.reduce((somme, c) => somme + centimes(c.engagement!.taux), 0)
    return { ...j, cases, jours: prestes.length, montant: total / 100 }
  }),
)
type Case = ReturnType<typeof casesDe>[number]

function basculer(c: Case) {
  // Back to what is saved: nothing left to save for this day.
  if (changes.value.has(c.cle)) changes.value.delete(c.cle)
  else changes.value.set(c.cle, !c.enregistre)
}

function effacer() {
  changes.value.clear()
  erreurs.value = []
  refus.value = []
}

const compte = computed(() => {
  const n = changes.value.size
  if (!n) return 'Aucun changement.'
  return n > 1 ? `${n} jours changés` : '1 jour changé'
})

async function enregistrer() {
  saving.value = true
  erreurs.value = []
  refus.value = []
  try {
    const changements = [...changes.value].map(([cle, preste]) => {
      const [journalier, jour] = cle.split('|') as [string, string]
      return { journalier: Number(journalier), jour, preste }
    })
    donnees.value = await enregistrerJours(mois.value!, changements)
    effacer()
    toast.add({ severity: 'success', summary: 'Jours prestés enregistrés.', life: 4000 })
  } catch (e) {
    const body = e instanceof ApiError ? (e.body as { journaliers?: RefusJours[] } | undefined) : null // prettier-ignore
    if (body?.journaliers) refus.value = body.journaliers
    else erreurs.value = messagesErreur(e)
  } finally {
    saving.value = false
  }
}

const dialog = ref(false)
const sending = ref(false)
const refusReleve = ref<string[]>([])
function preparer() {
  refusReleve.value = []
  dialog.value = true
}
async function soumettre() {
  sending.value = true
  refusReleve.value = []
  try {
    donnees.value = await soumettreReleve(mois.value!)
    dialog.value = false
    toast.add({ severity: 'success', summary: 'Relevé des journaliers soumis.', life: 4000 })
    void validations.rafraichir()
  } catch (e) {
    refusReleve.value = messagesErreur(e)
  } finally {
    sending.value = false
  }
}
const pluriel = (n: number) => `${n} jour${Math.abs(n) > 1 ? 's' : ''}`
</script>

<template>
  <div class="page">
    <RouterLink :to="{ name: 'journaliers' }" class="retour sy-muted">
      <i class="pi pi-arrow-left" aria-hidden="true" /> Retour aux journaliers
    </RouterLink>
    <div class="toolbar">
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          :disabled="changes.size > 0"
          data-test="jours-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="jours-mois">{{ mois ? nomMois(mois) : '' }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          :disabled="changes.size > 0"
          data-test="jours-suivant"
          @click="decaler(1)"
        />
      </div>
      <div v-if="donnees?.peut_saisir" class="actions">
        <span class="sy-muted" aria-live="polite" data-test="jours-compte">{{ compte }}</span>
        <Button
          v-if="changes.size"
          label="Tout annuler"
          severity="secondary"
          text
          :disabled="saving"
          data-test="jours-effacer"
          @click="effacer"
        />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          :loading="saving"
          :disabled="!changes.size"
          data-test="jours-enregistrer"
          @click="enregistrer"
        />
      </div>
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="jours-erreur">
      La page n'a pas pu être chargée : {{ error }}
    </Message>
    <p v-else-if="!donnees" class="sy-muted">Chargement…</p>
    <template v-else>
      <Message
        v-if="donnees.fige && donnees.peut_saisir"
        severity="info"
        :closable="false"
        data-test="jours-correction"
      >
        Le relevé de ce mois est déjà soumis : un jour changé maintenant arrivera en correction dans
        le relevé suivant.
      </Message>
      <Message v-for="m in erreurs" :key="m" severity="error" :closable="false">{{ m }}</Message>
      <Message v-if="refus.length" severity="error" :closable="false" data-test="jours-refus">
        Rien n'a été enregistré. À corriger :
        <ul class="refus">
          <li v-for="r in refus" :key="r.journalier">
            <strong>{{ r.nom }}</strong> : {{ r.erreurs.join(' ') }}
          </li>
        </ul>
      </Message>

      <p v-if="!lignes.length" class="sy-muted note" data-test="jours-vide">
        Aucun journalier engagé ce mois-ci.
      </p>
      <template v-else>
        <div class="sy-card grille-wrap" :class="{ chargement: loading }">
          <table class="grille" data-test="jours-grille">
            <thead>
              <tr>
                <th scope="col" class="personne">Journalier</th>
                <th scope="col" class="somme">Jours</th>
                <th scope="col" class="somme">Montant</th>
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
                v-for="l in lignes"
                :key="l.id"
                :class="{ refuse: refus.some((r) => r.journalier === l.id) }"
              >
                <th scope="row" class="personne">
                  <RouterLink
                    :to="{ name: 'journaliers-fiche', params: { id: l.id } }"
                    class="nom"
                    :title="l.nom"
                    >{{ l.nom }}</RouterLink
                  >
                  <span
                    v-for="e in l.engagements"
                    :key="e.id"
                    class="sy-muted tache"
                    :title="`${e.tache}, ${e.unite_nom}`"
                    >{{ e.tache }}, {{ formatUsd(e.taux) }}</span
                  >
                </th>
                <td class="somme sy-num" data-test="ligne-jours">{{ l.jours }}</td>
                <td class="somme sy-num" data-test="ligne-montant">{{ formatUsd(l.montant) }}</td>
                <td
                  v-for="c in l.cases"
                  :key="c.date"
                  :class="{ repos: c.repos, ferme: c.ferme, preste: c.preste }"
                  :title="c.repos ?? undefined"
                >
                  <button
                    v-if="c.modifiable"
                    type="button"
                    class="case"
                    :class="{ change: changes.has(c.cle) }"
                    :aria-pressed="c.preste"
                    :aria-label="`${l.nom}, ${formatDate(c.date)}`"
                    :disabled="saving || loading"
                    :data-test="`case-${l.id}-${c.date}`"
                    @click="basculer(c)"
                  >
                    <i v-if="c.preste" class="pi pi-check" aria-hidden="true" />
                  </button>
                  <i v-else-if="c.preste" class="pi pi-check lu" role="img" aria-label="Presté" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <ul class="legende" aria-label="Légende">
          <li><span class="carre preste" /> Jour presté</li>
          <li v-if="donnees.peut_saisir"><span class="carre change" /> Pas encore enregistré</li>
          <li><span class="carre repos" /> Dimanche ou jour férié, au taux normal</li>
          <li><span class="carre ferme" /> À venir ou hors engagement</li>
        </ul>
      </template>

      <section class="sy-card releve" :class="{ chargement: loading }">
        <div class="entete">
          <h2 class="sy-card-title">Relevé pour la paie</h2>
          <div class="actions">
            <Button
              as="a"
              :href="exportJoursUrl(mois)"
              class="lien-bouton"
              label="Exporter (Excel)"
              icon="pi pi-file-excel"
              severity="secondary"
              outlined
              data-test="jours-export"
            />
            <Button
              v-if="donnees.peut_soumettre"
              label="Soumettre le relevé"
              icon="pi pi-send"
              :disabled="loading || changes.size > 0"
              data-test="releve-soumettre"
              @click="preparer"
            />
          </div>
        </div>
        <div class="etat" data-test="releve-etat">
          <template v-if="donnees.releve">
            <Tag
              :value="donnees.releve.statut_libelle"
              :severity="statutOperationSeverity(donnees.releve.statut)"
            />
            <span>
              Soumis le {{ formatDate(donnees.releve.date_soumission?.slice(0, 10)) }} par
              {{ donnees.releve.auteur ?? '—' }}.
            </span>
          </template>
          <template v-else>
            <Tag value="Non soumis" severity="secondary" />
            <span v-if="donnees.blocage">{{ donnees.blocage }}</span>
          </template>
        </div>
        <Message
          v-if="donnees.releve?.motif_rejet"
          severity="warn"
          :closable="false"
          data-test="releve-rejet"
        >
          Relevé rejeté : « {{ donnees.releve.motif_rejet }} » Les chiffres ci-dessous sont ceux du
          jour.
        </Message>
        <p v-if="changes.size" class="sy-muted note" data-test="releve-non-enregistre">
          Les changements non enregistrés n'y figurent pas.
        </p>
        <LignesReleveTable :lignes="donnees.lignes" data-test="releve-lignes" />
        <template v-if="donnees.corrections.length">
          <h3 class="sous-titre">Corrections des mois précédents</h3>
          <LignesReleveTable
            :lignes="donnees.corrections"
            correction
            data-test="releve-corrections"
          />
        </template>
        <p class="total" data-test="releve-total">
          Total : <span class="sy-num">{{ pluriel(donnees.total_jours) }}</span
          >, <strong class="sy-num">{{ formatUsd(donnees.total) }}</strong>
        </p>
      </section>
    </template>

    <Dialog
      v-model:visible="dialog"
      modal
      header="Soumettre le relevé des journaliers"
      :style="{ width: '32rem' }"
      :breakpoints="{ '640px': '95vw' }"
      data-test="releve-dialog"
    >
      <div v-if="donnees" class="form">
        <p>
          <strong class="capitale">{{ nomMois(donnees.mois) }}</strong
          >, pour toute l'ARPTC : {{ pluriel(donnees.total_jours) }},
          {{ formatUsd(donnees.total) }}. Une fois soumis, les chiffres ne changent plus ; un jour
          changé ensuite arrive en correction dans le relevé suivant.
        </p>
        <Message
          v-for="m in refusReleve"
          :key="m"
          severity="error"
          :closable="false"
          data-test="releve-refus"
          >{{ m }}</Message
        >
      </div>
      <template #footer>
        <Button label="Annuler" severity="secondary" text @click="dialog = false" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          :loading="sending"
          data-test="releve-confirmer"
          @click="soumettre"
        />
      </template>
    </Dialog>
  </div>
</template>

<style scoped>
.page,
.releve {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
  min-width: 0;
}

.retour,
.lien-bouton {
  text-decoration: none;
}

.retour {
  align-self: flex-start;
}

.toolbar,
.entete,
.actions,
.etat,
.legende {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
}

.toolbar,
.entete {
  justify-content: space-between;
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
}

.titre-mois,
.capitale {
  text-transform: capitalize;
}

.note,
.total,
.entete h2,
.form p {
  margin: 0;
}

.sous-titre {
  margin: var(--sy-space-2) 0 0;
  font-size: 1rem;
}

.total {
  text-align: right;
  font-size: 1.1rem;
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

.grille th {
  font-weight: normal;
}

.grille .personne {
  position: sticky;
  left: 0;
  z-index: 1;
  min-width: 12rem;
  max-width: 14rem;
  padding: var(--sy-space-1) var(--sy-space-2);
  background: var(--sy-surface);
  text-align: left;
}

.refuse .personne {
  box-shadow: inset 3px 0 0 var(--p-red-500);
}

.nom,
.tache {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nom {
  color: inherit;
  font-weight: 600;
  text-decoration: none;
}

.nom:hover {
  text-decoration: underline;
}

.tache {
  font-size: 0.75rem;
}

.jour {
  width: 1.9rem;
  min-width: 1.9rem;
  padding: 2px 0;
  text-align: center;
}

.jour span {
  display: block;
}

.initiale {
  color: var(--sy-muted);
  font-size: 0.7rem;
}

.grille td {
  position: relative;
  height: 2.75rem;
  padding: 0;
  text-align: center;
}

.grille .somme {
  padding: 0 var(--sy-space-2);
  text-align: right;
  white-space: nowrap;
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

.case:hover:not(:disabled) {
  box-shadow: inset 0 0 0 2px var(--p-primary-color);
}

.case:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}

.repos {
  background: var(--sy-surface-3);
}

.ferme {
  background: repeating-linear-gradient(45deg, var(--sy-border) 0 1px, transparent 1px 6px);
}

.preste {
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
}

.change {
  box-shadow: inset 0 0 0 3px var(--p-orange-500);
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
  .grille .personne {
    min-width: 8.5rem;
    max-width: 8.5rem;
  }

  /* The statement below gives them; the days need the width. */
  .grille .somme {
    display: none;
  }
}
</style>
