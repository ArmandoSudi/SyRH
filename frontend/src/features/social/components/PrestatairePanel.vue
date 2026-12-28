<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import Tag from 'primevue/tag'

import {
  ETAT_SEVERITE,
  type Convention,
  type Prestataire,
} from '@/features/social/api/prestataires'
import { formatDate } from '@/shared/utils/dates'

// The card of a provider: its contact details and its agreements, newest first (hospitals and
// providers D18).
const props = defineProps<{
  prestataire: Prestataire
  peutCorriger: boolean
  peutAjouter: boolean
}>()
defineEmits<{ corriger: []; tarifs: []; convention: [convention: Convention | null] }>()

const lignes = computed(() => {
  const p = props.prestataire
  return [
    ['Type', p.type_libelle],
    ['Code', p.code],
    ['Adresse', p.adresse],
    ['Ville', p.ville],
    ['Personne à contacter', p.contact],
    ['Téléphone', p.telephone],
    ['Courriel', p.courriel],
  ]
})
</script>

<template>
  <div class="fiche" data-test="fiche">
    <dl>
      <div v-for="[libelle, valeur] in lignes" :key="libelle">
        <dt class="sy-muted">{{ libelle }}</dt>
        <dd>{{ valeur || '—' }}</dd>
      </div>
    </dl>
    <div class="boutons">
      <Button
        v-if="peutCorriger"
        label="Corriger"
        icon="pi pi-pencil"
        severity="secondary"
        outlined
        data-test="fiche-corriger"
        @click="$emit('corriger')"
      />
      <Button
        label="Voir les tarifs"
        icon="pi pi-list"
        severity="secondary"
        outlined
        data-test="fiche-tarifs"
        @click="$emit('tarifs')"
      />
    </div>

    <div class="entete">
      <h3>Conventions</h3>
      <Button
        v-if="peutAjouter"
        label="Ajouter"
        icon="pi pi-plus"
        size="small"
        data-test="fiche-ajouter-convention"
        @click="$emit('convention', null)"
      />
    </div>
    <p v-if="!prestataire.conventions.length" class="sy-muted" data-test="fiche-sans-convention">
      Aucune convention enregistrée.
    </p>
    <ul v-else>
      <li v-for="c in prestataire.conventions" :key="c.id" data-test="fiche-convention">
        <div class="texte">
          <strong>{{ c.numero || 'Sans numéro' }}</strong>
          <span class="sy-num">
            {{
              c.date_fin
                ? `du ${formatDate(c.date_debut)} au ${formatDate(c.date_fin)}`
                : `depuis le ${formatDate(c.date_debut)}, sans fin`
            }}
          </span>
        </div>
        <Tag :value="c.etat_libelle" :severity="ETAT_SEVERITE[c.etat]" />
        <Button
          v-if="peutCorriger"
          icon="pi pi-pencil"
          severity="secondary"
          text
          rounded
          :aria-label="`Corriger la convention ${c.numero || 'sans numéro'} du ${formatDate(c.date_debut)}`"
          data-test="fiche-corriger-convention"
          @click="$emit('convention', c)"
        />
      </li>
    </ul>
  </div>
</template>

<style scoped>
.fiche {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-4);
}

dl,
.fiche p,
h3 {
  margin: 0;
}

dl {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

dt {
  font-size: 0.85rem;
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.boutons {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-2);
}

.entete {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

ul {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
  padding: var(--sy-space-3) 0;
  border-top: 1px solid var(--sy-border);
}

.texte {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  overflow-wrap: anywhere;
}
</style>
