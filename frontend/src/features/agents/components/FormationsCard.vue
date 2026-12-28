<script setup lang="ts">
import { ref, watch } from 'vue'
import Message from 'primevue/message'
import Tag from 'primevue/tag'

import {
  ETAT_SEVERITE,
  fetchFormationsAgent,
  type FormationsAgent,
} from '@/features/formation/api/sessions'
import IssueFormation from '@/features/formation/components/IssueFormation.vue'
import { formatDate } from '@/shared/utils/dates'

/** The trainings and the skills of the agent's record (training results D7, D8). Read only. */
const props = defineProps<{ agentId: number }>()

const lues = ref<FormationsAgent | null>(null)
const error = ref<string | null>(null)
watch(
  () => props.agentId,
  async (id) => {
    lues.value = null
    error.value = null
    try {
      const reponse = await fetchFormationsAgent(id)
      if (id === props.agentId) lues.value = reponse
    } catch (e) {
      if (id === props.agentId) error.value = e instanceof Error ? e.message : String(e)
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="sy-card" data-test="fiche-formations">
    <h2 class="sy-card-title titre-carte">
      <i class="pi pi-graduation-cap" aria-hidden="true" />
      Formations
    </h2>
    <Message v-if="error" severity="error" :closable="false">
      Les formations n'ont pas pu être chargées : {{ error }}
    </Message>
    <p v-else-if="!lues" class="sy-muted">Chargement…</p>
    <p v-else-if="!lues.formations.length" class="sy-muted" data-test="formations-vide">
      Aucune formation enregistrée.
    </p>
    <template v-else>
      <ol class="historique">
        <li v-for="f in lues.formations" :key="f.id" data-test="formation-suivie">
          <span class="genre">{{ f.formation }}</span>
          <span class="sy-num">
            du {{ formatDate(f.date_debut) }} au {{ formatDate(f.date_fin)
            }}<template v-if="f.heures">, {{ f.heures }} h</template>
          </span>
          <span class="sy-muted">{{ f.organisme }}, {{ f.lieu }}</span>
          <IssueFormation v-if="f.presence" :issue="f" :agent="agentId" />
          <Tag
            v-else
            class="etat"
            :value="
              {
                prevue: 'À venir',
                en_cours: 'En cours',
                terminee: 'Résultat attendu',
                annulee: '',
              }[f.etat]
            "
            :severity="ETAT_SEVERITE[f.etat]"
          />
        </li>
      </ol>
      <div v-if="lues.competences.length" class="competences" data-test="competences">
        <h3>Compétences acquises</h3>
        <ul>
          <li v-for="c in lues.competences" :key="c">{{ c }}</li>
        </ul>
      </div>
    </template>
  </section>
</template>

<style scoped>
.titre-carte {
  margin: 0 0 var(--sy-space-4);
}

.historique {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.historique li {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  padding-left: var(--sy-space-3);
  border-left: 2px solid var(--sy-border);
  overflow-wrap: break-word;
}

.genre {
  font-weight: 600;
}

.etat {
  align-self: flex-start;
}

.competences h3 {
  margin: var(--sy-space-4) 0 var(--sy-space-2);
  font-size: 1rem;
}

.competences ul {
  margin: 0;
  padding-left: var(--sy-space-4);
}
</style>
