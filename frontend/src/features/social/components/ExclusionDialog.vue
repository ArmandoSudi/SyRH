<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AutoComplete, { type AutoCompleteCompleteEvent } from 'primevue/autocomplete'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'

import { searchAgents, type AgentResume } from '@/features/agents/api/agents'
import { agentLibelle } from '@/features/agents/components/documents'
import { fetchCouverture, type Personne } from '@/features/social/api/bons'
import { saisirExclusion } from '@/features/social/api/exclusions'
import { messagesErreur } from '@/features/validations/components/statuts'
import { localDate } from '@/shared/utils/dates'

import { useEnvoi } from '@/shared/forms/useEnvoi'

/** Somebody to exclude from medical cover, or a whole family (exclusions D1, D2). */
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

/** The text while it is typed, then the agent chosen. */
const choix = ref<AgentResume | string | null>(null)
const agent = computed(() => (typeof choix.value === 'object' ? choix.value : null))
const FAMILLE = 'famille'
const qui = ref<string | null>(null)
const debut = ref<Date | null>(null)
const fin = ref<Date | null>(null)
const motif = ref('')
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  choix.value = null
  debut.value = new Date()
  fin.value = null
  motif.value = ''
})

const suggestions = ref<AgentResume[]>([])
let recherche = 0
async function complete(event: AutoCompleteCompleteEvent) {
  const call = ++recherche
  try {
    const page = await searchAgents({ q: event.query, taille: 20 })
    if (call === recherche) suggestions.value = page.results
  } catch {
    if (call === recherche) suggestions.value = []
  }
}

const personnes = ref<Personne[]>([])
let lecture = 0
watch(
  () => agent.value?.id,
  async (id) => {
    const n = ++lecture
    personnes.value = []
    qui.value = null
    if (!id) return
    try {
      const lue = await fetchCouverture(id, localDate(new Date()))
      if (n === lecture) personnes.value = lue.personnes
    } catch (e) {
      if (n === lecture) general.value = messagesErreur(e).join(' ')
    }
  },
)
const options = computed(() => [
  ...personnes.value.map((p) => ({
    value: `${p.lien}:${p.id}`,
    label: `${p.nom} — ${p.lien_libelle}`,
  })),
  ...(personnes.value.length ? [{ value: FAMILLE, label: "L'agent et toute sa famille" }] : []),
])

async function enregistrer() {
  if (agent.value && !qui.value) {
    errors.value = { beneficiaire: ['Choisissez qui est exclu.'] }
    return
  }
  const [lien, id] = qui.value?.split(':') ?? []
  const fait = await envoyer(() =>
    saisirExclusion({
      agent: agent.value?.id ?? null,
      famille: qui.value === FAMILLE,
      conjoint: lien === 'conjoint' ? Number(id) : null,
      enfant: lien === 'enfant' ? Number(id) : null,
      date_debut: debut.value && localDate(debut.value),
      date_fin: fin.value && localDate(fin.value),
      motif: motif.value.trim(),
    }),
  )
  if (!fait) return
  visible.value = false
  emit('fait')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Nouvelle exclusion"
    :draggable="false"
    :style="{ width: '36rem' }"
    :breakpoints="{ '680px': '94vw' }"
    data-test="exclusion-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      <div class="champ">
        <label for="exclusion-agent">Agent</label>
        <AutoComplete
          v-model="choix"
          input-id="exclusion-agent"
          fluid
          force-selection
          :suggestions="suggestions"
          :option-label="agentLibelle"
          placeholder="Matricule ou nom"
          empty-search-message="Aucun agent trouvé."
          :invalid="Boolean(errors.agent)"
          data-test="exclusion-agent"
          @complete="complete"
        />
        <small v-for="m in errors.agent" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="champ">
        <label for="exclusion-qui">Qui est exclu</label>
        <Select
          v-model="qui"
          label-id="exclusion-qui"
          :options="options"
          option-label="label"
          option-value="value"
          :disabled="!options.length"
          placeholder="Une personne ou la famille"
          aria-label="Qui est exclu"
          :invalid="Boolean(errors.beneficiaire)"
          data-test="exclusion-qui"
        />
        <small v-for="m in errors.beneficiaire" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="paire">
        <div class="champ">
          <label for="exclusion-debut">Premier jour</label>
          <DatePicker
            v-model="debut"
            input-id="exclusion-debut"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            :invalid="Boolean(errors.date_debut)"
            data-test="exclusion-debut"
          />
          <small v-for="m in errors.date_debut" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="exclusion-fin">Dernier jour (facultatif)</label>
          <DatePicker
            v-model="fin"
            input-id="exclusion-fin"
            date-format="dd/mm/yy"
            show-icon
            icon-display="input"
            show-button-bar
            :min-date="debut ?? undefined"
            :invalid="Boolean(errors.date_fin)"
            data-test="exclusion-fin"
          />
          <small v-for="m in errors.date_fin" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="champ">
        <label for="exclusion-motif">Motif</label>
        <Textarea
          id="exclusion-motif"
          v-model="motif"
          rows="2"
          maxlength="255"
          :invalid="Boolean(errors.motif)"
          data-test="exclusion-motif"
        />
        <small v-for="m in errors.motif" :key="m" class="erreur">{{ m }}</small>
      </div>
      <p class="sy-muted note">
        Votre supérieur la valide, puis la Direction RH l'approuve. Les bons déjà émis restent
        valables : ils passent dans « À revoir ».
      </p>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Soumettre"
          icon="pi pi-send"
          type="submit"
          :loading="sending"
          data-test="exclusion-soumettre"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
