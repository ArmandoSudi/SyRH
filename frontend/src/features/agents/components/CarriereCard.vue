<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import {
  GENRE_LIBELLE,
  listClassements,
  type ClassementHistorique,
  type ClassementPrecedent,
} from '@/features/agents/api/classements'
import { changementEnCours, dernierClassement } from '@/features/agents/components/carriere'
import ClassementDialog from '@/features/agents/components/ClassementDialog.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import { modifiable, statutOperationSeverity } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

/**
 * The agent's classification history, newest first: old → new classification, kind,
 * effective date, decision and workflow status (promotions D14). Gestion de carrière
 * records a promotion or an advancement here and corrects a draft or rejected one.
 */
const props = defineProps<{ agentId: number }>()
const emit = defineEmits<{ change: [] }>()

const auth = useAuthStore()
const toast = useToast()

const rows = ref<ClassementHistorique[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

async function charger() {
  loading.value = true
  error.value = null
  try {
    rows.value = await listClassements(props.agentId)
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

watch(
  () => props.agentId,
  () => void charger(),
  { immediate: true },
)

const enCours = computed(() => changementEnCours(rows.value))
const peutAjouter = computed(() => auth.can('agents.add_classement') && rows.value.length > 0)
const peutCorriger = (row: ClassementHistorique) =>
  auth.can('agents.change_classement') &&
  row.genre !== null &&
  !!row.operation &&
  modifiable(row.operation.statut)

const dialogue = ref(false)
const choisi = ref<ClassementHistorique | null>(null)
const precedent = ref<ClassementPrecedent | null>(null)

function ouvrir(row: ClassementHistorique | null) {
  choisi.value = row
  if (row) {
    precedent.value = row.precedent
  } else {
    const dernier = dernierClassement(rows.value)
    precedent.value = dernier && {
      id: dernier.id,
      echelon: dernier.echelon,
      grade: dernier.grade,
      grade_code: dernier.grade_code,
      grade_nom: dernier.grade_nom,
      echelon_numero: dernier.echelon_numero,
      date_effet: dernier.date_effet,
    }
  }
  dialogue.value = true
}

async function enregistre() {
  toast.add({
    severity: 'success',
    summary: 'Classement enregistré.',
    detail: 'Joignez la décision puis soumettez-le depuis la chronologie.',
    life: 5000,
  })
  await charger()
  emit('change')
}

defineExpose({ charger })
</script>

<template>
  <section class="sy-card" data-test="fiche-carriere">
    <h2 class="sy-card-title titre-carte">
      <span class="sy-icon"><i class="pi pi-chart-line" aria-hidden="true" /></span>
      Carrière
    </h2>
    <p v-if="loading" class="sy-muted">Chargement…</p>
    <Message v-else-if="error" severity="error" :closable="false">{{ error }}</Message>
    <template v-else>
      <ol v-if="rows.length" class="historique" data-test="carriere-liste">
        <li
          v-for="row in rows"
          :key="row.id"
          :class="{ rejete: row.operation?.statut === 'rejetee' }"
          data-test="carriere-ligne"
        >
          <div class="entete">
            <span class="genre">{{ row.genre ? GENRE_LIBELLE[row.genre] : 'Engagement' }}</span>
            <span class="sy-num sy-muted">{{ formatDate(row.date_effet) }}</span>
            <Tag
              v-if="row.operation && row.operation.statut !== 'validee'"
              :value="row.operation.statut_libelle"
              :severity="statutOperationSeverity(row.operation.statut)"
              data-test="carriere-statut"
            />
          </div>
          <div class="classement" data-test="carriere-classement">
            <template v-if="row.precedent">
              <span class="sy-muted"
                >{{ row.precedent.grade_code }} éch. {{ row.precedent.echelon_numero }}</span
              >
              <i class="pi pi-arrow-right fleche" aria-label="vers" />
            </template>
            <strong>{{ row.grade_code }} éch. {{ row.echelon_numero }}</strong>
            <span class="sy-muted"> — {{ row.grade_nom }}</span>
          </div>
          <div v-if="row.reference_decision" class="sy-muted" data-test="carriere-decision">
            Décision {{ row.reference_decision }} du {{ formatDate(row.date_decision) }}
          </div>
          <div
            v-if="row.operation?.statut === 'rejetee' && row.operation.dernier_motif"
            class="motif"
          >
            Rejeté : « {{ row.operation.dernier_motif }} »
          </div>
          <Button
            v-if="peutCorriger(row)"
            label="Corriger"
            icon="pi pi-pencil"
            size="small"
            text
            class="sy-no-print"
            data-test="carriere-corriger"
            @click="ouvrir(row)"
          />
        </li>
      </ol>
      <p v-else class="sy-muted" data-test="carriere-vide">Aucun classement enregistré.</p>
      <div v-if="peutAjouter" class="actions-carte sy-no-print">
        <Button
          label="Nouveau classement"
          icon="pi pi-plus"
          size="small"
          severity="secondary"
          outlined
          :disabled="!!enCours"
          data-test="carriere-ajouter"
          @click="ouvrir(null)"
        />
        <small v-if="enCours" class="sy-muted" data-test="carriere-en-cours">
          Un changement est en cours ({{ enCours.grade_code }} éch. {{ enCours.echelon_numero }}) :
          faites-le aboutir avant d'en saisir un autre.
        </small>
      </div>
      <ClassementDialog
        v-if="auth.can('agents.add_classement') || auth.can('agents.change_classement')"
        v-model:visible="dialogue"
        :agent-id="agentId"
        :classement="choisi"
        :precedent="precedent"
        @enregistre="enregistre"
      />
    </template>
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
  border-left: 2px solid var(--sy-border);
  padding-left: var(--sy-space-3);
  min-width: 0;
  overflow-wrap: break-word;
}

.historique li.rejete {
  opacity: 0.7;
}

.entete {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
}

.genre {
  font-weight: 600;
}

.fleche {
  margin: 0 var(--sy-space-2);
  font-size: 0.8em;
  color: var(--sy-muted);
}

.motif {
  color: var(--sy-danger);
}

.actions-carte {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2);
  margin-top: var(--sy-space-3);
}
</style>
