<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  ETAT_SEVERITE,
  fetchSessions,
  type EtatSession,
  type Session,
} from '@/features/formation/api/sessions'
import { normalise } from '@/features/referentiels/components/tree'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'

import SessionDetail from './SessionDetail.vue'
import SessionDialog from './SessionDialog.vue'

/** « Formation › Sessions »: the sessions of a year, then one of them (training sessions). */
const props = defineProps<{ ouvrir?: number | null }>()
const auth = useAuthStore()
const toast = useToast()
const annee = ref(new Date())
const sessions = ref<Session[]>([])
const loading = ref(true)
const error = ref<string | null>(null)
const texte = ref('')
const ouverte = ref<number | null>(props.ouvrir ?? null)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const lues = await fetchSessions(annee.value.getFullYear())
    if (call === latest) sessions.value = lues
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
onMounted(charger)
watch(annee, charger)

const visibles = computed(() => {
  const cherche = normalise(texte.value.trim())
  return sessions.value.filter((s) =>
    [s.formation_intitule, s.organisme_nom, s.lieu].some((t) => normalise(t).includes(cherche)),
  )
})

const peutSaisir = computed(() => auth.can('formation.add_session'))
const formulaire = ref(false)
function creee(id: number) {
  toast.add({ severity: 'success', summary: 'Session enregistrée.', life: 4000 })
  ouverte.value = id
}
function retour() {
  ouverte.value = null
  void charger()
}
</script>

<template>
  <SessionDetail v-if="ouverte !== null" :id="ouverte" @retour="retour" />
  <template v-else>
    <div class="toolbar" role="search" aria-label="Filtrer les sessions">
      <DatePicker
        v-model="annee"
        view="year"
        date-format="yy"
        aria-label="Année"
        :manual-input="false"
        show-icon
        icon-display="input"
        class="annee"
        data-test="sessions-annee"
      />
      <IconField class="search">
        <InputIcon class="pi pi-search" />
        <InputText
          v-model="texte"
          placeholder="Formation, organisme ou lieu"
          aria-label="Rechercher une session"
          data-test="sessions-texte"
        />
      </IconField>
      <Button
        v-if="peutSaisir"
        label="Nouvelle session"
        icon="pi pi-plus"
        class="ajouter"
        data-test="sessions-ajouter"
        @click="formulaire = true"
      />
    </div>
    <Message v-if="error" severity="error" :closable="false" data-test="sessions-erreur">
      Les sessions n'ont pas pu être chargées : {{ error }}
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
      data-test="sessions"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide">
          {{
            texte.trim()
              ? 'Aucune session ne correspond.'
              : `Aucune session en ${annee.getFullYear()}.`
          }}
        </p>
      </template>
      <Column header="Formation">
        <template #body="{ data }">
          <button type="button" class="lien" data-test="session" @click="ouverte = data.id">
            {{ data.formation_intitule }}
          </button>
          <span class="bloc sy-muted">{{ data.organisme_nom }}</span>
        </template>
      </Column>
      <Column header="Dates">
        <template #body="{ data }">
          <span class="dates">Du {{ formatDate(data.date_debut) }}</span>
          <span class="dates">au {{ formatDate(data.date_fin) }}</span>
        </template>
      </Column>
      <Column header="Lieu">
        <template #body="{ data }">
          {{ data.lieu }}
          <span v-if="data.a_l_etranger" class="bloc sy-muted">À l'étranger</span>
        </template>
      </Column>
      <Column header="Participants">
        <template #body="{ data }">
          <span class="sy-num"
            >{{ data.valides }}<template v-if="data.places"> / {{ data.places }}</template></span
          >
          <span v-if="data.inscrits > data.valides" class="bloc sy-muted">
            {{ data.inscrits - data.valides }} à valider
          </span>
        </template>
      </Column>
      <Column header="État">
        <template #body="{ data }">
          <Tag :value="data.etat_libelle" :severity="ETAT_SEVERITE[data.etat as EtatSession]" />
          <span v-if="data.a_saisir" class="bloc sy-muted" data-test="session-a-saisir">
            {{ data.a_saisir > 1 ? `${data.a_saisir} résultats attendus` : '1 résultat attendu' }}
          </span>
        </template>
      </Column>
    </DataTable>
    <SessionDialog v-if="peutSaisir" v-model:visible="formulaire" :session="null" @fait="creee" />
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.annee {
  width: 8rem;
}

.dates {
  display: block;
  white-space: nowrap;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.lien {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.lien:hover {
  text-decoration: underline;
}
</style>
