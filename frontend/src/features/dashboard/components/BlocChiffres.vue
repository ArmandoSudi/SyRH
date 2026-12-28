<script setup lang="ts" generic="T">
import { onMounted, ref, type Ref } from 'vue'
import Message from 'primevue/message'

import { messagesErreur } from '@/features/validations/components/statuts'

/** A block of the dashboard: it reads its own figures, and fails alone (dashboard D8). */
const props = defineProps<{ titre: string; icone: string; lire: () => Promise<T> }>()

const donnees = ref(null) as Ref<T | null>
const erreur = ref<string | null>(null)
onMounted(async () => {
  try {
    donnees.value = await props.lire()
  } catch (e) {
    erreur.value = messagesErreur(e).join(' ')
  }
})
</script>

<template>
  <section class="bloc">
    <Message v-if="erreur" severity="error" :closable="false" data-test="bloc-erreur">
      {{ titre }} : {{ erreur }}
    </Message>
    <slot v-else-if="donnees" :donnees="donnees" />
    <article v-else class="sy-card" aria-busy="true">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i :class="icone" aria-hidden="true" /></span>
        {{ titre }}
      </h2>
      <p class="sy-muted">Chargement…</p>
    </article>
  </section>
</template>

<style scoped>
.bloc {
  min-width: 0;
}
</style>
