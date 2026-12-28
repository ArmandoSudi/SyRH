<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import TreeSelect from 'primevue/treeselect'

import { arbreUnites, type NoeudUnite } from '@/features/agents/components/unites'
import { fetchFormations, type Formation } from '@/features/formation/api/catalogue'
import {
  enregistrerBesoin,
  PRIORITES,
  type Besoin,
  type BesoinSaisie,
} from '@/features/formation/api/plans'
import { fetchUnites } from '@/features/referentiels/api/referentiels'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** A training a service asks for, added or corrected (training plan D1). */
const props = defineProps<{ besoin: Besoin | null; annee: number }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [texte: string] }>()

const form = reactive<BesoinSaisie>({
  annee: props.annee,
  unite: null,
  formation: null,
  agents: null,
  priorite: 'normale',
  motif: '',
})
const formations = ref<Formation[]>([])
const unites = ref<NoeudUnite[]>([])
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, async (ouvert) => {
  if (!ouvert) return
  effacer()
  const b = props.besoin
  Object.assign(form, {
    annee: b?.annee ?? props.annee,
    unite: b?.unite ?? null,
    formation: b?.formation ?? null,
    agents: b?.agents ?? null,
    priorite: b?.priorite ?? 'normale',
    motif: b?.motif ?? '',
  })
  await envoyer(async () => {
    const [lues, arbre] = await Promise.all([fetchFormations(), fetchUnites()])
    formations.value = lues.filter((f) => f.actif || f.id === b?.formation)
    unites.value = arbreUnites(arbre)
  })
})
const uniteSelection = computed({
  get: () => (form.unite ? { [String(form.unite)]: true } : null),
  set: (value: Record<string, boolean> | null) => {
    const key = Object.keys(value ?? {})[0]
    form.unite = key ? Number(key) : null
  },
})

async function enregistrer() {
  if (!(await envoyer(() => enregistrerBesoin(props.besoin?.id ?? null, { ...form })))) return
  visible.value = false
  emit('fait', props.besoin ? 'Besoin corrigé.' : 'Besoin enregistré.')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="besoin ? 'Corriger le besoin' : `Nouveau besoin pour ${annee}`"
    :draggable="false"
    :style="{ width: '40rem' }"
    :breakpoints="{ '720px': '94vw' }"
    data-test="besoin-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message
        v-for="m in [general, ...(errors.annee ?? [])].filter(Boolean)"
        :key="m!"
        severity="error"
        :closable="false"
        data-test="besoin-refus"
      >
        {{ m }}
      </Message>
      <div class="champ">
        <label for="besoin-formation">Formation</label>
        <Select
          v-model="form.formation"
          label-id="besoin-formation"
          :options="formations"
          option-label="intitule"
          option-value="id"
          filter
          placeholder="Choisir au catalogue"
          :invalid="Boolean(errors.formation)"
          data-test="besoin-formation"
        />
        <small v-for="m in errors.formation" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="champ">
        <label for="besoin-unite">Service demandeur</label>
        <TreeSelect
          v-model="uniteSelection"
          input-id="besoin-unite"
          :options="unites"
          filter
          placeholder="Choisir le service"
          :invalid="Boolean(errors.unite)"
          data-test="besoin-unite"
        />
        <small v-for="m in errors.unite" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="paire">
        <div class="champ">
          <label for="besoin-agents">Nombre d'agents</label>
          <InputNumber
            v-model="form.agents"
            input-id="besoin-agents"
            :min="1"
            :max="9999"
            :invalid="Boolean(errors.agents)"
            data-test="besoin-agents"
          />
          <small v-for="m in errors.agents" :key="m" class="erreur">{{ m }}</small>
        </div>
        <div class="champ">
          <label for="besoin-priorite">Priorité</label>
          <Select
            v-model="form.priorite"
            label-id="besoin-priorite"
            :options="PRIORITES"
            option-label="label"
            option-value="value"
          />
          <small v-for="m in errors.priorite" :key="m" class="erreur">{{ m }}</small>
        </div>
      </div>
      <div class="champ">
        <label for="besoin-motif">Pourquoi (facultatif)</label>
        <Textarea id="besoin-motif" v-model="form.motif" rows="2" maxlength="1000" />
        <small v-for="m in errors.motif" :key="m" class="erreur">{{ m }}</small>
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="besoin-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
