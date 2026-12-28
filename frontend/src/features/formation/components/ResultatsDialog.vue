<script setup lang="ts">
import { ref, watch } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'

import {
  enregistrerResultats,
  PRESENCES,
  RESULTATS,
  type LigneResultat,
  type Participant,
} from '@/features/formation/api/sessions'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** The attendance and result of every agent of a session, all or none (training results D4). */
const props = defineProps<{ session: number; heures: number; participants: Participant[] }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ fait: [] }>()

const lignes = ref<(LigneResultat & { nom: string })[]>([])
const { errors, general, sending, effacer, envoyer } = useEnvoi()
watch(visible, (ouvert) => {
  if (!ouvert) return
  effacer()
  // Most agents come and pass: only the exceptions are to change.
  lignes.value = props.participants.map((p) => ({
    id: p.id,
    nom: p.agent_nom,
    presence: p.presence || 'present',
    heures_suivies: p.heures_suivies,
    resultat: p.resultat || (p.presence === 'absent' ? '' : 'reussite'),
  }))
})

function changerPresence(ligne: LigneResultat) {
  if (ligne.presence === 'absent') ligne.resultat = ''
  else if (!ligne.resultat) ligne.resultat = 'reussite'
}

async function enregistrer() {
  const corps = lignes.value.map(({ id, presence, heures_suivies, resultat }) => ({
    id,
    presence,
    heures_suivies: presence === 'partiel' ? heures_suivies : null,
    resultat,
  }))
  if (!(await envoyer(() => enregistrerResultats(props.session, corps)))) return
  visible.value = false
  emit('fait')
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Présences et résultats"
    :draggable="false"
    :style="{ width: '52rem' }"
    :breakpoints="{ '900px': '94vw' }"
    data-test="resultats-dialog"
  >
    <form class="form" novalidate @submit.prevent="enregistrer">
      <Message
        v-for="m in [general, ...(errors.lignes ?? [])].filter(Boolean)"
        :key="m!"
        severity="error"
        :closable="false"
        data-test="resultats-refus"
      >
        {{ m }}
      </Message>
      <p class="sy-muted">
        Changez seulement ce qui diffère : la session dure {{ heures }} heures.
      </p>
      <div
        v-for="ligne in lignes"
        :key="ligne.id"
        class="ligne"
        role="group"
        :aria-label="ligne.nom"
        data-test="resultat-ligne"
      >
        <strong class="nom">{{ ligne.nom }}</strong>
        <Select
          v-model="ligne.presence"
          :options="PRESENCES"
          option-label="label"
          option-value="value"
          :aria-label="`Présence de ${ligne.nom}`"
          data-test="resultat-presence"
          @update:model-value="changerPresence(ligne)"
        />
        <InputNumber
          v-if="ligne.presence === 'partiel'"
          v-model="ligne.heures_suivies"
          :min="1"
          :max="heures - 1"
          suffix=" h"
          placeholder="Heures suivies"
          :aria-label="`Heures suivies par ${ligne.nom}`"
          class="heures"
          data-test="resultat-heures"
        />
        <Select
          v-if="ligne.presence !== 'absent'"
          v-model="ligne.resultat"
          :options="RESULTATS"
          option-label="label"
          option-value="value"
          :aria-label="`Résultat de ${ligne.nom}`"
          data-test="resultat-choix"
        />
      </div>
      <div class="actions">
        <Button label="Annuler" severity="secondary" text type="button" @click="visible = false" />
        <Button
          label="Enregistrer"
          icon="pi pi-check"
          type="submit"
          :loading="sending"
          data-test="resultats-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped src="@/shared/forms/form.css"></style>
<style scoped>
.ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
  padding-bottom: var(--sy-space-3);
  border-bottom: 1px solid var(--sy-border);
}

.nom {
  flex: 1 1 14rem;
}

.heures :deep(input) {
  width: 9rem;
}
</style>
