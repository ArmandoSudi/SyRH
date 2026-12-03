<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import TreeSelect from 'primevue/treeselect'

import {
  exportUrl,
  fetchPrevision,
  HORIZON_DEFAUT,
  HORIZON_MAX,
  MARQUES,
  remarques,
  type FiltresRetraite,
  type LigneRetraite,
  type MotifRetraite,
  type Prevision,
} from '@/features/agents/api/retraites'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { formatDate } from '@/shared/utils/dates'

/**
 * "Prévisions de retraite" (retirement forecast D8 to D13): the agents in service by the
 * year of their forecast last day, overdue ones first, with the 3/6/12-month marks. Read
 * by every agent reader; nothing is entered here.
 */
const filtres = ref<FiltresRetraite>({ horizon: HORIZON_DEFAUT, unite: null, motif: null })
const prevision = ref<Prevision | null>(null)
const unites = ref<NoeudUnite[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

const motifs: { label: string; value: MotifRetraite }[] = [
  { label: "Limite d'âge", value: 'age' },
  { label: '30 ans de carrière', value: 'carriere' },
]

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchPrevision(filtres.value)
    if (call === latest) prevision.value = data
  } catch (e) {
    if (call === latest) {
      prevision.value = null
      error.value = e instanceof Error ? e.message : String(e)
    }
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
watch(filtres, () => void charger(), { deep: true })

const uniteSelection = computed({
  get: () => (filtres.value.unite ? { [String(filtres.value.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = value ? Object.keys(value)[0] : null
    filtres.value = { ...filtres.value, unite: key ? Number(key) : null }
  },
})

function horizon(value: number | null) {
  const n = Math.min(HORIZON_MAX, Math.max(1, Math.round(value ?? HORIZON_DEFAUT)))
  if (n !== filtres.value.horizon) filtres.value = { ...filtres.value, horizon: n }
}

const total = computed(() =>
  prevision.value
    ? prevision.value.en_retard.length +
      prevision.value.annees.reduce((sum, g) => sum + g.agents.length, 0)
    : 0,
)

const lien = computed(() => exportUrl(filtres.value))

/** The overdue agents first, only when there are some (D8), then every year (D10). */
const groupes = computed(() => {
  const p = prevision.value
  if (!p) return []
  const annees = p.annees.map((g) => ({
    cle: String(g.annee),
    titre: String(g.annee),
    agents: g.agents,
    retard: false,
  }))
  return p.en_retard.length
    ? [{ cle: 'retard', titre: 'En retard', agents: p.en_retard, retard: true }, ...annees]
    : annees
})

function poste(row: LigneRetraite): string {
  return [row.fonction, row.unite].filter(Boolean).join(' · ') || '—'
}

function compte(rows: LigneRetraite[]): string {
  return rows.length === 1 ? '1 agent' : `${rows.length} agents`
}
</script>

<template>
  <div class="page">
    <div class="toolbar" role="search" aria-label="Filtrer les prévisions">
      <div class="field">
        <label for="retraites-horizon" class="sy-muted">Horizon (années)</label>
        <InputNumber
          :model-value="filtres.horizon"
          input-id="retraites-horizon"
          :min="1"
          :max="HORIZON_MAX"
          show-buttons
          :use-grouping="false"
          class="horizon"
          data-test="retraites-horizon"
          @update:model-value="horizon"
        />
      </div>
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Service"
        aria-label="Service"
        show-clear
        filter
        class="filtre"
        data-test="retraites-unite"
      />
      <Select
        :model-value="filtres.motif"
        :options="motifs"
        option-label="label"
        option-value="value"
        placeholder="Motif"
        aria-label="Motif"
        show-clear
        class="filtre"
        data-test="retraites-motif"
        @update:model-value="
          (v: MotifRetraite | null) => (filtres = { ...filtres, motif: v ?? null })
        "
      />
      <Button
        as="a"
        :href="lien"
        label="Exporter (Excel)"
        icon="pi pi-file-excel"
        severity="secondary"
        class="export sy-no-print"
        :disabled="!prevision"
        data-test="retraites-export"
      />
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="retraites-error">
      Les prévisions n'ont pas pu être calculées : {{ error }}
    </Message>

    <template v-else-if="prevision">
      <p class="sy-muted resume" data-test="retraites-resume">
        Au {{ formatDate(prevision.date) }} : départ à {{ prevision.seuils.age }} ans d'âge ou après
        {{ prevision.seuils.carriere }} ans de carrière, au premier atteint. La date indiquée est le
        dernier jour de service. <strong class="sy-num">{{ total }}</strong> agent{{
          total > 1 ? 's' : ''
        }}
        sur {{ prevision.horizon }} an{{ prevision.horizon > 1 ? 's' : '' }}.
      </p>

      <section
        v-for="groupe in groupes"
        :key="groupe.cle"
        class="sy-card groupe"
        :class="{ retard: groupe.retard }"
        :data-test="groupe.retard ? 'retraites-retard' : 'retraites-annee'"
      >
        <h2 class="titre">
          <span :class="{ 'sy-num': !groupe.retard }">{{ groupe.titre }}</span>
          <span class="sy-muted compte">{{ compte(groupe.agents) }}</span>
        </h2>
        <p v-if="groupe.retard" class="sy-muted">Date dépassée sans sortie validée.</p>
        <p v-if="!groupe.agents.length" class="sy-muted">Aucun départ prévu.</p>
        <ul v-else class="lignes">
          <li v-for="row in groupe.agents" :key="row.id" class="ligne" data-test="retraites-ligne">
            <RouterLink
              :to="{ name: 'agents-fiche', params: { id: String(row.id) } }"
              class="agent"
            >
              <span class="sy-num">{{ row.matricule }}</span> {{ row.nom }}
            </RouterLink>
            <span class="sy-muted poste">{{ poste(row) }}</span>
            <span class="sy-num date">{{ formatDate(row.retraite.date) }}</span>
            <span class="motif">{{ row.retraite.motif_nom }}</span>
            <span class="tags">
              <Tag
                v-if="row.retraite.marque"
                :value="MARQUES[row.retraite.marque].label"
                :severity="MARQUES[row.retraite.marque].severity"
              />
              <Tag
                v-for="note in remarques(row.retraite)"
                :key="note"
                :value="note"
                severity="secondary"
              />
              <Tag
                v-if="row.retraite.date_sortie"
                :value="`Sortie le ${formatDate(row.retraite.date_sortie)}`"
                severity="secondary"
              />
            </span>
          </li>
        </ul>
      </section>
    </template>
    <p v-else-if="loading" class="sy-muted">Calcul des prévisions…</p>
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
  align-items: end;
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  font-size: 0.85rem;
}

.horizon :deep(input) {
  width: 4rem;
}

.filtre {
  min-width: 11rem;
  max-width: 18rem;
}

.export {
  margin-left: auto;
}

.resume {
  margin: 0;
}

.groupe {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
}

.groupe p {
  margin: 0;
}

.retard {
  border-left: 3px solid var(--p-red-500);
}

.titre {
  display: flex;
  align-items: baseline;
  gap: var(--sy-space-2);
  margin: 0;
  font-size: 1.1rem;
}

.compte {
  font-size: 0.85rem;
  font-weight: normal;
}

.lignes {
  list-style: none;
  margin: 0;
  padding: 0;
}

.ligne {
  display: grid;
  grid-template-columns: minmax(12rem, 2fr) minmax(10rem, 2fr) 7rem minmax(9rem, 1fr) minmax(
      8rem,
      1.5fr
    );
  align-items: center;
  gap: var(--sy-space-2);
  padding: var(--sy-space-2) 0;
  border-top: 1px solid var(--sy-border, var(--p-content-border-color));
}

.ligne:first-child {
  border-top: none;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-1);
}

@media (max-width: 760px) {
  .ligne {
    grid-template-columns: 1fr auto;
  }

  .poste,
  .motif {
    grid-column: 1;
  }

  .tags {
    grid-column: 1 / -1;
  }

  .export {
    margin-left: 0;
  }
}
</style>
