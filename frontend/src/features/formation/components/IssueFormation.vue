<script setup lang="ts">
import { computed } from 'vue'
import Tag from 'primevue/tag'

import { documentUrl } from '@/features/agents/api/documents'
import {
  PRESENCES,
  RESULTAT_SEVERITE,
  RESULTATS,
  type Issue,
} from '@/features/formation/api/sessions'

/** What came of a training for an agent: attendance, result, certificate. */
const props = defineProps<{ issue: Issue; agent: number }>()
const libelle = <T extends string>(choix: { value: T; label: string }[], valeur: string) =>
  choix.find((c) => c.value === valeur)?.label ?? ''
const presence = computed(() => {
  const nom = libelle(PRESENCES, props.issue.presence)
  return props.issue.heures_suivies ? `${nom} : ${props.issue.heures_suivies} h` : nom
})
</script>

<template>
  <span v-if="issue.presence" class="issue" data-test="issue">
    <span class="ligne">
      <Tag
        v-if="issue.resultat"
        :value="libelle(RESULTATS, issue.resultat)"
        :severity="RESULTAT_SEVERITE[issue.resultat]"
      />
      <!-- The usual case goes without saying. -->
      <span v-if="issue.presence !== 'present'" class="sy-muted">{{ presence }}</span>
    </span>
    <a
      v-if="issue.certificat"
      :href="documentUrl(agent, issue.certificat.id)"
      target="_blank"
      rel="noopener"
      data-test="certificat"
    >
      <i class="pi pi-file" aria-hidden="true" />
      {{ issue.certificat_intitule || issue.certificat.nom }}
    </a>
  </span>
</template>

<style scoped>
.issue {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}
</style>
