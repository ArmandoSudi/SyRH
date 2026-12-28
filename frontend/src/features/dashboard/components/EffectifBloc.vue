<script setup lang="ts">
import { computed, ref } from 'vue'
import Button from 'primevue/button'
import SelectButton from 'primevue/selectbutton'
import { RouterLink } from 'vue-router'

import type { Effectif, Repartition } from '@/features/dashboard/api/pilotage'
import BarresListe from '@/shared/ui/BarresListe.vue'
import ColonnesMois from '@/shared/ui/ColonnesMois.vue'
import StatCard from '@/shared/ui/StatCard.vue'
import { formatDate } from '@/shared/utils/dates'

/** The staff: headcount, splits, planned departures (dashboard D2 to D4). */
const props = defineProps<{ effectif: Effectif }>()

const LECTURES: { value: Repartition; label: string }[] = [
  { value: 'service', label: 'Service' },
  { value: 'categorie', label: 'Catégorie' },
  { value: 'grade', label: 'Grade' },
  { value: 'sexe', label: 'Sexe' },
  { value: 'age', label: 'Âge' },
]
const lecture = ref<Repartition>('service')
const VISIBLES = 8
const tout = ref(false)
const parts = computed(() => {
  const toutes = props.effectif.repartitions[lecture.value]
  return tout.value ? toutes : toutes.slice(0, VISIBLES)
})
const reste = computed(() => props.effectif.repartitions[lecture.value].length - VISIBLES)
const departs = computed(() => props.effectif.departs.slice(0, 6))
const annee = computed(() => props.effectif.jour.slice(0, 4))
const enRetard = (jour: string) => jour < props.effectif.jour
</script>

<template>
  <div class="pile">
    <div class="tuiles">
      <StatCard
        featured
        label="Effectif"
        :value="String(effectif.effectif)"
        icon="pi pi-users"
        :caption="
          effectif.hors_effectif
            ? `et ${effectif.hors_effectif} en détachement ou en disponibilité`
            : 'agents en activité'
        "
        data-test="effectif"
      />
      <StatCard
        label="Engagements"
        :value="String(effectif.engagements)"
        icon="pi pi-user-plus"
        :caption="`depuis le 1er janvier ${annee}`"
      />
      <StatCard
        label="Sorties"
        :value="String(effectif.sorties)"
        icon="pi pi-user-minus"
        :caption="`depuis le 1er janvier ${annee}`"
      />
      <StatCard
        label="Départs prévus"
        :value="String(effectif.departs.length)"
        icon="pi pi-calendar-clock"
        caption="dans les 12 mois"
        data-test="departs"
      />
    </div>

    <div class="deux">
      <article class="sy-card" data-test="repartition">
        <h2 class="sy-card-title">
          <span class="sy-icon"><i class="pi pi-chart-bar" aria-hidden="true" /></span>
          Répartition de l'effectif
        </h2>
        <SelectButton
          v-model="lecture"
          :options="LECTURES"
          option-label="label"
          option-value="value"
          :allow-empty="false"
          aria-label="Répartition par"
          size="small"
          class="lectures"
          data-test="repartition-lecture"
          @update:model-value="tout = false"
        />
        <BarresListe
          :parts="parts"
          :total="effectif.effectif"
          :label="`Effectif par ${LECTURES.find((l) => l.value === lecture)!.label.toLowerCase()}`"
        />
        <Button
          v-if="reste > 0"
          :label="tout ? 'Réduire' : `Voir les ${reste} autres`"
          severity="secondary"
          text
          size="small"
          class="suite"
          data-test="repartition-suite"
          @click="tout = !tout"
        />
      </article>

      <div class="pile">
        <article class="sy-card">
          <h2 class="sy-card-title">
            <span class="sy-icon"><i class="pi pi-chart-line" aria-hidden="true" /></span>
            Effectif en fin de mois
          </h2>
          <ColonnesMois
            :mois="effectif.evolution"
            label="Effectif en fin de mois"
            :ecrire="(n) => `${n} agents`"
          />
        </article>
        <article class="sy-card">
          <h2 class="sy-card-title">
            <span class="sy-icon"><i class="pi pi-calendar-clock" aria-hidden="true" /></span>
            Prochains départs
          </h2>
          <p v-if="!departs.length" class="sy-muted">Aucun départ prévu dans les 12 mois.</p>
          <ol v-else class="departs">
            <li v-for="d in departs" :key="d.agent" data-test="depart">
              <span class="qui">
                <RouterLink :to="`/agents/${d.agent}`">{{ d.nom }}</RouterLink>
                <span class="sy-muted">{{ d.motif }}, {{ d.service || 'sans service' }}</span>
              </span>
              <span class="sy-num quand">
                {{ formatDate(d.date) }}
                <span v-if="enRetard(d.date)" class="retard">En retard</span>
              </span>
            </li>
          </ol>
          <RouterLink to="/agents/retraites" class="lien">Prévisions de retraite</RouterLink>
        </article>
      </div>
    </div>
  </div>
</template>

<style scoped>
.pile {
  display: grid;
  gap: var(--sy-space-4);
  align-content: start;
  min-width: 0;
}

.tuiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(13.5rem, 1fr));
  gap: var(--sy-space-4);
}

.deux {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 22rem), 1fr));
  gap: var(--sy-space-4);
  align-items: start;
}

.sy-card-title {
  margin-bottom: var(--sy-space-4);
}

.lectures {
  flex-wrap: wrap;
  margin-bottom: var(--sy-space-4);
}

.suite {
  margin-top: var(--sy-space-3);
}

.departs {
  display: grid;
  gap: var(--sy-space-3);
  margin: 0 0 var(--sy-space-3);
  padding: 0;
  list-style: none;
}

.departs li {
  display: flex;
  justify-content: space-between;
  gap: var(--sy-space-3);
}

.qui,
.quand {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.qui .sy-muted {
  font-size: 0.85rem;
}

.quand {
  align-items: flex-end;
}

.retard {
  color: var(--sy-danger);
  font-size: 0.85rem;
}

.lien {
  font-size: 0.9rem;
}
</style>
