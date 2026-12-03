<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import MultiSelect from 'primevue/multiselect'
import Tag from 'primevue/tag'
import ToggleSwitch from 'primevue/toggleswitch'
import { useToast } from 'primevue/usetoast'

import DernierCalcul from '@/features/alertes/components/DernierCalcul.vue'
import { useAuthStore } from '@/features/auth/stores/auth'
import {
  corrigerTypeAlerte,
  fetchGroupesAlerte,
  fetchTypesAlerte,
  lireDelais,
  type Groupe,
  type TypeAlerte,
} from '@/features/referentiels/api/referentiels'
import { ApiError } from '@/shared/utils/http'

/**
 * The alert types (alert engine D5, D19): how many days before a deadline each alert
 * opens, and which profiles read it. Every Référentiels reader sees them; the reference
 * data editors correct them. A change applies from the next daily run.
 */
const auth = useAuthStore()
const toast = useToast()

const types = ref<TypeAlerte[]>([])
const groupes = ref<Groupe[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

const peutModifier = computed(() => auth.can('referentiels.change_typealerte'))

async function load() {
  loading.value = true
  error.value = null
  try {
    const [rows, profils] = await Promise.all([fetchTypesAlerte(), fetchGroupesAlerte()])
    types.value = rows
    groupes.value = profils
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)

// The edit dialog.
const edite = ref<TypeAlerte | null>(null)
const nom = ref('')
const delais = ref('')
const actif = ref(true)
const choisis = ref<number[]>([])
const erreurs = ref<Record<string, string[]>>({})
const enregistrement = ref(false)

function ouvrir(row: TypeAlerte) {
  edite.value = row
  nom.value = row.nom
  delais.value = row.delais_jours.join(', ')
  actif.value = row.actif
  choisis.value = [...row.groupes]
  erreurs.value = {}
}

async function enregistrer() {
  const row = edite.value
  if (!row) return
  const lus = lireDelais(delais.value)
  if (lus === null) {
    erreurs.value = { delais_jours: ['Indiquez des nombres de jours, séparés par des virgules.'] }
    return
  }
  enregistrement.value = true
  erreurs.value = {}
  try {
    const saved = await corrigerTypeAlerte(row.id, {
      nom: nom.value,
      delais_jours: lus,
      actif: actif.value,
      groupes: choisis.value,
    })
    types.value = types.value.map((t) => (t.id === saved.id ? saved : t))
    edite.value = null
    toast.add({
      severity: 'success',
      summary: "Type d'alerte enregistré.",
      detail: `${saved.nom} : à partir du prochain calcul.`,
      life: 4000,
    })
  } catch (e) {
    if (e instanceof ApiError && Object.keys(e.fieldErrors).length) {
      erreurs.value = e.fieldErrors
    } else {
      erreurs.value = { non_field_errors: [e instanceof Error ? e.message : String(e)] }
    }
  } finally {
    enregistrement.value = false
  }
}
</script>

<template>
  <p class="sy-muted intro">
    Chaque matin, SyRH recherche les échéances à venir. Une alerte s'ouvre quand une échéance entre
    dans un des délais de son type, par exemple 90 puis 30 jours avant. Seuls les profils
    destinataires la lisent, dans la page Alertes.
  </p>

  <DernierCalcul class="dernier-calcul" />

  <Message v-if="error" severity="error" :closable="false" data-test="types-alerte-error">
    Les types d'alerte n'ont pas pu être chargés : {{ error }}
  </Message>

  <DataTable :value="types" :loading="loading" data-key="id" data-test="types-alerte">
    <Column header="Type d'alerte" field="nom" />
    <Column header="Délais">
      <template #body="{ data }">
        <span class="delais">
          <Tag
            v-for="jours in data.delais_jours"
            :key="jours"
            :value="`${jours} j`"
            severity="secondary"
          />
        </span>
      </template>
    </Column>
    <Column header="Destinataires">
      <template #body="{ data }">
        {{ data.groupes_noms.join(', ') || 'Aucun profil' }}
      </template>
    </Column>
    <Column header="État">
      <template #body="{ data }">
        <Tag
          :value="data.actif ? 'Actif' : 'Inactif'"
          :severity="data.actif ? 'success' : 'secondary'"
        />
      </template>
    </Column>
    <Column v-if="peutModifier" header="" class="actions">
      <template #body="{ data }">
        <Button
          icon="pi pi-pencil"
          text
          rounded
          :aria-label="`Modifier ${data.nom}`"
          data-test="type-alerte-modifier"
          @click="ouvrir(data)"
        />
      </template>
    </Column>
  </DataTable>

  <Dialog
    :visible="edite !== null"
    modal
    header="Modifier le type d'alerte"
    class="dialog"
    @update:visible="(v: boolean) => !v && (edite = null)"
  >
    <form class="form" data-test="type-alerte-form" @submit.prevent="enregistrer">
      <Message v-if="erreurs.non_field_errors" severity="error" :closable="false">
        {{ erreurs.non_field_errors.join(' ') }}
      </Message>
      <div class="field">
        <label for="type-alerte-nom">Nom</label>
        <InputText id="type-alerte-nom" v-model="nom" :invalid="!!erreurs.nom" />
        <small v-if="erreurs.nom" class="erreur">{{ erreurs.nom.join(' ') }}</small>
      </div>
      <div class="field">
        <label for="type-alerte-delais">Délais (jours avant l'échéance)</label>
        <InputText
          id="type-alerte-delais"
          v-model="delais"
          placeholder="90, 30"
          :invalid="!!erreurs.delais_jours"
          data-test="type-alerte-delais"
        />
        <small v-if="erreurs.delais_jours" class="erreur" data-test="type-alerte-delais-erreur">{{
          erreurs.delais_jours.join(' ')
        }}</small>
        <small v-else class="sy-muted">De 1 à 730 jours, séparés par des virgules.</small>
      </div>
      <div class="field">
        <label for="type-alerte-groupes">Profils destinataires</label>
        <MultiSelect
          v-model="choisis"
          input-id="type-alerte-groupes"
          :options="groupes"
          option-label="name"
          option-value="id"
          display="chip"
          filter
          placeholder="Aucun profil"
          data-test="type-alerte-groupes"
        />
      </div>
      <div class="switch">
        <ToggleSwitch v-model="actif" input-id="type-alerte-actif" />
        <label for="type-alerte-actif">Actif : ouvre des alertes</label>
      </div>
      <div class="buttons">
        <Button label="Annuler" severity="secondary" text @click="edite = null" />
        <Button
          type="submit"
          label="Enregistrer"
          :loading="enregistrement"
          data-test="type-alerte-enregistrer"
        />
      </div>
    </form>
  </Dialog>
</template>

<style scoped>
.intro {
  margin: 0 0 var(--sy-space-4);
  max-width: 48rem;
}

.dernier-calcul {
  margin-bottom: var(--sy-space-3);
}

.delais {
  display: flex;
  flex-wrap: wrap;
  gap: var(--sy-space-1);
}

.dialog {
  width: min(32rem, 95vw);
}

.form {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
}

.field {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-1);
}

.switch {
  display: flex;
  align-items: center;
  gap: var(--sy-space-2);
}

.erreur {
  color: var(--p-red-500);
}

.buttons {
  display: flex;
  justify-content: flex-end;
  gap: var(--sy-space-2);
}
</style>
