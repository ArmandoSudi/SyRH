<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Paginator from 'primevue/paginator'

import { montant } from '@/features/paie/api/calcul'
import type { ColonneEtat, RangEtat, TableauEtat } from '@/features/paie/api/etats'

// A table of a register or of a return. A livre de paie has thousands of rows: they come by pages,
// and a page that begins within a group says which.
const props = defineProps<{ tableau: TableauEtat; rangs: RangEtat[] }>()

const PAR_PAGE = 50
const debut = ref(0)
watch(
  () => props.rangs,
  () => (debut.value = 0),
)

const page = computed(() => {
  const rangs = props.rangs.slice(debut.value, debut.value + PAR_PAGE)
  if (!debut.value || !rangs.length || ['titre', 'total'].includes(rangs[0]!.genre)) return rangs
  const titres = props.rangs.slice(0, debut.value).filter((r) => r.genre === 'titre')
  const avant = titres[titres.length - 1]
  if (!avant) return rangs
  return [{ ...avant, valeurs: [`${avant.valeurs[0]} (suite)`] }, ...rangs]
})

function texte(valeur: string | number | null, colonne: ColonneEtat): string {
  if (valeur === null) return ''
  if (colonne.genre === 'texte' || !/^-?\d+(\.\d+)?$/.test(String(valeur))) return String(valeur)
  if (colonne.genre === 'montant') return montant(String(valeur)).replace('-', '−')
  if (colonne.genre === 'taux') return `${Number(valeur).toLocaleString('fr-FR')} %`
  return String(valeur)
}
</script>

<template>
  <section class="tableau" data-test="etat-tableau">
    <h3>{{ tableau.titre }}</h3>
    <p v-if="!rangs.length" class="sy-muted" data-test="etat-vide">Aucune ligne.</p>
    <div v-else class="defile" tabindex="0" role="region" :aria-label="tableau.titre">
      <table>
        <thead>
          <tr>
            <th
              v-for="(c, n) in tableau.colonnes"
              :key="n"
              scope="col"
              :class="{ droite: c.genre !== 'texte' }"
            >
              {{ c.libelle }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(rang, n) in page"
            :key="debut + n"
            :class="rang.genre"
            :data-test="`etat-${rang.genre}`"
          >
            <th v-if="rang.genre === 'titre'" :colspan="tableau.colonnes.length" scope="colgroup">
              {{ rang.valeurs[0] }}
            </th>
            <template v-else>
              <td
                v-for="(c, i) in tableau.colonnes"
                :key="i"
                :class="{ droite: c.genre !== 'texte', 'sy-num': c.genre !== 'texte' }"
              >
                {{ texte(rang.valeurs[i] ?? null, c) }}
              </td>
            </template>
          </tr>
        </tbody>
      </table>
    </div>
    <Paginator
      v-if="rangs.length > PAR_PAGE"
      v-model:first="debut"
      :rows="PAR_PAGE"
      :total-records="rangs.length"
      template="FirstPageLink PrevPageLink CurrentPageReport NextPageLink LastPageLink"
      current-page-report-template="Page {currentPage} sur {totalPages}"
    />
  </section>
</template>

<style scoped>
.tableau {
  margin-top: var(--sy-space-4);
}

h3 {
  margin: 0 0 var(--sy-space-2);
  font-size: 1rem;
}

.defile {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.875rem;
}

th,
td {
  padding: 0.4rem 0.6rem;
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
  vertical-align: top;
}

thead th {
  vertical-align: bottom;
  font-weight: 600;
}

/* One line a row: a wide table scrolls. */
td,
thead th {
  white-space: nowrap;
}

.droite {
  text-align: right;
}

.titre th {
  padding-top: var(--sy-space-3);
  font-weight: 600;
}

.sous_total td {
  font-weight: 600;
}

.total td {
  border-top: 2px solid currentcolor;
  font-weight: 700;
}
</style>
