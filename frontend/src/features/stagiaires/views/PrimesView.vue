<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'

import { formatUsd } from '@/features/registres/api/registres'
import {
  exportPrimesUrl,
  fetchPrimes,
  type PrimesDuMois,
} from '@/features/stagiaires/api/stagiaires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { decalerMois, formatDate, nomMois } from '@/shared/utils/dates'

/**
 * « Primes du mois » (interns D16): what each validated internship with an allowance gives in a
 * month, with the total and the Excel file. Always live.
 */
const donnees = ref<PrimesDuMois | null>(null)
const mois = ref<string | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)
let latest = 0

async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const data = await fetchPrimes(mois.value)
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
const titreMois = computed(() => (mois.value ? nomMois(mois.value) : ''))
</script>

<template>
  <div class="page">
    <RouterLink :to="{ name: 'stagiaires' }" class="retour sy-muted">
      <i class="pi pi-arrow-left" /> Retour aux stagiaires
    </RouterLink>
    <div class="toolbar">
      <div class="mois">
        <Button
          icon="pi pi-chevron-left"
          text
          rounded
          aria-label="Mois précédent"
          data-test="primes-precedent"
          @click="decaler(-1)"
        />
        <span class="titre-mois" data-test="primes-mois">{{ titreMois }}</span>
        <Button
          icon="pi pi-chevron-right"
          text
          rounded
          aria-label="Mois suivant"
          data-test="primes-suivant"
          @click="decaler(1)"
        />
      </div>
      <Button
        as="a"
        :href="exportPrimesUrl(mois)"
        class="export"
        label="Exporter (Excel)"
        icon="pi pi-file-excel"
        severity="secondary"
        outlined
        data-test="primes-export"
      />
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="primes-erreur">
      Les primes n'ont pas pu être chargées : {{ error }}
    </Message>
    <template v-else-if="donnees">
      <p class="sy-muted note">
        Un mois entier donne la prime entière ; un mois incomplet, la prime × jours de stage ÷
        {{ donnees.jours }} jours.
      </p>
      <DataTable
        :value="donnees.lignes"
        :loading="loading"
        data-key="stage"
        class="liste"
        data-test="primes"
      >
        <template #empty>
          <p class="sy-muted note">Aucune prime de stage ce mois-ci.</p>
        </template>
        <Column header="Stagiaire">
          <template #body="{ data }">
            <RouterLink
              :to="{ name: 'stagiaires-fiche', params: { id: data.stagiaire } }"
              class="lien"
            >
              {{ data.stagiaire_nom }}
            </RouterLink>
            <span class="sy-muted bloc">{{ data.unite_nom }}</span>
          </template>
        </Column>
        <Column header="Période">
          <template #body="{ data }">
            <span class="sy-num nowrap">{{ formatDate(data.du) }}</span>
            <span class="sy-num nowrap bloc">au {{ formatDate(data.au) }}</span>
          </template>
        </Column>
        <Column header="Jours" field="jours" body-class="sy-num" />
        <Column header="Prime mensuelle">
          <template #body="{ data }">
            <span class="sy-num nowrap">{{ formatUsd(data.prime) }}</span>
          </template>
        </Column>
        <Column header="Montant du mois">
          <template #body="{ data }">
            <strong class="sy-num nowrap">{{ formatUsd(data.montant) }}</strong>
          </template>
        </Column>
      </DataTable>
      <p class="total" data-test="primes-total">
        Total : <strong class="sy-num">{{ formatUsd(donnees.total) }}</strong>
      </p>
    </template>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.toolbar,
.mois {
  display: flex;
  align-items: center;
  gap: var(--sy-space-1);
}

.toolbar {
  flex-wrap: wrap;
  justify-content: space-between;
}

.titre-mois {
  min-width: 9rem;
  text-align: center;
  font-weight: 600;
  text-transform: capitalize;
}

.retour,
.export {
  text-decoration: none;
}

.note,
.total {
  margin: 0;
}

.total {
  text-align: right;
  font-size: 1.1rem;
}

.lien {
  color: inherit;
  font-weight: 600;
  text-decoration: none;
}

.lien:hover {
  text-decoration: underline;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.nowrap {
  white-space: nowrap;
}

/* Narrow screens: the table scrolls inside the card instead of being cut. */
.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
</style>
