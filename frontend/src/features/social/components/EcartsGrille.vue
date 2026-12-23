<script setup lang="ts">
import { computed } from 'vue'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'

import { montant, signe } from '@/features/paie/api/calcul'
import type { Ecarts } from '@/features/social/api/tarifs'
import { formatDate } from '@/shared/utils/dates'

// What a version changes, act by act (tariff grid D14, D16): shown before an import is saved, and
// for any version afterwards.
const props = defineProps<{ ecarts: Ecarts }>()

const resume = computed(() => {
  const e = props.ecarts
  const parties: [number, string, string][] = [
    [e.prix.length, 'prix changé', 'prix changés'],
    [e.ajoutes.length, 'acte ajouté', 'actes ajoutés'],
    [e.retires.length, 'acte retiré', 'actes retirés'],
    [e.textes.length, 'libellé ou catégorie changé', 'libellés ou catégories changés'],
    [e.inchanges, 'acte inchangé', 'actes inchangés'],
  ]
  return parties
    .filter(([n]) => n > 0)
    .map(([n, un, plusieurs]) => `${n} ${n > 1 ? plusieurs : un}`)
    .join(', ')
})
const listes = computed(() =>
  [
    { cle: 'ajoutes', titre: 'Actes ajoutés', actes: props.ecarts.ajoutes },
    { cle: 'retires', titre: 'Actes retirés', actes: props.ecarts.retires },
  ].filter((l) => l.actes.length),
)
const prix = (valeur: string, devise: string) => `${montant(valeur)} ${devise}`
const pourcentage = (valeur: string) => `${valeur.replace('-', '−').replace('.', ',')} %`
const TAILLE = 20
</script>

<template>
  <div class="ecarts" data-test="ecarts">
    <p v-if="!ecarts.reference" data-test="ecarts-premiere">
      Aucune version avant celle-ci : tous ses actes sont nouveaux.
    </p>
    <p v-else data-test="ecarts-resume">
      Par rapport à la version du {{ formatDate(ecarts.reference) }} : {{ resume || 'aucun acte' }}.
    </p>

    <template v-if="ecarts.prix.length">
      <h4>Prix changés</h4>
      <DataTable
        :value="ecarts.prix"
        size="small"
        :paginator="ecarts.prix.length > TAILLE"
        :rows="TAILLE"
        class="liste"
        data-test="ecarts-prix"
      >
        <Column field="code" header="Code" />
        <Column field="libelle" header="Libellé" />
        <Column header="Avant" class="nombre">
          <template #body="{ data }">{{ prix(data.prix_avant, data.devise_avant) }}</template>
        </Column>
        <Column header="Après" class="nombre">
          <template #body="{ data }">{{ prix(data.prix, data.devise) }}</template>
        </Column>
        <Column header="Écart" class="nombre">
          <template #body="{ data }">
            <template v-if="data.ecart">
              {{ signe(data.ecart) }} ({{ pourcentage(data.pourcentage) }})
            </template>
            <template v-else>Autre devise</template>
          </template>
        </Column>
      </DataTable>
    </template>

    <template v-if="ecarts.reference">
      <template v-for="l in listes" :key="l.cle">
        <h4>{{ l.titre }}</h4>
        <DataTable
          :value="l.actes"
          size="small"
          :paginator="l.actes.length > TAILLE"
          :rows="TAILLE"
          class="liste"
          :data-test="`ecarts-${l.cle}`"
        >
          <Column field="code" header="Code" />
          <Column field="libelle" header="Libellé" />
          <Column field="categorie" header="Catégorie" />
          <Column header="Prix" class="nombre">
            <template #body="{ data }">{{ prix(data.prix, data.devise) }}</template>
          </Column>
        </DataTable>
      </template>
    </template>

    <template v-if="ecarts.textes.length">
      <h4>Libellés et catégories changés</h4>
      <DataTable
        :value="ecarts.textes"
        size="small"
        :paginator="ecarts.textes.length > TAILLE"
        :rows="TAILLE"
        class="liste"
        data-test="ecarts-textes"
      >
        <Column field="code" header="Code" />
        <Column header="Avant">
          <template #body="{ data }">
            {{ data.libelle_avant }}
            <span class="sy-muted bloc">{{ data.categorie_avant || 'Sans catégorie' }}</span>
          </template>
        </Column>
        <Column header="Après">
          <template #body="{ data }">
            {{ data.libelle }}
            <span class="sy-muted bloc">{{ data.categorie || 'Sans catégorie' }}</span>
          </template>
        </Column>
      </DataTable>
    </template>
  </div>
</template>

<style scoped>
.ecarts {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  min-width: 0;
}

p,
h4 {
  margin: 0;
}

h4 {
  margin-top: var(--sy-space-2);
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.liste :deep(.nombre) {
  font-variant-numeric: tabular-nums;
  text-align: right;
  white-space: nowrap;
}

.liste :deep(.nombre .p-datatable-column-header-content) {
  justify-content: flex-end;
}

.liste :deep(.p-datatable-table-container) {
  overflow-x: auto;
}
</style>
