<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'
import TreeSelect from 'primevue/treeselect'

import { fetchPlanning, type CongePlanning, type Planning } from '@/features/agents/api/conges'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { formatDate } from '@/shared/utils/dates'

/**
 * The « Planning des congés » page (annual leave D16): for a service and a month, one row
 * per agent in service, one column per day; weekends and holidays shaded, leave validated
 * filled and awaiting validation hatched. A row opens the agent's fiche at the card.
 */
const planning = ref<Planning | null>(null)
const mois = ref<string | null>(null)
const unite = ref<number | null>(null)
const unites = ref<NoeudUnite[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchPlanning(mois.value, unite.value)
    if (call !== latest) return
    planning.value = data
    mois.value = data.mois
  } catch (e) {
    if (call === latest) error.value = e instanceof Error ? e.message : String(e)
  } finally {
    if (call === latest) loading.value = false
  }
}

onMounted(async () => {
  void charger()
  try {
    unites.value = arbreUnites(await fetchUnites())
  } catch {
    unites.value = []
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
  if (!mois.value) return
  const [annee, m] = mois.value.split('-').map(Number) as [number, number]
  const d = new Date(annee, m - 1 + pas, 1)
  mois.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
  void charger()
}

const MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août',
  'septembre', 'octobre', 'novembre', 'décembre'] // prettier-ignore
const JOURS = ['D', 'L', 'M', 'M', 'J', 'V', 'S']

const titreMois = computed(() => {
  if (!planning.value) return ''
  const [annee, m] = planning.value.mois.split('-').map(Number) as [number, number]
  return `${MOIS[m - 1]} ${annee}`
})

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

/** The month's days, each with its weekday, weekend and holiday. */
const jours = computed(() => {
  const p = planning.value
  if (!p) return []
  const feries = new Map(p.jours_feries.map((f) => [f.date, f.nom]))
  const [annee, m] = p.mois.split('-').map(Number) as [number, number]
  const rows = []
  for (let d = new Date(annee, m - 1, 1); d.getMonth() === m - 1; d.setDate(d.getDate() + 1)) {
    const date = iso(d)
    rows.push({
      date,
      numero: d.getDate(),
      initiale: JOURS[d.getDay()]!,
      weekend: d.getDay() === 0 || d.getDay() === 6,
      ferie: feries.get(date) ?? null,
    })
  }
  return rows
})

/** The leave covering a day, or null. */
function congeLe(conges: CongePlanning[], date: string): CongePlanning | null {
  return conges.find((c) => c.date_debut <= date && date <= c.fin_effective) ?? null
}

function titreCase(c: CongePlanning | null, ferie: string | null): string | undefined {
  const parts = []
  if (c) {
    const etat = c.statut === 'validee' ? 'validé' : 'en attente de validation'
    parts.push(
      `${c.type_nom} du ${formatDate(c.date_debut)} au ${formatDate(c.fin_effective)}, ${etat}`,
    )
  }
  if (ferie) parts.push(ferie)
  return parts.join(' · ') || undefined
}
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Choisir le service et le mois">
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Tous les services"
        aria-label="Service"
        show-clear
        filter
        class="filtre"
        data-test="planning-unite"
      />
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          data-test="planning-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="planning-mois">{{ titreMois }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          data-test="planning-suivant"
          @click="decaler(1)"
        />
      </div>
      <ul class="legende" aria-label="Légende">
        <li><span class="case conge validee" /> Congé validé</li>
        <li><span class="case conge attente" /> En attente de validation</li>
        <li><span class="case repos" /> Week-end ou jour férié</li>
      </ul>
    </div>

    <Message v-if="error" severity="error" :closable="false">
      Le planning n'a pas pu être chargé : {{ error }}
    </Message>
    <p v-else-if="loading && !planning" class="sy-muted">Chargement…</p>
    <template v-else-if="planning">
      <p v-if="!planning.agents.length" class="sy-muted" data-test="planning-vide">
        Aucun agent en service dans ce service ce mois-ci.
      </p>
      <div v-else class="sy-card grille-wrap" :class="{ chargement: loading }">
        <table class="grille" data-test="planning-grille">
          <thead>
            <tr>
              <th scope="col" class="agent">Agent</th>
              <th
                v-for="j in jours"
                :key="j.date"
                scope="col"
                class="jour"
                :class="{ repos: j.weekend || j.ferie }"
                :title="j.ferie ?? undefined"
                data-test="planning-jour"
              >
                <span class="initiale">{{ j.initiale }}</span>
                <span class="sy-num">{{ j.numero }}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="a in planning.agents" :key="a.id" data-test="planning-ligne">
              <th scope="row" class="agent">
                <RouterLink
                  :to="{ name: 'agents-fiche', params: { id: a.id }, hash: '#conge-annuel' }"
                  :title="a.nom"
                  data-test="planning-agent"
                >
                  {{ a.nom }}
                </RouterLink>
                <span class="sy-muted unite">{{ a.unite ?? a.matricule }}</span>
              </th>
              <td
                v-for="j in jours"
                :key="j.date"
                :class="[
                  { repos: j.weekend || j.ferie },
                  congeLe(a.conges, j.date) &&
                    (congeLe(a.conges, j.date)!.statut === 'validee'
                      ? 'conge validee'
                      : 'conge attente'),
                ]"
                :title="titreCase(congeLe(a.conges, j.date), j.ferie)"
                data-test="planning-case"
              />
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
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

.legende {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3);
  margin: 0 0 0 auto;
  padding: 0;
  list-style: none;
  font-size: 0.85rem;
}

.legende li {
  display: flex;
  align-items: center;
  gap: var(--sy-space-1);
}

.case {
  display: inline-block;
  width: 1rem;
  height: 1rem;
  border: 1px solid var(--sy-border);
  border-radius: 2px;
}

.grille-wrap {
  overflow-x: auto;
  padding: 0;
}

.grille-wrap.chargement {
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
  background: var(--sy-surface);
  text-align: left;
  min-width: 12rem;
  max-width: 16rem;
  padding: var(--sy-space-1) var(--sy-space-2);
  font-weight: normal;
}

.agent a {
  display: block;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.unite {
  display: block;
  font-size: 0.75rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.jour {
  width: 1.75rem;
  min-width: 1.75rem;
  padding: 2px 0;
  text-align: center;
  font-weight: normal;
}

.jour span {
  display: block;
}

.initiale {
  color: var(--sy-muted);
  font-size: 0.7rem;
}

td {
  height: 2.25rem;
}

.repos {
  background: var(--sy-surface-3);
}

@media (max-width: 640px) {
  .agent {
    min-width: 8.5rem;
    max-width: 8.5rem;
  }

  .legende {
    margin-left: 0;
  }
}

.conge.validee {
  background: var(--sy-violet);
}

.conge.attente {
  background: repeating-linear-gradient(45deg, var(--sy-violet) 0 3px, transparent 3px 7px);
}
</style>
