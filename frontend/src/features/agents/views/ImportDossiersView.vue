<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import { useToast } from 'primevue/usetoast'

import {
  MODELE_URL,
  fetchHistorique,
  importer,
  verifierImport,
  type CompteImport,
  type ImportPasse,
  type ResultatImport,
} from '@/features/agents/api/importation'
import { formatDate } from '@/shared/utils/dates'
import { ApiError } from '@/shared/utils/http'

/**
 * Taking over existing files from the template (data import D13): download the template,
 * check a filled one (dry run), then import it, all or nothing, once its check is clean.
 */
const toast = useToast()

const LIBELLES: Record<CompteImport, string> = {
  agents: 'Agents',
  coordonnees: 'Coordonnées',
  contrats: 'Contrats',
  affectations: 'Affectations',
  classements: 'Classements',
  conjoints: 'Épouses',
  enfants: 'Enfants',
}

const input = ref<HTMLInputElement | null>(null)
const fichier = ref<File | null>(null)
const resultat = ref<ResultatImport | null>(null)
const erreurFichier = ref<string | null>(null)
const enCours = ref<'verifier' | 'importer' | null>(null)
const historique = ref<ImportPasse[]>([])

/** Import only the file whose last check had no error (D13). */
const peutImporter = computed(
  () => !!fichier.value && !!resultat.value && resultat.value.erreurs.length === 0,
)
const comptes = computed(() =>
  resultat.value
    ? (Object.keys(LIBELLES) as CompteImport[]).map((cle) => ({
        cle,
        libelle: LIBELLES[cle],
        valeur: resultat.value!.comptes[cle] ?? 0,
      }))
    : [],
)

function choisir(event: Event) {
  const files = (event.target as HTMLInputElement).files
  fichier.value = files?.[0] ?? null
  resultat.value = null
  erreurFichier.value = null
}

function messageDe(e: unknown): string {
  if (e instanceof ApiError) return e.fieldErrors.fichier?.join(' ') ?? e.message
  return e instanceof Error ? e.message : String(e)
}

async function verifier() {
  if (!fichier.value) return
  enCours.value = 'verifier'
  erreurFichier.value = null
  resultat.value = null
  try {
    resultat.value = await verifierImport(fichier.value)
  } catch (e) {
    erreurFichier.value = messageDe(e)
  } finally {
    enCours.value = null
  }
}

async function lancerImport() {
  if (!fichier.value || !peutImporter.value) return
  enCours.value = 'importer'
  try {
    const fait = await importer(fichier.value)
    resultat.value = fait
    if (fait.enregistre) {
      toast.add({
        severity: 'success',
        summary: 'Import terminé',
        detail: `${fait.comptes.agents} agents importés.`,
        life: 5000,
      })
      fichier.value = null
      if (input.value) input.value.value = ''
      await chargerHistorique()
    }
  } catch (e) {
    erreurFichier.value = messageDe(e)
  } finally {
    enCours.value = null
  }
}

function resume(passe: ImportPasse): string {
  return (Object.keys(LIBELLES) as CompteImport[])
    .filter((cle) => passe.comptes[cle])
    .map((cle) => `${passe.comptes[cle]} ${LIBELLES[cle].toLowerCase()}`)
    .join(', ')
}

async function chargerHistorique() {
  historique.value = await fetchHistorique()
}

onMounted(chargerHistorique)
</script>

