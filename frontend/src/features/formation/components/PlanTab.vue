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
import { creerPlan, fetchSuivi, type Suivi } from '@/features/formation/api/plans'
import { montant } from '@/features/paie/api/calcul'
import { messagesErreur } from '@/features/validations/components/statuts'

import PlanPreparation from './PlanPreparation.vue'

/** « Formation › Plan et budget »: the year's plan, what is spent against it, and the version in
 * preparation (training plan). */
const auth = useAuthStore()
const toast = useToast()
const jour = ref(new Date())
const annee = computed(() => jour.value.getFullYear())
const suivi = ref<Suivi | null>(null)
const error = ref<string | null>(null)
const envoi = ref(false)

let latest = 0
async function charger() {
  const call = ++latest
  error.value = null
  suivi.value = null
  try {
    const lu = await fetchSuivi(annee.value)
    if (call === latest) suivi.value = lu
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  }
}
onMounted(charger)
watch(annee, charger)

const peutSaisir = computed(() => auth.can('formation.add_planformation'))
async function preparer() {
  envoi.value = true
  try {
    suivi.value = await creerPlan(annee.value)
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  } finally {
    envoi.value = false
  }
}

const chiffres = computed(() => {
  const t = suivi.value?.total ?? {}
  return [
    { nom: 'budget', libelle: 'Budget approuvé', valeur: t.budget ?? '0' },
    { nom: 'realise', libelle: 'Réalisé', valeur: t.realise ?? '0' },
    { nom: 'engage', libelle: 'Engagé', valeur: t.engage ?? '0' },
    { nom: 'reste', libelle: 'Reste', valeur: t.reste ?? '0' },
  ]
})
const depasse = (valeur: string) => Number(valeur) < 0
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
      data-test="plan-annee"
    />
    <Button
      v-if="peutSaisir && suivi && !suivi.en_preparation"
      :label="suivi.en_vigueur ? 'Réviser le plan' : `Préparer le plan ${annee}`"
      icon="pi pi-file-edit"
      class="ajouter"
      :loading="envoi"
      data-test="plan-preparer"
      @click="preparer"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="plan-erreur">
    Le plan n'a pas pu être chargé : {{ error }}
  </Message>
  <template v-else-if="suivi">
    <PlanPreparation
      v-if="suivi.en_preparation"
      :plan="suivi.en_preparation"
      :revision="Boolean(suivi.en_vigueur)"
      @fait="suivi = $event"
    />
    <h3 v-if="suivi.en_vigueur" class="titre" data-test="plan-vigueur">
      Plan {{ annee }} approuvé<template v-if="suivi.en_vigueur.numero > 1"
        >, version {{ suivi.en_vigueur.numero }}</template
      >
    </h3>
    <p v-else class="sy-muted" data-test="plan-aucun">
      Aucun plan n'est approuvé pour {{ annee }} : chaque inscription demande l'approbation de la
      Direction RH.
    </p>
    <template v-if="suivi.lignes.length">
      <dl class="chiffres" data-test="plan-chiffres">
        <div v-for="c in chiffres" :key="c.nom">
          <dt>{{ c.libelle }}</dt>
          <dd :class="{ depasse: depasse(c.valeur) }">{{ montant(c.valeur) }} USD</dd>
        </div>
      </dl>
      <DataTable
        :value="suivi.lignes"
        data-key="formation"
        size="small"
        class="liste"
        data-test="plan-suivi"
      >
        <Column header="Formation">
          <template #body="{ data }">
            <strong>{{ data.intitule }}</strong>
            <Tag v-if="!data.au_plan" value="Hors plan" severity="warn" class="hors" />
          </template>
        </Column>
        <Column header="Trimestre">
          <template #body="{ data }">{{ data.trimestre ? `T${data.trimestre}` : '—' }}</template>
        </Column>
        <Column header="Sessions">
          <template #body="{ data }">
            {{ data.sessions }}
            <span v-if="data.sans_cout" class="bloc sy-muted" data-test="plan-sans-cout">
              {{ data.sans_cout }} sans coût
            </span>
          </template>
        </Column>
        <Column header="Agents">
          <template #body="{ data }">
            {{ data.agents }}<template v-if="data.au_plan"> / {{ data.agents_prevus }}</template>
          </template>
        </Column>
        <Column header="Budget" class="nombre">
          <template #body="{ data }">{{ data.au_plan ? montant(data.budget) : '—' }}</template>
        </Column>
        <Column header="Réalisé" class="nombre">
          <template #body="{ data }">{{ montant(data.realise) }}</template>
        </Column>
        <Column header="Engagé" class="nombre">
          <template #body="{ data }">{{ montant(data.engage) }}</template>
        </Column>
        <Column header="Reste" class="nombre">
          <template #body="{ data }">
            <span :class="{ depasse: depasse(data.reste) }">{{ montant(data.reste) }}</span>
          </template>
        </Column>
      </DataTable>
      <p class="sy-muted note">
        Montants en USD. Réalisé : sessions terminées. Engagé : sessions prévues ou en cours.
      </p>
    </template>
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.annee {
  width: 8rem;
}

.titre {
  margin: 0 0 var(--sy-space-3);
  font-size: 1.05rem;
}

.chiffres {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
  gap: var(--sy-space-3);
  margin: 0 0 var(--sy-space-4);
}

.chiffres > div {
  padding: var(--sy-space-3);
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-md);
}

.chiffres dt {
  color: var(--sy-muted);
  font-size: 0.85rem;
}

.chiffres dd {
  margin: 0;
  font-size: 1.15rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.depasse {
  color: var(--sy-danger);
}

.hors {
  margin-left: var(--sy-space-2);
}

.bloc {
  display: block;
  font-size: 0.85rem;
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}

.liste :deep(.nombre) {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.liste :deep(.nombre .p-datatable-column-header-content) {
  justify-content: flex-end;
}
</style>
