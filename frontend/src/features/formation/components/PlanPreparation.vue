<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { useToast } from 'primevue/usetoast'

import { useAuthStore } from '@/features/auth/stores/auth'
import { fetchFormations, type Formation } from '@/features/formation/api/catalogue'
import {
  ajouterBesoins,
  enregistrerLignes,
  soumettrePlan,
  TRIMESTRES,
  type Plan,
  type Suivi,
} from '@/features/formation/api/plans'
import { montant } from '@/features/paie/api/calcul'
import { statutOperationSeverity } from '@/features/validations/components/statuts'
import { useEnvoi } from '@/shared/forms/useEnvoi'

/** The version of the plan not approved yet: its lines, saved together, then submitted (training
 * plan D3 to D6). */
const props = defineProps<{ plan: Plan; revision: boolean }>()
const emit = defineEmits<{ fait: [suivi: Suivi] }>()

const auth = useAuthStore()
const toast = useToast()
const peutModifier = computed(
  () => props.plan.modifiable && auth.can('formation.change_planformation'),
)
interface Ligne {
  formation: number
  intitule: string
  agents: number
  cout: number | null
  trimestre: number | null
}
const lignes = ref<Ligne[]>([])
watch(
  () => props.plan,
  (plan) => {
    lignes.value = plan.lignes.map((l) => ({ ...l, cout: l.cout === null ? null : Number(l.cout) }))
  },
  { immediate: true },
)
const total = computed(() => lignes.value.reduce((somme, l) => somme + (l.cout ?? 0), 0))

const catalogue = ref<Formation[]>([])
const { errors, general, sending, envoyer } = useEnvoi()
onMounted(() => {
  if (peutModifier.value) {
    void envoyer(async () => {
      catalogue.value = await fetchFormations()
    })
  }
})
const absentes = computed(() => {
  const prises = new Set(lignes.value.map((l) => l.formation))
  return catalogue.value.filter((f) => f.actif && !prises.has(f.id))
})
function ajouter(id: number | null) {
  const formation = catalogue.value.find((f) => f.id === id)
  if (!formation) return
  lignes.value.push({
    formation: formation.id,
    intitule: formation.intitule,
    agents: 1,
    cout: null,
    trimestre: null,
  })
}

const corps = () =>
  lignes.value.map(({ formation, agents, cout, trimestre }) => ({
    formation,
    agents,
    cout: cout === null ? null : cout.toFixed(2),
    trimestre,
  }))

/** What is typed is saved first, so that nothing is lost nor submitted as it was. */
async function envoyerPlan(texte: string, suite?: (id: number) => Promise<Suivi>) {
  let lu: Suivi | null = null
  let enregistre: Suivi | null = null
  const accepte = await envoyer(async () => {
    enregistre = lu = await enregistrerLignes(props.plan.id, corps())
    if (suite) lu = await suite(props.plan.id)
  })
  if (accepte && lu) {
    toast.add({ severity: 'success', summary: texte, life: 4000 })
    emit('fait', lu)
  } else if (enregistre) {
    emit('fait', enregistre)
  }
}
</script>

