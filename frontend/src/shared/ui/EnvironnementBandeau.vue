<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { request } from '@/shared/utils/http'

/** Says on every page that this is not the production (production D3). */
const TEXTES: Record<string, string> = {
  test: "Environnement de test : n'y saisissez pas de vraies données.",
  formation: "Environnement de formation : n'y saisissez pas de vraies données.",
}
const texte = ref<string>()

onMounted(async () => {
  try {
    const { environnement } = await request<{ environnement: string }>('/api/health/')
    texte.value = TEXTES[environnement]
  } catch {
    // The page itself says that the server does not answer.
  }
})
</script>

<template>
  <p v-if="texte" class="bandeau" data-test="environnement">{{ texte }}</p>
</template>

<style scoped>
.bandeau {
  margin: 0;
  padding: var(--sy-space-1) var(--sy-space-4);
  background: var(--sy-orange);
  color: var(--sy-on-orange);
  font-size: 0.85rem;
  font-weight: 600;
  text-align: center;
}
</style>
