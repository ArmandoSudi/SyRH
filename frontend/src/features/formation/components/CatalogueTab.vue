<script setup lang="ts">
import { computed } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  enregistrerFormation,
  fetchFormations,
  type Formation,
} from '@/features/formation/api/catalogue'

import FormationDialog from './FormationDialog.vue'
import { useCatalogue } from './useCatalogue'

/** « Formation › Catalogue »: the trainings the ARPTC may give (training catalogue D1, D5). */
const auth = useAuthStore()
const { rows, loading, error, texte, visibles, formulaire, choisi, saisir, fait, basculer } =
  useCatalogue<Formation>(fetchFormations, enregistrerFormation, (f) => [
    f.intitule,
    f.domaine,
    f.competences,
  ])
const domaines = computed(() => [...new Set(rows.value.map((f) => f.domaine))].sort())
const peutAjouter = computed(() => auth.can('formation.add_formation'))
const peutCorriger = computed(() => auth.can('formation.change_formation'))
</script>

<template>
  <div class="toolbar" role="search">
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="texte"
        placeholder="Intitulé, domaine ou compétence"
        aria-label="Rechercher une formation"
        data-test="formations-texte"
      />
    </IconField>
    <Button
      v-if="peutAjouter"
      label="Ajouter une formation"
      icon="pi pi-plus"
      class="ajouter"
      data-test="formations-ajouter"
      @click="saisir(null)"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="formations-erreur">
    La liste n'a pas pu être chargée : {{ error }}
  </Message>
  <DataTable
    v-else
    :value="visibles"
    :loading="loading"
    data-key="id"
    size="small"
    paginator
    :rows="25"
    :always-show-paginator="false"
    class="liste"
    data-test="formations"
  >
    <template #empty>
      <p v-if="!loading" class="sy-muted vide">
        {{ texte.trim() ? 'Rien ne correspond à cette recherche.' : 'Le catalogue est vide.' }}
      </p>
    </template>
    <Column header="Formation">
      <template #body="{ data }">
        <strong>{{ data.intitule }}</strong>
        <Tag v-if="!data.actif" value="Retirée" severity="secondary" />
        <span v-if="data.competences" class="bloc sy-muted">{{ data.competences }}</span>
      </template>
    </Column>
    <Column header="Domaine" field="domaine" />
    <Column header="Durée">
      <template #body="{ data }">{{ data.duree_heures ? `${data.duree_heures} h` : '—' }}</template>
    </Column>
    <Column v-if="peutCorriger">
      <template #header><span class="sr">Actions</span></template>
      <template #body="{ data }">
        <span class="gestes">
          <Button
            icon="pi pi-pencil"
            size="small"
            severity="secondary"
            text
            :aria-label="`Corriger : ${data.intitule}`"
            data-test="formation-corriger"
            @click="saisir(data)"
          />
          <Button
            :label="data.actif ? 'Retirer' : 'Remettre'"
            size="small"
            severity="secondary"
            text
            :aria-label="`${data.actif ? 'Retirer du' : 'Remettre au'} catalogue : ${data.intitule}`"
            data-test="formation-basculer"
            @click="basculer(data)"
          />
        </span>
      </template>
    </Column>
  </DataTable>
  <FormationDialog
    v-if="peutAjouter"
    v-model:visible="formulaire"
    :formation="choisi"
    :domaines="domaines"
    @fait="fait"
  />
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.bloc {
  display: block;
  max-width: 34rem;
  font-size: 0.85rem;
}

.gestes {
  display: flex;
  justify-content: flex-end;
  white-space: nowrap;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
