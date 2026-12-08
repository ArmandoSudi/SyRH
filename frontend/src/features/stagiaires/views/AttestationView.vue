<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Button from 'primevue/button'
import Message from 'primevue/message'

import { fetchStagiaire, type Stagiaire } from '@/features/stagiaires/api/stagiaires'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

/**
 * The internship certificate, an A4 page (interns D13). Its text is fixed until phase 9.1; the
 * allowance is not on it.
 */
const route = useRoute()
const stagiaire = ref<Stagiaire | null>(null)
const error = ref<string | null>(null)

watch(
  () => [route.params.id, route.params.stage],
  async ([id, stage]) => {
    if (!id || !stage) return
    stagiaire.value = null
    error.value = null
    try {
      stagiaire.value = await fetchStagiaire(Number(id))
    } catch (e) {
      error.value = messagesErreur(e).join(' ')
    }
  },
  { immediate: true },
)

const stage = computed(() =>
  stagiaire.value?.stages.find((s) => s.id === Number(route.params.stage)),
)
const feminin = computed(() => stagiaire.value?.sexe === 'F')

const imprimer = () => window.print()
</script>

<template>
  <div class="page">
    <div class="barre sy-no-print">
      <RouterLink
        :to="{ name: 'stagiaires-fiche', params: { id: String(route.params.id) } }"
        class="sy-muted retour"
      >
        <i class="pi pi-arrow-left" /> Retour au stagiaire
      </RouterLink>
      <Button
        v-if="stage?.numero_attestation"
        label="Imprimer"
        icon="pi pi-print"
        data-test="attestation-imprimer"
        @click="imprimer"
      />
    </div>
    <Message v-if="error" severity="error" :closable="false" data-test="attestation-error">
      L'attestation n'a pas pu être chargée : {{ error }}
    </Message>
    <p v-else-if="!stagiaire" class="sy-muted">Chargement…</p>
    <Message
      v-else-if="!stage?.numero_attestation"
      severity="info"
      :closable="false"
      data-test="attestation-absente"
    >
      L'attestation de ce stage n'est pas établie.
    </Message>
    <article v-else class="feuille" data-test="attestation">
      <header>
        <strong>République démocratique du Congo</strong>
        <span>Autorité de Régulation de la Poste et des Télécommunications du Congo</span>
        <span>Direction des Ressources humaines</span>
      </header>
      <h1>Attestation de stage</h1>
      <p class="numero">N° {{ stage.numero_attestation }}</p>
      <p>
        La Direction des Ressources humaines de l'ARPTC atteste que
        {{ feminin ? 'Madame' : 'Monsieur' }} <strong>{{ stagiaire.nom_complet }}</strong
        >, {{ feminin ? 'née' : 'né' }} à {{ stagiaire.lieu_naissance }} le
        {{ formatDate(stagiaire.date_naissance) }}, a effectué un stage à l'ARPTC du
        <strong>{{ formatDate(stage.date_debut) }}</strong> au
        <strong>{{ formatDate(stage.fin) }}</strong
        >.
      </p>
      <dl>
        <dt>Type de stage</dt>
        <dd>{{ stage.type_nom }}</dd>
        <dt>Établissement</dt>
        <dd>{{ stage.etablissement }}</dd>
        <template v-if="stage.filiere">
          <dt>Filière</dt>
          <dd>{{ stage.filiere }}</dd>
        </template>
        <dt>Unité d'accueil</dt>
        <dd>{{ stage.unite_nom }}</dd>
      </dl>
      <p>La présente attestation est délivrée pour servir et valoir ce que de droit.</p>
      <footer>
        <p>Fait à Kinshasa, le {{ formatDate(stage.date_attestation) }}</p>
        <p class="signature">Pour la Direction des Ressources humaines</p>
      </footer>
    </article>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

.barre {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--sy-space-3);
}

.retour {
  text-decoration: none;
}

/* Paper, in both themes. */
.feuille {
  box-sizing: border-box;
  width: 100%;
  max-width: 210mm;
  min-height: 250mm;
  margin: 0 auto;
  padding: clamp(1.25rem, 6vw, 20mm);
  background: #fff;
  color: #111;
  border: 1px solid var(--sy-border);
  font-size: 1.05rem;
  line-height: 1.7;
  overflow-wrap: break-word;
}

header {
  display: flex;
  flex-direction: column;
  text-align: center;
  line-height: 1.5;
}

h1 {
  margin: 4rem 0 0;
  text-align: center;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-size: 1.5rem;
}

.numero {
  margin: 0.25rem 0 3rem;
  text-align: center;
}

dl {
  display: grid;
  grid-template-columns: minmax(7rem, auto) 1fr;
  gap: 0.25rem 1.5rem;
  margin: 1.5rem 0;
}

dt {
  color: #555;
}

dd {
  margin: 0;
  min-width: 0;
}

footer {
  margin: 3rem 0 0 auto;
  width: fit-content;
  text-align: center;
}

.signature {
  padding-bottom: 30mm;
}

@media print {
  .feuille {
    max-width: none;
    min-height: 0;
    padding: 6mm;
    border: 0;
    font-size: 15px;
  }
}
</style>
