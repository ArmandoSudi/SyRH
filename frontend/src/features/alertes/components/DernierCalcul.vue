<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Message from 'primevue/message'

import { fetchDerniereExecution, type Execution } from '@/features/alertes/api/alertes'
import { formatDate, localDate } from '@/shared/utils/dates'

/**
 * « Dernier calcul le … » (alert engine D15, D17): the last run of the engine, red when it
 * failed, with its error for administrators and its warnings. Shown on the « Alertes » page
 * and beside the alert types in Référentiels, where the administrator reads it.
 */
const execution = ref<Execution | null>(null)
const charge = ref(false)

onMounted(async () => {
  try {
    execution.value = await fetchDerniereExecution()
  } catch {
    execution.value = null
  } finally {
    charge.value = true
  }
})

type Severite = 'warn' | 'error' | 'info' | 'secondary'
const calcul = computed((): { texte: string; severity: Severite } => {
  const e = execution.value
  if (!e) return { texte: 'Aucun calcul des alertes n’a encore eu lieu.', severity: 'warn' }
  const quand = `Dernier calcul le ${formatDate(e.jour)}`
  if (e.etat === 'echouee') return { texte: `${quand} : échoué.`, severity: 'error' }
  if (e.etat === 'en_cours') return { texte: `${quand} : en cours.`, severity: 'info' }
  const t = e.totaux
  const bilan = `${t.ouvertes} ouverte(s), ${t.echues} échue(s), ${t.resolues} résolue(s)`
  if (e.jour < localDate(new Date())) {
    return { texte: `${quand}, pas encore aujourd’hui (${bilan}).`, severity: 'warn' }
  }
  return { texte: `${quand} (${bilan}).`, severity: 'secondary' }
})
</script>

<template>
  <Message
    v-if="charge"
    :severity="calcul.severity"
    :closable="false"
    class="calcul"
    data-test="alertes-calcul"
  >
    <span>{{ calcul.texte }}</span>
    <pre v-if="execution?.erreur" class="erreur" data-test="alertes-erreur">{{
      execution.erreur
    }}</pre>
    <ul v-if="execution?.avertissements.length" class="avertissements">
      <li v-for="message in execution.avertissements" :key="message">{{ message }}</li>
    </ul>
  </Message>
</template>

<style scoped>
.calcul :deep(.p-message-text) {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.erreur {
  margin: 0;
  max-height: 12rem;
  overflow: auto;
  font-size: 0.8rem;
  white-space: pre-wrap;
}

.avertissements {
  margin: 0;
  padding-left: 1.2rem;
}
</style>
