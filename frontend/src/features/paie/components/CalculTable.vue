<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'

import CalculAgentDialog from '@/features/paie/components/CalculAgentDialog.vue'
import { fetchCalcul, montant, type Calcul, type LigneCalcul } from '@/features/paie/api/calcul'
import { fetchPeriodes } from '@/features/paie/api/periodes'
import { messagesErreur } from '@/features/validations/components/statuts'
import { nomMois } from '@/shared/utils/dates'

// The month's base salary, seniority bonus, family allowances, school bonus, housing, transport
// and absence deduction, agent by agent, computed at each display (base salary D11 to D13,
// seniority bonus D9, housing and transport D10, family D12). A closed month is not offered: it has no stored figures.
const mois = ref<string | null>(null)
const choix = ref<{ value: string; label: string }[]>([])
const calcul = ref<Calcul | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
const texte = ref('')
const problemesSeuls = ref(false)
const ouvert = ref<{ id: number; nom: string } | null>(null)

function capitale(nom: string) {
  return nom.charAt(0).toUpperCase() + nom.slice(1)
}

onMounted(async () => {
  try {
    const periodes = (await fetchPeriodes()).filter((p) => p.etat !== 'cloturee')
    choix.value = periodes.map((p) => ({
      value: p.mois,
      label: `${capitale(nomMois(p.mois))} (${p.etat_libelle.toLowerCase()})`,
    }))
    mois.value = (periodes.find((p) => p.etat === 'en_cours') ?? periodes[0])?.mois ?? null
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  }
  if (!mois.value) loading.value = false
})

async function load() {
  const demande = mois.value
  if (!demande) return
  loading.value = true
  error.value = null
  calcul.value = null
  try {
    const recu = await fetchCalcul(demande)
    if (mois.value === demande) calcul.value = recu
  } catch (e) {
    if (mois.value === demande) error.value = messagesErreur(e).join(' ')
  } finally {
    if (mois.value === demande) loading.value = false
  }
}

watch(mois, () => {
  problemesSeuls.value = false
  load()
})

const simplifie = (s: string) =>
  s
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()

const visibles = computed<LigneCalcul[]>(() => {
  const mots = simplifie(texte.value).split(/\s+/).filter(Boolean)
  return (calcul.value?.agents ?? []).filter((li) => {
    if (problemesSeuls.value && !li.problemes.length) return false
    const contenu = simplifie(`${li.matricule} ${li.agent_nom}`)
    return mots.every((mot) => contenu.includes(mot))
  })
})

const TOTAUX = [
  ['salaire_base', 'Salaires de base'],
  ['prime_anciennete', "Primes d'ancienneté"],
  ['allocations', 'Allocations familiales'],
  ['prime_scolarite', 'Prime de scolarité'],
  ['total_brut', 'Total brut'],
  ['logement', 'Logement'],
  ['transport', 'Transport payé'],
  ['retenue', 'Retenues pour absence'],
  ['prestation', 'Prestation'],
] as const
const totaux = computed(() =>
  TOTAUX.filter(([champ]) => champ !== 'prime_scolarite' || calcul.value?.scolarite),
)
</script>

