<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'

import { useAuthStore } from '@/features/auth/stores/auth'
import type { Personne, Registre } from '@/features/registres/api/registres'
import { formatDate } from '@/shared/utils/dates'

/** The top of a person's page (interns D10): identity, « Corriger » and « Engager ». */
const props = defineProps<{
  registre: Registre
  personne: Personne
  /** Nothing waits for validation (interns D18). */
  libre: boolean
}>()
const emit = defineEmits<{ corriger: [] }>()

const auth = useAuthStore()
const peutIdentite = computed(
  () =>
    auth.can(`${props.registre}s.change_${props.registre}`) ||
    auth.can(`${props.registre}s.corriger_identite`),
)
const peutEngager = computed(
  () => auth.can('agents.add_agent') && !props.personne.agent && props.libre,
)
const feminin = computed(() => props.personne.sexe === 'F')

const identite = computed(() => {
  const s = props.personne
  const lignes: [string, string][] = [
    ['Sexe', feminin.value ? 'Féminin' : 'Masculin'],
    ['Naissance', `${formatDate(s.date_naissance)} à ${s.lieu_naissance}`],
    ['Nationalité', s.nationalite || '—'],
  ]
  if (s.telephone !== undefined) {
    lignes.push(['Téléphone', s.telephone || '—'], ['Courriel', s.courriel || '—'])
  }
  return lignes
})
</script>

<template>
  <section class="sy-card">
    <div class="tete">
      <h1 :data-test="`${registre}-nom`">{{ personne.nom_complet }}</h1>
      <Button
        v-if="peutIdentite"
        label="Corriger"
        icon="pi pi-pencil"
        size="small"
        text
        :data-test="`${registre}-corriger`"
        @click="emit('corriger')"
      />
      <Button
        v-if="peutEngager"
        as="router-link"
        :to="{ name: 'agents-nouveau', query: { [registre]: String(personne.id) } }"
        label="Engager"
        icon="pi pi-user-plus"
        size="small"
        class="engager"
        :data-test="`${registre}-engager`"
      />
    </div>
    <Message
      v-if="personne.agent"
      severity="info"
      :closable="false"
      class="engage"
      :data-test="`${registre}-agent`"
    >
      {{ feminin ? 'Engagée' : 'Engagé' }} comme agent :
      <RouterLink :to="{ name: 'agents-fiche', params: { id: personne.agent.id } }">
        <span class="sy-num">{{ personne.agent.matricule }}</span>
      </RouterLink>
    </Message>
    <dl class="identite" :data-test="`${registre}-identite`">
      <div v-for="[libelle, valeur] in identite" :key="libelle">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd>{{ valeur }}</dd>
      </div>
    </dl>
  </section>
</template>

<style scoped>
.tete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.tete h1 {
  margin: 0;
  font-size: 1.4rem;
}

.engager {
  margin-left: auto;
  text-decoration: none;
}

.engage {
  margin-top: var(--sy-space-3);
}

.engage a {
  color: inherit;
  font-weight: 600;
}

.identite {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(12rem, 100%), 1fr));
  gap: var(--sy-space-3);
  margin: var(--sy-space-3) 0 0;
}

.identite dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
