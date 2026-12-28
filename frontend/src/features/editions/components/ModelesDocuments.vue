<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  enregistrerModele,
  fetchModeles,
  type ModeleDocument,
} from '@/features/editions/api/editions'
import { messagesErreur } from '@/features/validations/components/statuts'

import ModeleDialog from './ModeleDialog.vue'

/** « Référentiels › Modèles de documents » (document templates D1 to D6). */
const auth = useAuthStore()
const toast = useToast()
const modeles = ref<ModeleDocument[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

async function charger() {
  loading.value = true
  error.value = null
  try {
    modeles.value = await fetchModeles()
  } catch (e) {
    error.value = messagesErreur(e).join(' ')
  } finally {
    loading.value = false
  }
}
onMounted(charger)

const peutModifier = computed(() => auth.can('editions.change_modeledocument'))
const choisi = ref<ModeleDocument | null>(null)
const formulaire = ref(false)
function ouvrir(modele: ModeleDocument | null) {
  choisi.value = modele
  formulaire.value = true
}
function fait(summary: string) {
  toast.add({ severity: 'success', summary, life: 4000 })
  void charger()
}
async function basculer(modele: ModeleDocument) {
  try {
    await enregistrerModele(modele.id, { actif: !modele.actif })
    fait(modele.actif ? 'Modèle retiré.' : 'Modèle remis en usage.')
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  }
}
</script>

<template>
  <div class="toolbar">
    <p class="sy-muted aide">
      SyRH remplit ces textes avec le dossier de l'agent. Un document s'édite depuis la fiche de
      l'agent.
    </p>
    <Button
      v-if="peutModifier"
      label="Nouveau modèle"
      icon="pi pi-plus"
      class="ajouter"
      data-test="modeles-ajouter"
      @click="ouvrir(null)"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="modeles-erreur">
    Les modèles n'ont pas pu être chargés : {{ error }}
  </Message>
  <DataTable
    v-else
    :value="modeles"
    :loading="loading"
    data-key="id"
    size="small"
    class="liste"
    data-test="modeles"
  >
    <template #empty>
      <p v-if="!loading" class="sy-muted vide">Aucun modèle.</p>
    </template>
    <Column header="Code" field="code" />
    <Column header="Nom">
      <template #body="{ data }">
        <strong>{{ data.nom }}</strong>
        <Tag v-if="!data.actif" value="Retiré" severity="secondary" class="retire" />
      </template>
    </Column>
    <Column header="Genre" field="genre_libelle" />
    <Column header="Signataire" field="signataire" />
    <Column header="Documents édités" field="documents" />
    <Column v-if="peutModifier" header="Actions">
      <template #body="{ data }">
        <span class="gestes">
          <Button
            icon="pi pi-pencil"
            severity="secondary"
            text
            rounded
            :aria-label="`Corriger ${data.nom}`"
            data-test="modele-corriger"
            @click="ouvrir(data)"
          />
          <Button
            :label="data.actif ? 'Retirer' : 'Remettre'"
            severity="secondary"
            text
            size="small"
            data-test="modele-basculer"
            @click="basculer(data)"
          />
        </span>
      </template>
    </Column>
  </DataTable>
  <ModeleDialog
    v-if="peutModifier"
    v-model:visible="formulaire"
    :modele="choisi"
    @fait="fait('Modèle enregistré.')"
  />
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.aide {
  flex: 1 1 20rem;
  margin: 0;
}

.retire {
  margin-left: var(--sy-space-2);
}

.gestes {
  display: flex;
  align-items: center;
  white-space: nowrap;
}
</style>
