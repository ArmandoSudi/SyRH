<script setup lang="ts">
import { computed, ref } from 'vue'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { ApiError } from '@/shared/utils/http'
import { RECOIT_ALERTES } from '@/shared/utils/modules'

/**
 * « Mes préférences » (notifications D10): the user's own settings. For now, the daily email
 * digest of the new alerts, on by default.
 */
const auth = useAuthStore()
const toast = useToast()
const saving = ref(false)
const error = ref<string | null>(null)

// Local, so a failed save puts the switch back where the server has it.
const resume = ref(auth.user?.resume_quotidien ?? true)
const sansAdresse = computed(() => !auth.user?.email)

async function changer(value: boolean) {
  if (saving.value) return
  saving.value = true
  error.value = null
  try {
    await auth.updatePreferences({ resume_quotidien: value })
    resume.value = auth.user?.resume_quotidien ?? value
    toast.add({
      severity: 'success',
      summary: 'Préférences enregistrées',
      detail: value ? 'Vous recevrez le résumé quotidien.' : 'Vous ne recevrez plus le résumé.',
      life: 3000,
    })
  } catch (e) {
    resume.value = !value
    if (!(e instanceof ApiError && e.status === 401)) {
      error.value = 'Enregistrement impossible pour le moment. Réessayez dans un instant.'
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="sy-card panel">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-sliders-h" aria-hidden="true" /></span>
        Mes préférences
      </h2>
    </div>

    <Message v-if="error" severity="error" :closable="false" data-test="preferences-error">
      {{ error }}
    </Message>

    <div class="field">
      <ToggleSwitch
        v-model="resume"
        input-id="resume-quotidien"
        class="interrupteur"
        :disabled="saving"
        data-test="resume-quotidien"
        @update:model-value="changer"
      />
      <div>
        <label for="resume-quotidien">Recevoir le résumé quotidien par courriel</label>
        <p class="sy-muted aide">
          Chaque matin, après le calcul des alertes, un courriel liste les nouvelles alertes des
          types que vous recevez. Aucun courriel les jours sans nouvelle alerte.
        </p>
      </div>
    </div>

    <Message
      v-if="sansAdresse"
      severity="info"
      :closable="false"
      data-test="preferences-sans-adresse"
    >
      Aucune adresse électronique n'est enregistrée pour votre compte : demandez à l'administrateur
      système de l'ajouter pour recevoir le résumé.
    </Message>
    <Message
      v-else-if="!auth.can(RECOIT_ALERTES)"
      severity="secondary"
      :closable="false"
      data-test="preferences-sans-alertes"
    >
      Votre profil ne reçoit aucun type d'alerte pour le moment : aucun résumé ne vous est envoyé.
    </Message>
    <p v-else class="sy-muted" data-test="preferences-adresse">
      Adresse : <strong>{{ auth.user?.email }}</strong>
    </p>
  </section>
</template>

<style scoped>
.panel {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
  max-width: 40rem;
}

.field {
  display: flex;
  align-items: flex-start;
  gap: var(--sy-space-3);
}

/* The long label beside it must not squash the switch. */
.interrupteur {
  flex: none;
}

label {
  font-weight: 600;
}

.aide {
  margin: var(--sy-space-1) 0 0;
  font-size: 0.85rem;
}
</style>
