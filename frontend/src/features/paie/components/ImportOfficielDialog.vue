<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'

import {
  fetchModele,
  importerOfficiel,
  type Comparaison,
  type ErreurImport,
} from '@/features/paie/api/double'
import { messagesErreur } from '@/features/validations/components/statuts'
import { deMois } from '@/shared/utils/dates'
import { ApiError, telecharger } from '@/shared/utils/http'

// The official figures of a month: the template, then the filled file, all or nothing (parallel run
// D6 to D9).
const props = defineProps<{ mois: string | null; remplace: boolean }>()
const emit = defineEmits<{ close: []; importe: [comparaison: Comparaison] }>()

const input = ref<HTMLInputElement | null>(null)
const fichier = ref<File | null>(null)
const enCours = ref<'modele' | 'import' | null>(null)
const refus = ref<string | null>(null)
const erreurs = ref<ErreurImport[]>([])
const nombre = ref(0)
const ouvert = computed(() => props.mois !== null)

function effacer() {
  refus.value = null
  erreurs.value = []
  nombre.value = 0
}

watch(
  () => props.mois,
  () => {
    fichier.value = null
    effacer()
  },
)

function choisir(event: Event) {
  const champ = event.target as HTMLInputElement
  fichier.value = champ.files?.[0] ?? null
  champ.value = '' // the same file, corrected, can be chosen again
  effacer()
}

async function modele() {
  if (enCours.value) return
  enCours.value = 'modele'
  effacer()
  try {
    telecharger(await fetchModele(props.mois!))
  } catch (e) {
    refus.value = messagesErreur(e).join(' ')
  } finally {
    enCours.value = null
  }
}

async function importer() {
  if (enCours.value || !fichier.value) return
  enCours.value = 'import'
  effacer()
  try {
    emit('importe', await importerOfficiel(props.mois!, fichier.value))
  } catch (e) {
    const corps = e instanceof ApiError ? (e.body as { erreurs?: ErreurImport[] }) : null
    if (corps?.erreurs) {
      erreurs.value = corps.erreurs
      nombre.value = (corps as { nombre: number }).nombre
    } else {
      refus.value = messagesErreur(e).join(' ')
    }
  } finally {
    enCours.value = null
  }
}
</script>

<template>
  <Dialog
    :visible="ouvert"
    modal
    header="Importer la paie officielle"
    :draggable="false"
    :style="{ width: '46rem' }"
    :breakpoints="{ '768px': '94vw' }"
    data-test="officiel-dialog"
    @update:visible="emit('close')"
  >
    <div v-if="mois" class="corps">
      <ol>
        <li>
          Téléchargez le modèle {{ deMois(mois) }} : une ligne par agent, une colonne par rubrique.
          Il ne contient aucun chiffre de SyRH.
          <Button
            label="Télécharger le modèle"
            icon="pi pi-download"
            severity="secondary"
            outlined
            size="small"
            class="modele"
            :loading="enCours === 'modele'"
            data-test="officiel-modele"
            @click="modele"
          />
        </li>
        <li>
          Recopiez-y ce que la paie officielle a payé. Une case vide vaut zéro ; le net à payer est
          obligatoire et doit être celui des rubriques, au centime.
        </li>
        <li>Importez le fichier : tout est enregistré, ou rien.</li>
      </ol>
      <p v-if="remplace" class="sy-muted" data-test="officiel-remplace">
        Cet import remplacera les chiffres déjà importés pour ce mois. Les explications restent sur
        les écarts dont les montants ne changent pas.
      </p>
      <div class="choix">
        <input
          ref="input"
          type="file"
          accept=".xlsx"
          class="fichier"
          tabindex="-1"
          aria-label="Fichier de la paie officielle"
          data-test="officiel-fichier"
          @change="choisir"
        />
        <Button
          :label="fichier ? 'Choisir un autre fichier' : 'Choisir le fichier'"
          icon="pi pi-paperclip"
          severity="secondary"
          outlined
          :disabled="enCours !== null"
          data-test="officiel-choisir"
          @click="input?.click()"
        />
        <span v-if="fichier" class="sy-muted" data-test="officiel-choisi">{{ fichier.name }}</span>
      </div>
      <Message v-if="refus" severity="error" :closable="false" data-test="officiel-refus">
        {{ refus }}
      </Message>
      <template v-if="erreurs.length">
        <Message severity="error" :closable="false" data-test="officiel-erreurs-titre">
          {{ nombre }} erreur{{ nombre > 1 ? 's' : '' }} à corriger dans le fichier : rien n'a été
          enregistré.
          <template v-if="nombre > erreurs.length">
            Les {{ erreurs.length }} premières sont affichées.
          </template>
        </Message>
        <DataTable
          :value="erreurs"
          size="small"
          scrollable
          scroll-height="18rem"
          data-test="officiel-erreurs"
        >
          <Column field="ligne" header="Ligne" class="sy-num" />
          <Column field="colonne" header="Colonne" />
          <Column field="message" header="Erreur" />
        </DataTable>
      </template>
      <div class="actions">
        <Button label="Fermer" severity="secondary" text @click="emit('close')" />
        <Button
          label="Importer"
          icon="pi pi-upload"
          :disabled="!fichier"
          :loading="enCours === 'import'"
          data-test="officiel-importer"
          @click="importer"
        />
      </div>
    </div>
  </Dialog>
</template>

<style scoped>
.corps {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

ol {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
  margin: 0;
  padding-left: var(--sy-space-4);
}

p {
  margin: 0;
}

.modele {
  display: flex;
  margin-top: var(--sy-space-2);
}

.choix {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
  overflow-wrap: anywhere;
}

.fichier {
  display: none;
}

.actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}
</style>
