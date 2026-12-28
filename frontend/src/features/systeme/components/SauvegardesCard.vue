<script setup lang="ts">
import { onMounted, ref } from 'vue'
import Message from 'primevue/message'

import { fetchSauvegardes, type EtatSauvegardes } from '@/features/systeme/api/sauvegarde'
import { messagesErreur } from '@/features/validations/components/statuts'

/** The backups, their copy on another site and the last restore test (backups D7). */
const etat = ref<EtatSauvegardes | null>(null)
const erreur = ref<string | null>(null)

const quand = (instant: string) =>
  new Date(instant).toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' })
const taille = (octets: number) =>
  `${(octets / 1_048_576).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} Mo`

onMounted(async () => {
  try {
    etat.value = await fetchSauvegardes()
  } catch (e) {
    erreur.value = messagesErreur(e).join(' ')
  }
})
</script>

<template>
  <section class="sy-card" data-test="sauvegardes">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-shield" aria-hidden="true" /></span>
        Sauvegardes
      </h2>
    </div>
    <Message v-if="erreur" severity="error" :closable="false">{{ erreur }}</Message>
    <p v-else-if="!etat" class="sy-muted">Vérification en cours…</p>
    <template v-else>
      <Message
        v-for="probleme in etat.problemes"
        :key="probleme"
        severity="warn"
        :closable="false"
        class="probleme"
        data-test="sauvegarde-probleme"
      >
        {{ probleme }}
      </Message>
      <dl v-if="etat.sauvegarde || etat.essai">
        <template v-if="etat.sauvegarde">
          <dt>Dernière sauvegarde</dt>
          <dd>{{ quand(etat.sauvegarde.debut) }}, {{ taille(etat.sauvegarde.taille) }}</dd>
          <dt>Copie hors site</dt>
          <dd>{{ etat.sauvegarde.copie.ok ? 'Faite' : 'Non faite' }}</dd>
        </template>
        <template v-if="etat.essai">
          <dt>Dernier essai de restauration</dt>
          <dd>
            {{ quand(etat.essai.debut) }},
            {{ etat.essai.ok ? `réussi en ${etat.essai.secondes} s` : 'échoué' }}
          </dd>
        </template>
      </dl>
    </template>
  </section>
</template>

<style scoped>
.sy-card {
  max-width: 36rem;
  margin-top: var(--sy-space-4);
}

.probleme {
  margin-bottom: var(--sy-space-3);
  overflow-wrap: anywhere;
}

dl {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr));
  gap: var(--sy-space-2) var(--sy-space-5);
  margin: 0;
}

dt {
  color: var(--sy-muted);
}

dd {
  margin: 0;
}
</style>
