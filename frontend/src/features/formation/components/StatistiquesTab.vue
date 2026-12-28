<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import DatePicker from 'primevue/datepicker'
import Message from 'primevue/message'
import SelectButton from 'primevue/selectbutton'
import { useToast } from 'primevue/usetoast'

import {
  fetchStatistiques,
  fetchStatistiquesExcel,
  LECTURES,
  type Lecture,
  type Statistiques,
} from '@/features/formation/api/statistiques'
import { montant } from '@/features/paie/api/calcul'
import { messagesErreur } from '@/features/validations/components/statuts'
import { formatDate } from '@/shared/utils/dates'
import { telecharger } from '@/shared/utils/http'

/** « Formation › Statistiques »: who was trained in a year, for how long, at what cost (training
 * statistics). */
const toast = useToast()
const jour = ref(new Date())
const annee = computed(() => jour.value.getFullYear())
const lecture = ref<Lecture>('service')
const lues = ref<Statistiques | null>(null)
const loading = ref(true)
const error = ref<string | null>(null)

let latest = 0
async function charger() {
  const call = ++latest
  loading.value = true
  error.value = null
  try {
    const recues = await fetchStatistiques(annee.value)
    if (call === latest) lues.value = recues
  } catch (e) {
    if (call === latest) error.value = messagesErreur(e).join(' ')
  } finally {
    if (call === latest) loading.value = false
  }
}
onMounted(charger)
watch(annee, charger)

const rangs = computed(() => lues.value?.lectures[lecture.value] ?? [])
const pourcent = (part: number | null) =>
  part === null ? '—' : `${part.toLocaleString('fr-FR', { minimumFractionDigits: 1 })} %`
const chiffres = computed(() => {
  const t = lues.value?.total
  if (!t) return []
  return [
    { libelle: 'Agents formés', valeur: `${t.agents} sur ${t.effectif}` },
    { libelle: 'Part formée', valeur: pourcent(t.part) },
    { libelle: 'Heures de formation', valeur: t.heures.toLocaleString('fr-FR') },
    { libelle: 'Coût', valeur: `${montant(t.cout)} USD` },
  ]
})
/** What keeps the figures from being complete. */
const reserves = computed(() => {
  const s = lues.value
  if (!s) return []
  return [
    s.a_saisir && `${s.a_saisir} ${s.a_saisir > 1 ? 'présences' : 'présence'} à saisir`,
    s.sans_cout && `${s.sans_cout} ${s.sans_cout > 1 ? 'sessions' : 'session'} sans coût`,
    Number(s.sans_participant) &&
      `${montant(s.sans_participant)} USD de sessions sans participant, non répartis`,
  ].filter(Boolean)
})

const occupe = ref(false)
async function exporter() {
  occupe.value = true
  try {
    telecharger(await fetchStatistiquesExcel(annee.value))
  } catch (e) {
    toast.add({ severity: 'error', summary: messagesErreur(e).join(' '), life: 6000 })
  } finally {
    occupe.value = false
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
      data-test="stats-annee"
    />
    <SelectButton
      v-model="lecture"
      :options="LECTURES"
      option-label="label"
      option-value="value"
      :allow-empty="false"
      aria-label="Regrouper"
      class="groupes"
      data-test="stats-lecture"
    />
    <Button
      label="Excel"
      icon="pi pi-file-excel"
      severity="secondary"
      outlined
      class="ajouter"
      :loading="occupe"
      data-test="stats-excel"
      @click="exporter"
    />
  </div>
  <Message v-if="error" severity="error" :closable="false" data-test="stats-erreur">
    Les statistiques n'ont pas pu être lues : {{ error }}
  </Message>
  <template v-else>
    <dl v-if="lues" class="chiffres" data-test="stats-chiffres">
      <div v-for="c in chiffres" :key="c.libelle">
        <dt>{{ c.libelle }}</dt>
        <dd>{{ c.valeur }}</dd>
      </div>
    </dl>
    <Message
      v-if="reserves.length"
      severity="warn"
      :closable="false"
      class="reserves"
      data-test="stats-reserves"
    >
      À compléter : {{ reserves.join(' ; ') }}.
    </Message>
    <DataTable
      :value="rangs"
      :loading="loading"
      data-key="cle"
      size="small"
      class="liste"
      data-test="stats"
    >
      <template #empty>
        <p v-if="!loading" class="sy-muted vide">Aucune session terminée en {{ annee }}.</p>
      </template>
      <Column :header="LECTURES.find((l) => l.value === lecture)!.label">
        <template #body="{ data }"
          ><strong>{{ data.nom }}</strong></template
        >
      </Column>
      <Column v-if="lecture !== 'formation'" header="Effectif" field="effectif" class="nombre" />
      <Column header="Agents formés" field="agents" class="nombre" />
      <Column v-if="lecture !== 'formation'" header="Part formée" class="nombre">
        <template #body="{ data }">{{ pourcent(data.part) }}</template>
      </Column>
      <Column header="Participations" field="participations" class="nombre" />
      <Column header="Heures" field="heures" class="nombre" />
      <Column header="Coût (USD)" class="nombre">
        <template #body="{ data }">{{ montant(data.cout) }}</template>
      </Column>
    </DataTable>
    <p v-if="lues" class="sy-muted note">
      Sessions terminées de l'année. Effectif au {{ formatDate(lues.jour) }}. Un agent est formé
      quand il a suivi la session, même en partie ; le coût est partagé entre les inscrits.
    </p>
  </template>
</template>

<style scoped src="@/shared/forms/listes.css"></style>
<style scoped>
.annee {
  width: 8rem;
}

.groupes {
  flex-wrap: wrap;
}

.reserves {
  margin-bottom: var(--sy-space-4);
}

.note {
  margin: var(--sy-space-3) 0 0;
  font-size: 0.85rem;
}
</style>
