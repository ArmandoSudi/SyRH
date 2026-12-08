<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'

import {
  ACCEPT,
  checkFile,
  formatDateTime,
  formatLibelle,
  formatTaille,
} from '@/features/agents/components/documents'
import { useAuthStore } from '@/features/auth/stores/auth'
import {
  deposerDocument,
  documentStagiaireUrl,
  retirerDocument,
  type DocumentStagiaire,
  type Stagiaire,
} from '@/features/stagiaires/api/stagiaires'
import MotifDialog from '@/features/stagiaires/components/MotifDialog.vue'
import { ApiError, type FieldErrors } from '@/shared/utils/http'

/** The intern's documents (interns D11): optional, with a title, withdrawn and never deleted. */
const props = defineProps<{ stagiaire: Stagiaire }>()
const emit = defineEmits<{ change: [stagiaire: Stagiaire, message: string] }>()

const auth = useAuthStore()
const peutAjouter = computed(() => auth.can('stagiaires.add_documentstagiaire'))
const peutRetirer = computed(() => auth.can('stagiaires.change_documentstagiaire'))

const ajout = ref(false)
const titre = ref('')
const fichier = ref<File | null>(null)
const fichierInput = ref<HTMLInputElement | null>(null)
const errors = ref<FieldErrors>({})
const general = ref<string | null>(null)
const envoi = ref(false)

function ouvrir() {
  titre.value = ''
  fichier.value = null
  errors.value = {}
  general.value = null
  ajout.value = true
}

function choisir(event: Event) {
  fichier.value = (event.target as HTMLInputElement).files?.[0] ?? null
  const message = fichier.value ? checkFile(fichier.value, null) : null
  errors.value = message ? { fichier: [message] } : {}
}

async function deposer() {
  if (!fichier.value) {
    errors.value = { fichier: ['Choisissez un fichier.'] }
    return
  }
  envoi.value = true
  errors.value = {}
  general.value = null
  try {
    const stagiaire = await deposerDocument(props.stagiaire.id, titre.value.trim(), fichier.value)
    ajout.value = false
    emit('change', stagiaire, 'Document ajouté.')
  } catch (e) {
    if (e instanceof ApiError && Object.keys(e.fieldErrors).length) errors.value = e.fieldErrors
    else general.value = e instanceof Error ? e.message : String(e)
  } finally {
    envoi.value = false
  }
}

const retrait = ref(false)
const cible = ref<DocumentStagiaire | null>(null)
function ouvrirRetrait(document: DocumentStagiaire) {
  cible.value = document
  retrait.value = true
}
</script>

<template>
  <section class="sy-card" data-test="stagiaire-documents">
    <h2 class="sy-card-title titre">
      <i class="pi pi-folder-open" aria-hidden="true" />
      Documents
    </h2>
    <ul v-if="stagiaire.documents?.length" class="liste">
      <li
        v-for="d in stagiaire.documents"
        :key="d.id"
        :class="{ retire: d.retire }"
        data-test="document"
      >
        <div class="ligne">
          <a
            :href="documentStagiaireUrl(stagiaire.id, d.id)"
            target="_blank"
            rel="noopener"
            class="lien"
            >{{ d.titre }}</a
          >
          <Tag v-if="d.retire" value="Retiré" severity="secondary" />
          <Button
            v-else-if="peutRetirer"
            label="Retirer"
            icon="pi pi-eye-slash"
            size="small"
            text
            severity="danger"
            data-test="document-retirer"
            @click="ouvrirRetrait(d)"
          />
        </div>
        <div class="sy-muted">
          {{ formatLibelle(d.type_mime) }}, {{ formatTaille(d.taille) }}, ajouté le
          {{ formatDateTime(d.date_creation) }} par {{ d.cree_par_nom ?? '—' }}
        </div>
        <div v-if="d.retire" class="sy-muted">
          Retiré le {{ formatDateTime(d.date_retrait) }} par {{ d.retire_par_nom ?? '—' }} : «
          {{ d.motif_retrait }} »
        </div>
      </li>
    </ul>
    <p v-else class="sy-muted vide">Aucun document.</p>
    <Button
      v-if="peutAjouter"
      label="Ajouter un document"
      icon="pi pi-plus"
      size="small"
      severity="secondary"
      outlined
      data-test="document-ajouter"
      @click="ouvrir"
    />

    <Dialog
      v-model:visible="ajout"
      modal
      header="Ajouter un document"
      :style="{ width: '30rem' }"
      :breakpoints="{ '640px': '95vw' }"
    >
      <form class="form" @submit.prevent="deposer">
        <label class="field">
          <span>Titre</span>
          <InputText
            v-model="titre"
            maxlength="150"
            placeholder="Par exemple : Convention de stage"
            :invalid="!!errors.titre"
            data-test="document-titre"
          />
          <small v-for="m in errors.titre" :key="m" class="erreur">{{ m }}</small>
        </label>
        <div class="field">
          <span id="document-fichier-label">Fichier</span>
          <input
            ref="fichierInput"
            type="file"
            :accept="ACCEPT"
            aria-labelledby="document-fichier-label"
            class="file"
            tabindex="-1"
            data-test="document-fichier"
            @change="choisir"
          />
          <div class="ligne">
            <Button
              :label="fichier ? 'Changer de fichier' : 'Choisir un fichier'"
              icon="pi pi-paperclip"
              severity="secondary"
              outlined
              size="small"
              @click="fichierInput?.click()"
            />
            <span class="sy-muted nom">{{ fichier?.name ?? 'PDF, JPEG ou PNG' }}</span>
          </div>
          <small v-for="m in errors.fichier" :key="m" class="erreur">{{ m }}</small>
        </div>
        <Message v-if="general" severity="error" :closable="false">{{ general }}</Message>
      </form>
      <template #footer>
        <Button label="Annuler" severity="secondary" text @click="ajout = false" />
        <Button
          label="Ajouter"
          icon="pi pi-check"
          :loading="envoi"
          data-test="document-enregistrer"
          @click="deposer"
        />
      </template>
    </Dialog>

    <MotifDialog
      v-model:visible="retrait"
      titre="Retirer le document"
      :texte="`« ${cible?.titre} » reste consultable, marqué comme retiré. Le retrait ne s'annule pas.`"
      action="Retirer"
      :envoyer="(motif) => retirerDocument(stagiaire.id, cible!.id, motif)"
      @fait="(s) => emit('change', s, 'Document retiré.')"
    />
  </section>
</template>

<style scoped>
.titre {
  margin: 0 0 var(--sy-space-4);
}

.liste {
  list-style: none;
  margin: 0 0 var(--sy-space-3);
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.liste li {
  min-width: 0;
  overflow-wrap: anywhere;
}

.retire {
  opacity: 0.7;
}

.vide {
  margin: 0 0 var(--sy-space-3);
}

.ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.lien {
  color: inherit;
  font-weight: 600;
}

.form,
.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.field {
  gap: var(--sy-space-1);
}

.file {
  display: none;
}

.nom {
  overflow-wrap: anywhere;
}

.erreur {
  color: var(--sy-danger);
}
</style>
