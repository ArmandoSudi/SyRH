<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'

import { fetchBulletins } from '@/features/paie/api/bulletins'
import { messagesErreur } from '@/features/validations/components/statuts'
import { nomMois } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

// Downloads the payslips of a month with saved figures: everyone's, or an agent's (payslip D24). The
// file of the whole staff takes a few seconds: the button shows it.
const props = defineProps<{
  mois: string
  agent?: { id: number; nom: string }
  /** The label written out for an agent too, outside of a table. */
  libelle?: boolean
}>()

const enCours = ref(false)
const refus = ref<string | null>(null)

const texte = computed(() => {
  if (!props.agent) return 'Bulletins de paie'
  return props.libelle ? 'Bulletin de paie' : undefined
})
const description = computed(() => {
  const mois = nomMois(props.mois)
  return props.agent
    ? `Télécharger le bulletin de ${props.agent.nom}, ${mois}`
    : `Télécharger les bulletins de paie, ${mois}`
})

async function demander() {
  if (enCours.value) return
  enCours.value = true
  refus.value = null
  try {
    telecharger(await fetchBulletins(props.mois, props.agent?.id))
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    enCours.value = false
  }
}
</script>

<template>
  <span class="bulletin">
    <Button
      :label="texte"
      icon="pi pi-file-pdf"
      severity="secondary"
      :outlined="Boolean(texte)"
      :text="!texte"
      size="small"
      :loading="enCours"
      :aria-label="description"
      :title="description"
      :data-test="agent ? 'bulletin-agent' : 'bulletins'"
      @click="demander"
    />
    <small v-if="refus" class="refus" role="alert" data-test="bulletin-refus">{{ refus }}</small>
  </span>
</template>

<style scoped>
.bulletin {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--sy-space-1);
}

.refus {
  color: var(--p-red-500, #d33);
  font-size: 0.8rem;
  white-space: normal;
}
</style>
