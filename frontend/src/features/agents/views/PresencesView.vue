<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import SelectButton from 'primevue/selectbutton'
import TreeSelect from 'primevue/treeselect'

import {
  exportPresencesUrl,
  fetchPresences,
  formatTaux,
  type EtatPresence,
} from '@/features/agents/api/presences'
import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { messagesErreur } from '@/features/validations/components/statuts'
import { decalerMois, formatDate, localDate, nomMois } from '@/shared/utils/dates'

/**
 * The « Présences » page (attendance report D12 to D15): a month's expected, present and absent
 * days by agent or by service, with the absenteeism rate. Always live; every row is on the page,
 * so the printout is complete.
 */
const auth = useAuthStore()

const VUES = [
  { value: 'agents', label: 'Par agent' },
  { value: 'services', label: 'Par service' },
] as const
const vue = ref<(typeof VUES)[number]['value']>('agents')

const donnees = ref<EtatPresence | null>(null)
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
    const data = await fetchPresences(mois.value, unite.value)
    if (call !== latest) return
    donnees.value = data
    mois.value = data.mois
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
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
  mois.value = decalerMois(mois.value, pas)
  void charger()
}

/** A month that has not started has no report (D5). */
const dernierMois = computed(() => !mois.value || mois.value >= localDate(new Date()).slice(0, 7))
const titreMois = computed(() => (mois.value ? nomMois(mois.value) : ''))
const lien = computed(() => exportPresencesUrl(mois.value, unite.value))

// D15: the sheet turns for this page only. A named CSS page would add a blank portrait one.
const paysage = document.createElement('style')
paysage.textContent = '@media print { @page { size: A4 landscape; margin: 12mm; } }'
onMounted(() => document.head.append(paysage))
onBeforeUnmount(() => paysage.remove())

function imprimer() {
  window.print()
}
</script>

