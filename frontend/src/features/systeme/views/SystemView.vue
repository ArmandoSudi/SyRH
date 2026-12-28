<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchHealth, type Health } from '@/features/systeme/api/health'
import SauvegardesCard from '@/features/systeme/components/SauvegardesCard.vue'
import { fetchMessagerie } from '@/features/systeme/api/messagerie'

const health = ref<Health | null>(null)
const error = ref<string | null>(null)
/** Where the emails go through (payslips by email D14). */
const envoi = ref<string | null>(null)

onMounted(async () => {
  try {
    health.value = await fetchHealth()
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
  try {
    envoi.value = (await fetchMessagerie()).source_libelle ?? null
  } catch {
    envoi.value = null
  }
})
</script>

<template>
  <div>
    <section class="sy-card status" aria-live="polite">
      <div class="sy-card-header">
        <h2 class="sy-card-title">
          <span class="sy-icon"><i class="pi pi-database" aria-hidden="true" /></span>
          État du système
        </h2>
      </div>
      <p v-if="error" class="ko" data-test="error">API injoignable : {{ error }}</p>
      <dl v-else-if="health" data-test="health">
        <dt>API</dt>
        <dd class="ok">{{ health.status }}</dd>
        <dt>Base de données</dt>
        <dd>{{ health.database.vendor }} {{ health.database.version }}</dd>
        <dt>Nom de la base</dt>
        <dd>{{ health.database.name }}</dd>
        <template v-if="envoi">
          <dt>Messages</dt>
          <dd data-test="systeme-messagerie">
            {{ envoi }} — <RouterLink to="/messagerie">Messagerie</RouterLink>
          </dd>
        </template>
      </dl>
      <p v-else class="sy-muted">Vérification en cours…</p>
    </section>
    <SauvegardesCard />
  </div>
</template>

<style scoped>
.status {
  max-width: 36rem;
}

dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.5rem 1.5rem;
  margin: 0;
}

dt {
  color: var(--sy-muted);
}

dd {
  margin: 0;
  min-width: 0;
  overflow-wrap: anywhere;
}

.ok {
  color: var(--sy-success);
  font-weight: 600;
}

.ko {
  color: var(--sy-danger);
}
</style>
