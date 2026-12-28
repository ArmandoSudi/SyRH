<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  annulerDocument,
  fetchDocumentPdf,
  fetchDocuments,
  type DocumentEdite,
} from '@/features/editions/api/editions'
import { messagesErreur } from '@/features/validations/components/statuts'
import MotifDialog from '@/shared/forms/MotifDialog.vue'
import { formatDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

import EditerDialog from './EditerDialog.vue'

/** The certificates, decisions and letters issued for the agent (document templates D7 to D13). */
const props = defineProps<{ agentId: number }>()
const auth = useAuthStore()
const toast = useToast()
const documents = ref<DocumentEdite[] | null>(null)
const error = ref<string | null>(null)

async function charger() {
  const id = props.agentId
  error.value = null
  try {
    const lus = await fetchDocuments(id)
    if (id === props.agentId) documents.value = lus
  } catch (e) {
    if (id === props.agentId) error.value = messagesErreur(e).join(' ')
  }
}
watch(
  () => props.agentId,
  () => {
    documents.value = null
    void charger()
  },
  { immediate: true },
)

const peutEditer = computed(() => auth.can('editions.add_documentedite'))
const peutAnnuler = computed(() => auth.can('editions.change_documentedite'))
const edition = ref(false)
const annulation = ref(false)
const choisi = ref<DocumentEdite | null>(null)

const occupe = ref<number | null>(null)
async function lire(document: DocumentEdite) {
  occupe.value = document.id
  try {
    telecharger(await fetchDocumentPdf(document.id))
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  } finally {
    occupe.value = null
  }
}
function edite(document: DocumentEdite) {
  toast.add({ severity: 'success', summary: `${document.numero} édité.`, life: 4000 })
  void charger()
  void lire(document)
}
</script>

<template>
  <section class="sy-card" data-test="fiche-editions">
    <h2 class="sy-card-title titre-carte">
      <span class="sy-icon"><i class="pi pi-file-edit" aria-hidden="true" /></span>
      Attestations et décisions
    </h2>
    <Message v-if="error" severity="error" :closable="false">
      Les documents n'ont pas pu être chargés : {{ error }}
    </Message>
    <p v-else-if="!documents" class="sy-muted">Chargement…</p>
    <p v-else-if="!documents.length" class="sy-muted">Aucun document édité.</p>
    <ol v-else class="historique">
      <li v-for="d in documents" :key="d.id" data-test="edition">
        <span class="genre">{{ d.modele_nom }}</span>
        <span class="sy-num">{{ d.numero }}, le {{ formatDate(d.jour) }}</span>
        <span v-if="d.auteur" class="sy-muted">Édité par {{ d.auteur }}</span>
        <template v-if="d.motif_annulation">
          <Tag value="Annulé" severity="danger" class="etat" />
          <span class="sy-muted">{{ d.motif_annulation }}</span>
        </template>
        <span class="gestes">
          <Button
            label="PDF"
            icon="pi pi-file-pdf"
            severity="secondary"
            text
            size="small"
            :loading="occupe === d.id"
            :aria-label="`Ouvrir ${d.numero}`"
            data-test="edition-pdf"
            @click="lire(d)"
          />
          <Button
            v-if="peutAnnuler && !d.motif_annulation"
            label="Annuler"
            severity="secondary"
            text
            size="small"
            :aria-label="`Annuler ${d.numero}`"
            data-test="edition-annuler"
            @click="((choisi = d), (annulation = true))"
          />
        </span>
      </li>
    </ol>
    <Button
      v-if="peutEditer"
      label="Éditer un document"
      icon="pi pi-plus"
      severity="secondary"
      outlined
      class="ajouter"
      data-test="edition-nouvelle"
      @click="edition = true"
    />
    <EditerDialog v-if="peutEditer" v-model:visible="edition" :agent-id="agentId" @fait="edite" />
    <MotifDialog
      v-if="choisi"
      v-model:visible="annulation"
      :titre="`Annuler ${choisi.numero}`"
      action="Annuler le document"
      :faire="(motif) => annulerDocument(choisi!.id, motif)"
      @fait="charger"
    >
      Il reste dans la liste, et son PDF porte la mention « ANNULÉ ». Reprenez l'original signé.
    </MotifDialog>
  </section>
</template>

<style scoped>
.titre-carte {
  margin: 0 0 var(--sy-space-4);
}

.historique {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.historique li {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
  padding-left: var(--sy-space-3);
  border-left: 2px solid var(--sy-border);
  overflow-wrap: anywhere;
}

.genre {
  font-weight: 600;
}

.etat {
  align-self: flex-start;
}

.gestes {
  display: flex;
  flex-wrap: wrap;
}

.ajouter {
  margin-top: var(--sy-space-4);
}
</style>
