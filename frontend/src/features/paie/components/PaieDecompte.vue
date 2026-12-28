<script setup lang="ts">
import { computed } from 'vue'
import Message from 'primevue/message'

import { montant } from '@/features/paie/api/calcul'
import type { PaieDecompte } from '@/features/paie/api/decomptes'
import { deMois, formatDate } from '@/shared/utils/dates'

// The pay of the month with a final settlement: what is due, what is withheld, what remains owed
// (final settlement D11, D12, D17).
const props = defineProps<{ paie: PaieDecompte }>()

interface Ligne {
  cle: string
  libelle: string
  note?: string
  /** On the net pay. */
  effet: number
}

const jours = (n: number | string) => {
  const valeur = Number(n)
  return `${valeur.toLocaleString('fr-FR')} jour${Math.abs(valeur) >= 2 ? 's' : ''}`
}

const suite = computed<Ligne[]>(() => {
  const p = props.paie
  const decompte = p.elements
    .filter((e) => e.decompte)
    .map((e, n) => ({
      cle: `d${n}`,
      libelle: e.libelle,
      note:
        e.mensuel && e.quantite
          ? `${jours(e.quantite)}, sur ${montant(e.mensuel)} par mois`
          : e.motif,
      effet: Number(e.montant) * (e.nature === 'retenue' ? -1 : 1),
    }))
  const rappels = p.rappels.map((r) => ({
    cle: `r${r.mois}`,
    libelle: `Rappel ${deMois(r.mois)}`,
    note: r.causes.map((c) => c.detail).join(' ; '),
    effet: Number(r.net),
  }))
  const cnss = p.rattrapages.map((r) => ({
    cle: `c${r.mois}`,
    libelle: `CNSS ${deMois(r.mois)}`,
    note: 'affiliation en cours à ce moment-là',
    effet: -Number(r.montant),
  }))
  const prets = p.prets.map((r) => ({
    cle: `p${r.pret}`,
    libelle: `${r.libelle} de ${montant(r.total)} USD`,
    note: Number(r.reste) ? `il reste ${montant(r.reste)} USD` : 'remboursé',
    effet: -Number(r.montant),
  }))
  const trop = p.trop_percu
    ? [
        {
          cle: 'trop',
          libelle: 'Trop-perçu',
          note: Number(p.trop_percu.reste)
            ? `il reste ${montant(p.trop_percu.reste)} USD`
            : undefined,
          effet: Number(p.trop_percu.reporte) - Number(p.trop_percu.repris),
        },
      ]
    : []
  return [...decompte, ...rappels, ...trop, ...cnss, ...prets]
})

/** The month worked, contributions withheld: what the other lines leave of the net pay. */
const mois = computed(
  () => Number(props.paie.net) - suite.value.reduce((somme, l) => somme + l.effet, 0),
)
const signe = (v: number) => `${v < 0 ? '−' : ''}${montant(Math.abs(v).toFixed(2))}`
const reste = computed(() => Number(props.paie.decompte?.reste_du ?? 0))
</script>

<template>
  <section class="paie" data-test="decompte-paie">
    <h3>{{ paie.payee ? 'Payé avec' : 'Estimation de' }} la paie {{ deMois(paie.mois) }}</h3>
    <Message
      v-if="paie.problemes.length"
      severity="warn"
      :closable="false"
      data-test="decompte-problemes"
    >
      <p v-for="probleme in paie.problemes" :key="probleme">{{ probleme }}</p>
    </Message>
    <table v-else>
      <tbody>
        <tr v-if="paie.jours_service" data-test="decompte-mois">
          <td>
            Paie du mois
            <div class="sy-muted petit">{{ jours(paie.jours_dus) }} dus, cotisations déduites</div>
          </td>
          <td class="droite sy-num">{{ signe(mois) }}</td>
        </tr>
        <tr v-for="l in suite" :key="l.cle" data-test="decompte-ligne">
          <td>
            {{ l.libelle }}
            <div v-if="l.note" class="sy-muted petit">{{ l.note }}</div>
          </td>
          <td class="droite sy-num">{{ signe(l.effet) }}</td>
        </tr>
      </tbody>
      <tfoot>
        <tr data-test="decompte-net">
          <th scope="row">Net à payer (USD)</th>
          <td class="droite sy-num">{{ montant(paie.net) }}</td>
        </tr>
      </tfoot>
    </table>
    <Message
      v-if="!paie.problemes.length && reste"
      severity="warn"
      :closable="false"
      data-test="decompte-reste"
    >
      L'agent doit encore <strong class="sy-num">{{ montant(String(reste)) }} USD</strong>, que
      cette paie ne peut pas retenir.
    </Message>
    <p v-if="!paie.payee && paie.decompte" class="sy-muted petit">
      Aux chiffres du jour, pour une sortie le {{ formatDate(paie.decompte.sortie) }}.
    </p>
  </section>
</template>

<style scoped>
.paie {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
}

h3,
p {
  margin: 0;
}

h3 {
  font-size: 1rem;
}

table {
  width: 100%;
  border-collapse: collapse;
}

td,
th {
  padding: var(--sy-space-2);
  border-bottom: 1px solid var(--sy-border);
  text-align: left;
  vertical-align: top;
}

.droite {
  text-align: right;
  white-space: nowrap;
}

tfoot .droite {
  font-weight: 600;
}

.petit {
  font-size: 0.85rem;
}
</style>