<template>
  <section class="preparation" data-test="plan-preparation">
    <div class="entete">
      <h3>{{ revision ? `Révision, version ${plan.numero}` : `Plan ${plan.annee}` }}</h3>
      <Tag
        :value="plan.modifiable && !plan.rejet ? 'En préparation' : plan.statut_libelle"
        :severity="statutOperationSeverity(plan.statut)"
      />
      <strong class="total" data-test="plan-total">{{ montant(total) }} USD</strong>
    </div>
    <Message v-if="plan.rejet" severity="warn" :closable="false" data-test="plan-rejet">
      Rejeté : {{ plan.rejet }}
    </Message>
    <Message
      v-for="m in [general, ...(errors.lignes ?? [])].filter(Boolean)"
      :key="m!"
      severity="error"
      :closable="false"
      data-test="plan-refus"
    >
      {{ m }}
    </Message>
    <p v-if="!lignes.length" class="sy-muted">Aucune formation pour l'instant.</p>
    <div
      v-for="(ligne, n) in lignes"
      :key="ligne.formation"
      class="ligne"
      role="group"
      :aria-label="ligne.intitule"
      data-test="plan-ligne"
    >
      <strong class="nom">{{ ligne.intitule }}</strong>
      <template v-if="peutModifier">
        <InputNumber
          v-model="ligne.agents"
          :min="1"
          :max="9999"
          suffix=" agent(s)"
          :aria-label="`Agents pour ${ligne.intitule}`"
          class="agents"
          data-test="plan-agents"
        />
        <InputNumber
          v-model="ligne.cout"
          locale="fr-FR"
          :min="0"
          :max="9999999999"
          :max-fraction-digits="2"
          suffix=" USD"
          placeholder="Coût prévu"
          :aria-label="`Coût prévu de ${ligne.intitule}`"
          class="cout"
          data-test="plan-cout"
        />
        <Select
          v-model="ligne.trimestre"
          :options="TRIMESTRES"
          option-label="label"
          option-value="value"
          placeholder="Trimestre"
          show-clear
          :aria-label="`Trimestre de ${ligne.intitule}`"
          class="trimestre"
        />
        <Button
          icon="pi pi-times"
          severity="secondary"
          text
          rounded
          :aria-label="`Retirer ${ligne.intitule}`"
          data-test="plan-retirer"
          @click="lignes.splice(n, 1)"
        />
      </template>
      <span v-else>
        {{ ligne.agents }} {{ ligne.agents > 1 ? 'agents' : 'agent' }}, {{ montant(ligne.cout)
        }}{{ ligne.cout === null ? '' : ' USD'
        }}{{ ligne.trimestre ? `, T${ligne.trimestre}` : '' }}
      </span>
    </div>
    <div v-if="peutModifier" class="bas">
      <Select
        :model-value="null"
        :options="absentes"
        option-label="intitule"
        option-value="id"
        filter
        placeholder="Ajouter une formation"
        aria-label="Ajouter une formation"
        empty-message="Tout le catalogue est au plan."
        class="ajout"
        data-test="plan-ajouter"
        @update:model-value="ajouter"
      />
      <Button
        label="Reprendre les besoins"
        icon="pi pi-list"
        severity="secondary"
        text
        :disabled="sending"
        data-test="plan-besoins"
        @click="envoyerPlan('Besoins repris.', ajouterBesoins)"
      />
      <span class="espace" />
      <Button
        label="Enregistrer"
        severity="secondary"
        outlined
        :disabled="sending"
        data-test="plan-enregistrer"
        @click="envoyerPlan('Plan enregistré.')"
      />
      <Button
        label="Soumettre"
        icon="pi pi-send"
        :loading="sending"
        data-test="plan-soumettre"
        @click="envoyerPlan('Plan soumis au chef de service.', soumettrePlan)"
      />
    </div>
  </section>
</template>

<style scoped>
.preparation {
  display: flex;
  flex-direction: column;
  gap: var(--sy-space-3);
  margin-bottom: var(--sy-space-5);
  padding: var(--sy-space-4);
  border: 1px solid var(--sy-border);
  border-radius: var(--sy-radius-md);
}

.entete,
.ligne,
.bas {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--sy-space-2) var(--sy-space-3);
}

.entete h3 {
  margin: 0;
  font-size: 1.05rem;
}

.total {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.ligne {
  padding-bottom: var(--sy-space-3);
  border-bottom: 1px solid var(--sy-border);
}

.nom {
  flex: 1 1 14rem;
}

.agents :deep(input) {
  width: 8rem;
}

.cout :deep(input) {
  width: 10rem;
}

.trimestre {
  width: 9rem;
}

.ajout {
  min-width: min(100%, 16rem);
}

.espace {
  flex: 1;
}
</style>
