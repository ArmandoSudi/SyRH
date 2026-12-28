<script setup lang="ts">
import { ref, watch } from 'vue'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import { searchAgents, type AgentResume } from '@/features/agents/api/agents'
import { agentLibelle } from '@/features/agents/components/documents'
import { inscrireAgents } from '@/features/formation/api/sessions'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** Several agents enrolled together, or none (training sessions D6). */
const props = defineProps<{ session: number }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [nombre: number] }>()

const agents = ref<AgentResume[]>([])
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  agents.value = []
})

const suggestions = ref<AgentResume[]>([])
let recherche = 0
async function complete(event: AutoCompleteCompleteEvent) {
  const call = ++recherche
  try {
    const page = await searchAgents({ q: event.query, taille: 20 })
    if (call !== recherche) return
    const choisis = new Set(agents.value.map((a) => a.id))
    suggestions.value = page.results.filter((a) => !choisis.has(a.id))
  } catch {
    if (call === recherche) suggestions.value = []
  }
}

async function inscrire() {
  const ids = agents.value.map((a) => a.id)
  if (!(await envoyer(() => inscrireAgents(props.session, ids)))) return
  visible.value = false
  emit('fait', ids.length)
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Inscrire des agents"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '640px': '94vw' }"
    data-test="inscrire-dialog"
  >
    <form class="form" novalidate @submit.prevent="inscrire">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <div class="champ">
        <label for="inscrire-agents">Agents</label>
        <AutoComplete
          v-model="agents"
          input-id="inscrire-agents"
          multiple
          fluid
          :suggestions="suggestions"
          :option-label="agentLibelle"
          :placeholder="agents.length ? undefined : 'Matricule ou nom'"
          empty-search-message="Aucun agent trouvé."
          :invalid="Boolean(errors.agents)"
          data-test="inscrire-agents"
          @complete="complete"
        />
        <small v-for="m in errors.agents" :key="m" class="erreur">{{ m }}</small>
      </div>
      <p class="sy-muted note">Votre supérieur valide ensuite chaque inscription.</p>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Inscrire"
          icon="pi pi-send"
          type="submit"
          :loading="sending"
          data-test="inscrire-envoyer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
