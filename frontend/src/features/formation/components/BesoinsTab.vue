<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import {
  ecarterBesoin,
  ETAT_BESOIN,
  fetchBesoins,
  reprendreBesoin,
  type Besoin,
  type EtatBesoin,
} from '@/features/formation/api/plans'
import { messagesErreur } from '@/features/validations/components/statuts'
import MotifDialog from '@/shared/forms/MotifDialog.vue'

import BesoinDialog from './BesoinDialog.vue'

/** « Formation › Besoins »: what the services ask for, and what the plan makes of it (training
 * plan D1, D2). */
const auth = useAuthStore()
const toast = useToast()
const jour = ref(new Date())
const annee = computed(() => jour.value.getFullYear())
const besoins = ref<Besoin[]>([])
const loading = ref(true)
const error = ref<string | null>(null)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const lus = await fetchBesoins(annee.value)
    if (call === latest) besoins.value = lus
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
onMounted(charger)
watch(annee, charger)

const peutSaisir = computed(() => auth.can('formation.change_besoin'))
const choisi = ref<Besoin | null>(null)
const formulaire = ref(false)
const ecart = ref(false)
function ouvrir(besoin: Besoin | null) {
  choisi.value = besoin
  formulaire.value = true
}
function demanderEcart(besoin: Besoin) {
  choisi.value = besoin
  ecart.value = true
}
function fait(summary: string) {
  toast.add({ severity: 'success', summary, life: 4000 })
  void charger()
}
async function reprendre(besoin: Besoin) {
  try {
    await reprendreBesoin(besoin.id)
    fait('Besoin repris.')
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  }
}
</script>

<template>
  <div class="toolbar">
    <DatePicker
      v-model="jour"
      view="year"
      date-format="yy"
      aria-label="Année"
      :manual-input="false"
      show-icon
      icon-display="input"
      class="annee"
      data-test="besoins-annee"
    />
    <Button
      v-if="peutSaisir"
      label="Nouveau besoin"
      icon="pi pi-plus"
      class="ajouter"
      data-test="besoins-ajouter"
      @click="ouvrir(null)"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="besoins-erreur">
    Les besoins n'ont pas pu être chargés : {{ error }}
  </Message>
  <DataTable
    v-else
    :value="besoins"
    :loading="loading"
    data-key="id"
    size="small"
    paginator
    :rows="25"
    :always-show-paginator="false"
    class="liste"
    data-test="besoins"
  >
    <template #empty>
      <p v-if="!loading" class="sy-muted vide">Aucun besoin pour {{ annee }}.</p>
    </template>
    <Column header="Formation">
      <template #body="{ data }">
        <strong>{{ data.formation_intitule }}</strong>
        <span v-if="data.motif" class="bloc sy-muted">{{ data.motif }}</span>
      </template>
    </Column>
    <Column header="Service" field="unite_nom" />
    <Column header="Agents" field="agents" />
    <Column header="Priorité">
      <template #body="{ data }">
        <Tag v-if="data.priorite === 'haute'" value="Haute" severity="danger" />
        <template v-else>{{ data.priorite_libelle }}</template>
      </template>
    </Column>
    <Column header="Suite">
      <template #body="{ data }">
        <Tag
          :value="ETAT_BESOIN[data.etat as EtatBesoin].label"
          :severity="ETAT_BESOIN[data.etat as EtatBesoin].severity"
          data-test="besoin-etat"
        />
        <span v-if="data.motif_ecart" class="bloc sy-muted">{{ data.motif_ecart }}</span>
      </template>
    </Column>
    <Column v-if="peutSaisir" header="Actions">
      <template #body="{ data }">
        <span class="gestes">
          <template v-if="data.etat !== 'ecarte'">
            <Button
              icon="pi pi-pencil"
              severity="secondary"
              text
              rounded
              :aria-label="`Corriger ${data.formation_intitule}, ${data.unite_nom}`"
              data-test="besoin-corriger"
              @click="ouvrir(data)"
            />
            <Button
              v-if="data.etat === 'a_etudier'"
              label="Écarter"
              severity="secondary"
              text
              size="small"
              data-test="besoin-ecarter"
              @click="demanderEcart(data)"
            />
          </template>
          <Button
            v-else
            label="Reprendre"
            severity="secondary"
            text
            size="small"
            data-test="besoin-reprendre"
            @click="reprendre(data)"
          />
        </span>
      </template>
    </Column>
  </DataTable>
  <BesoinDialog
    v-if="peutSaisir"
    v-model:visible="formulaire"
    :besoin="choisi"
    :annee="annee"
    @fait="fait"
  />
  <MotifDialog
    v-if="choisi"
    v-model:visible="ecart"
    titre="Écarter ce besoin"
    action="Écarter"
    :faire="(motif) => ecarterBesoin(choisi!.id, motif)"
    @fait="fait('Besoin écarté.')"
  >
    {{ choisi.formation_intitule }}, {{ choisi.unite_nom }} : ce besoin n'ira pas au plan. Il reste
    sur la liste.
  </MotifDialog>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.annee {
  width: 8rem;
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.gestes {
  display: flex;
  align-items: center;
  white-space: nowrap;
}
</style>