<template>
  <div class="page">
    <div class="toolbar sy-no-print">
      <TreeSelect
        v-model="uniteSelection"
        :options="unites"
        selection-mode="single"
        placeholder="Tous les services"
        aria-label="Service"
        show-clear
        filter
        class="filtre"
        data-test="presences-unite"
      />
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          data-test="presences-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="presences-mois">{{ titreMois }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          :disabled="dernierMois"
          data-test="presences-suivant"
          @click="decaler(1)"
        />
      </div>
      <div class="actions">
        <Button
          as="a"
          :href="lien"
          class="lien-bouton"
          label="Exporter (Excel)"
          icon="pi pi-file-excel"
          severity="secondary"
          outlined
          data-test="presences-export"
        />
        <Button
          label="Imprimer"
          icon="pi pi-print"
          severity="secondary"
          outlined
          :disabled="!donnees || loading"
          data-test="presences-imprimer"
          @click="imprimer"
        />
      </div>
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="presences-erreur">
      La page n'a pas pu être chargée : {{ error }}
    </Message>
    <template v-else-if="donnees">
      <h1 class="sy-print-only titre" data-test="presences-titre">
        État de présence, {{ titreMois }} — {{ donnees.unite_nom ?? "toute l'ARPTC" }}
      </h1>
      <dl class="resume" :class="{ chargement: loading }" data-test="presences-resume">
        <div class="sy-card">
          <dt>Jours attendus</dt>
          <dd class="sy-num">{{ donnees.total.attendus }}</dd>
        </div>
        <div class="sy-card">
          <dt>Jours de présence</dt>
          <dd class="sy-num">{{ donnees.total.presents }}</dd>
        </div>
        <div class="sy-card">
          <dt>Taux d'absentéisme</dt>
          <dd class="sy-num">{{ formatTaux(donnees.total.taux) }}</dd>
        </div>
      </dl>
      <p class="sy-muted note">
        <template v-if="!donnees.complet">Arrêté au {{ formatDate(donnees.fin) }}. </template>
        Jours du lundi au vendredi, sans les jours fériés ; le relevé pour la paie compte aussi les
        samedis. * Compte dans le taux d'absentéisme.
      </p>
      <Message
        v-if="donnees.en_attente"
        severity="warn"
        :closable="false"
        data-test="presences-attente"
      >
        {{
          donnees.en_attente > 1
            ? `${donnees.en_attente} absences ne sont pas encore validées : elles ne sont pas comptées.`
            : "1 absence n'est pas encore validée : elle n'est pas comptée."
        }}
      </Message>

      <section class="sy-card tableau" :class="{ chargement: loading }">
        <SelectButton
          v-model="vue"
          :options="[...VUES]"
          option-label="label"
          option-value="value"
          :allow-empty="false"
          aria-label="Présentation"
          class="sy-no-print"
          data-test="presences-vue"
        />
        <DataTable
          :value="vue === 'agents' ? donnees.agents : donnees.services"
          :row-hover="false"
          class="liste"
          data-test="presences-liste"
        >
          <template #empty>
            <p class="sy-muted">Aucun jour attendu sur cette période.</p>
          </template>
          <Column v-if="vue === 'agents'" key="agent" header="Agent" class="nom">
            <template #body="{ data }">
              <RouterLink
                :to="{ name: 'agents-fiche', params: { id: data.agent }, hash: '#absences' }"
              >
                {{ data.agent_nom }}
              </RouterLink>
              <span class="sy-muted sous-ligne">
                {{ data.matricule }} · {{ data.unite_nom ?? 'Sans service' }}
              </span>
            </template>
          </Column>
          <Column v-else key="service" header="Service" class="nom">
            <template #body="{ data }">
              <span class="service" :style="{ paddingLeft: `${data.niveau * 1.25}rem` }">
                {{ data.nom }}
                <span class="sy-muted sous-ligne">
                  {{ data.agents }} agent{{ data.agents > 1 ? 's' : '' }}
                </span>
              </span>
            </template>
          </Column>
          <Column header="Attendus">
            <template #body="{ data }">
              <span class="sy-num">{{ data.attendus }}</span>
            </template>
          </Column>
          <Column header="Présents">
            <template #body="{ data }">
              <span class="sy-num">{{ data.presents }}</span>
            </template>
          </Column>
          <Column v-if="donnees.total.formation" key="formation" header="En formation">
            <template #body="{ data }">
              <span v-if="data.formation" class="sy-num" data-test="presences-formation">{{
                data.formation
              }}</span>
              <span v-else class="sy-muted">—</span>
            </template>
          </Column>
          <Column
            v-for="t in donnees.types"
            :key="t.id"
            :header="t.compte ? `${t.nom}\u00a0*` : t.nom"
          >
            <template #body="{ data }">
              <strong v-if="data.absents[t.id]" class="sy-num">{{ data.absents[t.id] }}</strong>
              <span v-else class="sy-muted">—</span>
            </template>
          </Column>
          <Column header="Absentéisme">
            <template #body="{ data }">
              <span class="sy-num taux" data-test="presences-taux">{{
                formatTaux(data.taux)
              }}</span>
            </template>
          </Column>
        </DataTable>
      </section>

      <footer class="sy-print-only" data-test="presences-pied">
        État imprimé le {{ formatDate(localDate(new Date())) }} par {{ auth.displayName }} — SyRH,
        ARPTC
      </footer>
    </template>
    <p v-else class="sy-muted">Chargement…</p>
  </div>
</template>

<style scoped>
.page,
.tableau {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.tableau {
  min-width: 0;
}

.toolbar,
.mois,
.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-3);
}

.mois {
  flex-wrap: nowrap;
  gap: var(--sy-space-1);
}

.actions {
  margin-left: auto;
}

.filtre {
  min-width: 11rem;
  max-width: 18rem;
}

.titre-mois {
  min-width: 9rem;
  text-align: center;
  font-weight: 600;
  text-transform: capitalize;
}

.lien-bouton {
  text-decoration: none;
}

.titre {
  margin: 0;
  font-size: 1.4rem;
}

.resume {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--sy-space-3);
  margin: 0;
}

.resume dt {
  color: var(--sy-muted);
}

.resume dd {
  margin: var(--sy-space-1) 0 0;
  font-size: 1.5rem;
  font-weight: 600;
}

.note {
  margin: 0;
}

.chargement {
  opacity: 0.6;
}

.sous-ligne {
  display: block;
  font-size: 0.8rem;
}

.service {
  display: block;
}

.taux {
  white-space: nowrap;
}

.liste :deep(td.nom) {
  min-width: 14rem;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}

@media (max-width: 640px) {
  .actions {
    margin-left: 0;
  }

  .resume {
    grid-template-columns: 1fr;
  }
}

/* D15: the table runs over several pages, with its header repeated. */
@media print {
  .page {
    display: block;
  }

  .page > * {
    margin-bottom: var(--sy-space-3);
  }

  .resume {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .tableau {
    display: block;
    break-inside: auto;
  }

  .liste :deep(.p-datatable-table-container) {
    overflow: visible !important;
  }

  .liste :deep(tr) {
    break-inside: avoid;
  }

  .liste :deep(th),
  .liste :deep(td) {
    padding: 3px 6px;
  }
}
</style>
