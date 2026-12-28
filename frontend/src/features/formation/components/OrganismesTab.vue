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
  enregistrerOrganisme,
  fetchOrganismes,
  type Organisme,
} from '@/features/formation/api/catalogue'

import OrganismeDialog from './OrganismeDialog.vue'
import { useCatalogue } from './useCatalogue'

/** « Formation › Organismes »: who gives the trainings (training catalogue D3, D5). */
const auth = useAuthStore()
const { loading, error, texte, visibles, formulaire, choisi, saisir, fait, basculer } =
  useCatalogue<Organisme>(fetchOrganismes, enregistrerOrganisme, (o) => [o.nom, o.ville, o.pays])

const peutAjouter = computed(() => auth.can('formation.add_organisme'))
const peutCorriger = computed(() => auth.can('formation.change_organisme'))
</script>

<template>
  <div class="toolbar" role="search">
    <IconField class="search">
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="texte"
        placeholder="Nom, ville ou pays"
        aria-label="Rechercher un organisme"
        data-test="organismes-texte"
      />
    </IconField>
    <Button
      v-if="peutAjouter"
      label="Ajouter un organisme"
      icon="pi pi-plus"
      class="ajouter"
      data-test="organismes-ajouter"
      @click="saisir(null)"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="organismes-erreur">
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
    data-test="organismes"
  >
    <template #empty>
      <p v-if="!loading" class="sy-muted vide">
        {{ texte.trim() ? 'Rien ne correspond à cette recherche.' : 'Aucun organisme enregistré.' }}
      </p>
    </template>
    <Column header="Organisme">
      <template #body="{ data }">
        <strong>{{ data.nom }}</strong>
        <Tag v-if="!data.actif" value="Retiré" severity="secondary" />
      </template>
    </Column>
    <Column header="Type" field="type_libelle" />
    <Column header="Lieu">
      <template #body="{ data }">{{ data.ville }}, {{ data.pays }}</template>
    </Column>
    <Column header="Contact">
      <template #body="{ data }">
        {{ data.contact || (data.telephone || data.courriel ? '' : '—') }}
        <span v-if="data.telephone" class="bloc sy-num">{{ data.telephone }}</span>
        <span v-if="data.courriel" class="bloc">{{ data.courriel }}</span>
      </template>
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
            :aria-label="`Corriger : ${data.nom}`"
            data-test="organisme-corriger"
            @click="saisir(data)"
          />
          <Button
            :label="data.actif ? 'Retirer' : 'Remettre'"
            size="small"
            severity="secondary"
            text
            :aria-label="`${data.actif ? 'Retirer du' : 'Remettre au'} catalogue : ${data.nom}`"
            data-test="organisme-basculer"
            @click="basculer(data)"
          />
        </span>
      </template>
    </Column>
  </DataTable>
  <OrganismeDialog
    v-if="peutAjouter"
    v-model:visible="formulaire"
    :organisme="choisi"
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