<template>
  <div class="page">
    <section class="sy-card">
      <div class="sy-card-header">
        <h2 class="sy-card-title">
          <span class="sy-icon"><i class="pi pi-file-import" aria-hidden="true" /></span>
          Import des dossiers
        </h2>
      </div>
      <ol class="etapes">
        <li>
          Téléchargez le modèle et recopiez-y les dossiers existants : une feuille par sorte de
          ligne (agents, contrats, affectations, classements, épouses, enfants), les codes de la
          feuille « Codes ».
          <a
            :href="MODELE_URL"
            class="p-button p-button-outlined p-button-secondary modele"
            data-test="import-modele"
          >
            <i class="pi pi-download" aria-hidden="true" /> Télécharger le modèle
          </a>
        </li>
        <li>
          Choisissez le fichier rempli et vérifiez-le : rien n'est enregistré, chaque erreur est
          indiquée avec sa feuille, sa ligne et sa colonne.
        </li>
        <li>Une fois la vérification sans erreur, importez : tout est enregistré, ou rien.</li>
      </ol>

      <div class="actions">
        <input
          ref="input"
          type="file"
          accept=".xlsx"
          class="file"
          tabindex="-1"
          aria-label="Fichier à importer"
          data-test="import-fichier"
          @change="choisir"
        />
        <Button
          :label="fichier ? 'Choisir un autre fichier' : 'Choisir le fichier'"
          icon="pi pi-paperclip"
          severity="secondary"
          outlined
          :disabled="!!enCours"
          data-test="import-choisir"
          @click="input?.click()"
        />
        <span v-if="fichier" class="sy-muted" data-test="import-choisi">{{ fichier.name }}</span>
        <Button
          label="Vérifier"
          icon="pi pi-search"
          :disabled="!fichier || !!enCours"
          :loading="enCours === 'verifier'"
          data-test="import-verifier"
          @click="verifier"
        />
        <Button
          label="Importer"
          icon="pi pi-upload"
          :disabled="!peutImporter || !!enCours"
          :loading="enCours === 'importer'"
          data-test="import-importer"
          @click="lancerImport"
        />
      </div>

      <p v-if="enCours" class="sy-muted" data-test="import-attente">
        {{ enCours === 'verifier' ? 'Vérification' : 'Import' }} en cours : comptez une demi-minute
        pour 500 agents.
      </p>
      <Message v-if="erreurFichier" severity="error" :closable="false" data-test="import-erreur">
        {{ erreurFichier }}
      </Message>

      <template v-if="resultat">
        <Message
          v-if="resultat.enregistre"
          severity="success"
          :closable="false"
          data-test="import-enregistre"
        >
          Import enregistré.
        </Message>
        <Message
          v-else-if="resultat.erreurs.length"
          severity="error"
          :closable="false"
          data-test="import-erreurs-titre"
        >
          {{ resultat.erreurs.length }}
          {{ resultat.erreurs.length > 1 ? 'erreurs à corriger' : 'erreur à corriger' }} dans le
          fichier : rien n'a été enregistré.
        </Message>
        <Message v-else severity="success" :closable="false" data-test="import-pret">
          Aucune erreur : le fichier peut être importé.
        </Message>

        <DataTable
          v-if="resultat.erreurs.length"
          :value="resultat.erreurs"
          size="small"
          class="table"
          data-test="import-erreurs"
        >
          <Column field="feuille" header="Feuille" />
          <Column field="ligne" header="Ligne" class="sy-num" />
          <Column field="colonne" header="Colonne">
            <template #body="{ data }">{{ data.colonne || '—' }}</template>
          </Column>
          <Column field="message" header="Erreur" />
        </DataTable>

        <dl v-else class="comptes" data-test="import-comptes">
          <template v-for="c in comptes" :key="c.cle">
            <dt>{{ c.libelle }}</dt>
            <dd class="sy-num">{{ c.valeur }}</dd>
          </template>
        </dl>
      </template>
    </section>

    <section class="sy-card">
      <div class="sy-card-header">
        <h2 class="sy-card-title">
          <span class="sy-icon"><i class="pi pi-history" aria-hidden="true" /></span>
          Imports effectués
        </h2>
      </div>
      <p v-if="!historique.length" class="sy-muted" data-test="import-historique-vide">
        Aucun import pour l'instant.
      </p>
      <DataTable v-else :value="historique" size="small" data-test="import-historique">
        <Column header="Date">
          <template #body="{ data }">{{ formatDate(data.date.slice(0, 10)) }}</template>
        </Column>
        <Column field="nom_fichier" header="Fichier" />
        <Column field="auteur" header="Par" />
        <Column header="Lignes importées">
          <template #body="{ data }">{{ resume(data) }}</template>
        </Column>
      </DataTable>
    </section>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-5);
}

.etapes {
  margin: 0 0 var(--sy-space-4);
  padding-left: 1.2rem;
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-2);
}

.modele {
  display: inline-flex;
  gap: var(--sy-space-2);
  align-items: center;
  margin-left: var(--sy-space-2);
  text-decoration: none;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-3);
  align-items: center;
  margin-bottom: var(--sy-space-4);
}

.file {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.table {
  margin-top: var(--sy-space-3);
}

.comptes {
  display: grid;
  grid-template-columns: max-content max-content;
  gap: var(--sy-space-2) var(--sy-space-5);
  margin: var(--sy-space-3) 0 0;
}

.comptes dt {
  color: var(--sy-muted);
}

.comptes dd {
  margin: 0;
  font-weight: 600;
}
</style>
