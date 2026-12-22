<script setup lang="ts">
import Message from 'primevue/message'

import { signe, type RappelDouble } from '@/features/paie/api/calcul'
import { nomMois } from '@/shared/utils/dates'

// What changed in the months the official payroll paid: named, never paid (parallel run D20).
defineProps<{ rappels: RappelDouble[] }>()

const texte = (r: RappelDouble) => {
  const combien = r.net === null ? 'à compléter' : `${signe(r.net)} USD`
  return `${r.agent_nom} (${r.matricule}), ${nomMois(r.mois)}, ${combien}`
}
</script>

<template>
  <Message severity="warn" :closable="false" data-test="rappels-double">
    Non réglé par SyRH, la paie officielle ayant payé ces mois :
    {{ rappels.map(texte).join(' ; ') }}. Vérifiez ce que l'agent a reçu, puis saisissez ce qui est
    dû ou à retenir dans « Éléments du mois ».
  </Message>
</template>