<template>
  <Message v-if="error" severity="error" :closable="false" data-test="calcul-error">
    Le calcul n'a pas pu être chargé : {{ error }}
  </Message>

  <p v-if="!loading && !error && !choix.length" class="sy-muted empty" data-test="calcul-vide">
    Aucun mois de paie n'est ouvert ou en cours. Le calcul d'un mois clôturé n'est pas affiché.
  </p>

  <template v-if="choix.length">
    <div class="toolbar">
      <label class="field">
        <span class="sy-muted">Mois</span>
        <Select
          v-model="mois"
          :options="choix"
          option-label="label"
          option-value="value"
          aria-label="Mois"
          data-test="calcul-mois"
        />
      </label>
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Matricule ou nom"
          aria-label="Rechercher un agent"
          data-test="calcul-search"
        />
      </IconField>
      <label v-if="calcul?.problemes" class="problemes">
        <Checkbox v-model="problemesSeuls" binary data-test="calcul-filtre" />
        <span data-test="calcul-nombre">
          {{ calcul.problemes }} agent{{ calcul.problemes > 1 ? 's' : '' }} à compléter
        </span>
      </label>
    </div>

    <p class="sy-muted note" data-test="calcul-note">
      Calcul du jour, non enregistré : il suit les dossiers, les absences validées et les barèmes.
      Le total brut réunit le salaire de base, la prime d'ancienneté, les allocations familiales et
      la prime de scolarité, avant les retenues ; les heures supplémentaires et les intérims n'y
      sont pas encore. Le transport n'est pas payé pendant la maladie et la maternité.
    </p>

    <dl v-if="calcul" class="totaux" data-test="calcul-totaux">
      <div v-for="[champ, libelle] in totaux" :key="champ">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd class="sy-num" :data-test="`total-${champ}`">{{ montant(calcul.total[champ]) }} USD</dd>
      </div>
      <p v-if="calcul.problemes" class="sy-muted hors-total" data-test="calcul-hors-total">
        Sans les agents à compléter.
      </p>
    </dl>

    <DataTable
      :value="visibles"
      :loading="loading"
      data-key="agent"
      paginator
      :rows="25"
      :always-show-paginator="false"
      class="calcul"
      data-test="calcul"
    >
      <template #empty>
        <p v-if="!loading && !error" class="sy-muted empty">
          {{
            calcul?.agents.length
              ? 'Aucun agent ne correspond à ces filtres.'
              : 'Aucun agent en service ce mois.'
          }}
        </p>
      </template>
      <Column header="Agent">
        <template #body="{ data }">
          <div>{{ data.agent_nom }}</div>
          <div class="sy-muted sy-num petit">{{ data.matricule }}</div>
          <div class="sy-muted petit" data-test="calcul-grade">
            {{ data.grade ?? 'sans grade' }}
          </div>
        </template>
      </Column>
      <Column header="Jours dus" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ data.jours_dus }}</span>
          <div v-if="data.jours_absence" class="sy-muted petit" data-test="calcul-injustifie">
            dont {{ data.jours_absence }} injustifié{{ data.jours_absence > 1 ? 's' : '' }}
          </div>
          <div v-if="data.jours_sans_transport" class="sy-muted petit" data-test="calcul-maladie">
            dont {{ data.jours_sans_transport }} maladie ou maternité
          </div>
        </template>
      </Column>
      <Column header="Salaire de base" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.salaire_base) }}</span>
        </template>
      </Column>
      <Column header="Prime d'ancienneté" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.prime_anciennete) }}</span>
        </template>
      </Column>
      <Column header="Famille" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.allocations) }}</span>
          <div
            v-if="Number(data.prime_scolarite)"
            class="sy-muted petit"
            data-test="calcul-scolarite"
          >
            <span class="sy-num">+ {{ montant(data.prime_scolarite) }}</span> scolarité
          </div>
        </template>
      </Column>
      <Column header="Total brut" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.total_brut) }}</span>
        </template>
      </Column>
      <Column header="Logement" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.logement) }}</span>
        </template>
      </Column>
      <Column header="Transport" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.transport) }}</span>
          <div
            v-if="Number(data.transport_retenu)"
            class="sy-muted petit"
            data-test="calcul-transport-retenu"
          >
            {{ montant(data.transport_retenu) }} retenu
          </div>
        </template>
      </Column>
      <Column header="Retenue" class="droite">
        <template #body="{ data }">
          <span class="sy-num">{{ montant(data.retenue) }}</span>
        </template>
      </Column>
      <Column header="Prestation" class="droite">
        <template #body="{ data }">
          <Tag
            v-if="data.problemes.length"
            value="À compléter"
            severity="warn"
            :title="data.problemes.join('\n')"
            data-test="calcul-a-completer"
          />
          <strong v-else class="sy-num">{{ montant(data.prestation) }}</strong>
        </template>
      </Column>
      <Column class="actions-col">
        <template #body="{ data }">
          <Button
            label="Voir"
            icon="pi pi-angle-right"
            icon-pos="right"
            text
            size="small"
            :aria-label="`Voir le calcul de ${data.agent_nom}`"
            data-test="calcul-voir"
            @click="ouvert = { id: data.agent, nom: data.agent_nom }"
          />
        </template>
      </Column>
    </DataTable>
  </template>

  <CalculAgentDialog v-if="mois" :agent="ouvert" :mois="mois" @close="ouvert = null" />
</template>

<style scoped>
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

.search {
  min-width: 16rem;
}

.problemes {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
  min-height: 2.5rem;
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}

.totaux {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3) var(--sy-space-5, 2rem);
  align-items: end;
  margin: var(--sy-space-4) 0;
}

.totaux dt {
  font-size: 0.85rem;
}

.totaux dd {
  margin: 0;
  font-weight: 600;
  white-space: nowrap;
}

.hors-total {
  margin: 0;
  font-size: 0.85rem;
}

.calcul :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

/* Eleven columns: tighter cells keep them all on a laptop screen. */
.calcul :deep(.p-datatable-thead > tr > th),
.calcul :deep(.p-datatable-tbody > tr > td) {
  padding-inline: var(--sy-space-2);
}

.calcul :deep(.p-datatable-tbody > tr > td),
.calcul :deep(.p-datatable-column-title) {
  font-size: 0.9rem;
}

.calcul :deep(.droite) {
  text-align: right;
}

.calcul :deep(.droite .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.calcul :deep(.droite .p-tag),
.calcul :deep(.droite .sy-num) {
  white-space: nowrap;
}

.petit {
  font-size: 0.8rem;
}

.empty {
  padding: var(--sy-space-4) 0;
  text-align: center;
}
</style>
