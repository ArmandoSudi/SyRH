<script setup lang="ts">
import { computed, onMounted, ref, useTemplateRef } from 'vue'
import { useRoute } from 'vue-router'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import { useAuthStore } from '@/features/auth/stores/auth'
import BaremesTable from '@/features/paie/components/BaremesTable.vue'
import CalculTable from '@/features/paie/components/CalculTable.vue'
import ComptesTable from '@/features/paie/components/ComptesTable.vue'
import ControleTable from '@/features/paie/components/ControleTable.vue'
import DecomptesTable from '@/features/paie/components/DecomptesTable.vue'
import DoubleTable from '@/features/paie/components/DoubleTable.vue'
import EtatsTable from '@/features/paie/components/EtatsTable.vue'
import EnTetesTable from '@/features/paie/components/EnTetesTable.vue'
import PeriodesTable from '@/features/paie/components/PeriodesTable.vue'
import PretsTable from '@/features/paie/components/PretsTable.vue'
import RubriquesTable from '@/features/paie/components/RubriquesTable.vue'
import SaisiesTable from '@/features/paie/components/SaisiesTable.vue'
import VirementsTable from '@/features/paie/components/VirementsTable.vue'

// The months of pay, their calculation, their control report, their registers and returns, what is
// typed for them, the loans they withhold, the final settlements and the transfers, then one tab per
// pay table: the agents' accounts, the items, their scales and the header of the payslip (pay period
// D10, base salary D11, typed items D26, pay items D10, pay scales D10, payslip D16, control report
// D16, bank transfer D20, advances and loans D15, final settlement D16, registers and returns D15).
// « Double paie » compares them with the official payroll until the switch (parallel run).
const auth = useAuthStore()
const voitCalcul = computed(() => auth.can('paie.view_calcul'))
const voitVirements = computed(() => auth.can('paie.view_ordrevirement'))
const voitDecomptes = computed(() => auth.can('paie.view_decomptefinal'))
const voitPrets = computed(() => auth.can('paie.view_pret'))
const voitSaisies = computed(() => auth.can('paie.view_saisiepaie'))

const voitDouble = computed(() => voitCalcul.value && auth.can('paie.view_doublepaie'))

// « Validations » leads to the parallel run, whose switch it approves.
const demande = useRoute().query.onglet
const onglet = ref(demande === 'double' && voitDouble.value ? 'double' : 'periodes')
const carte = useTemplateRef<HTMLElement>('carte')
// The tab asked for may be out of the bar's visible part.
onMounted(() => {
  if (onglet.value === 'periodes') return
  const tab = carte.value?.querySelector(`[data-test="tab-${onglet.value}"]`)
  tab?.scrollIntoView?.({ block: 'nearest', inline: 'center' })
})
// « Périodes » leads to the figures of a month (payroll run D22, D23).
const moisCalcul = ref<string | null>(null)
const moisControle = ref<string | null>(null)

function voirCalcul(mois: string) {
  moisCalcul.value = mois
  onglet.value = 'calcul'
}

function voirControle(mois: string) {
  moisControle.value = mois
  onglet.value = 'controle'
}
</script>

<template>
  <section ref="carte" class="sy-card">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-wallet" aria-hidden="true" /></span>
        Paie
      </h2>
    </div>

    <Tabs v-model:value="onglet" lazy>
      <TabList>
        <Tab value="periodes" data-test="tab-periodes">Périodes</Tab>
        <Tab v-if="voitCalcul" value="calcul" data-test="tab-calcul">Calcul</Tab>
        <Tab v-if="voitCalcul" value="controle" data-test="tab-controle">État de contrôle</Tab>
        <Tab v-if="voitCalcul" value="etats" data-test="tab-etats">États et déclarations</Tab>
        <Tab v-if="voitSaisies" value="elements" data-test="tab-elements">Éléments du mois</Tab>
        <Tab v-if="voitPrets" value="prets" data-test="tab-prets">Prêts et avances</Tab>
        <Tab v-if="voitDecomptes" value="decomptes" data-test="tab-decomptes">Décomptes finals</Tab>
        <Tab v-if="voitVirements" value="virements" data-test="tab-virements">Virements</Tab>
        <Tab v-if="voitDouble" value="double" data-test="tab-double">Double paie</Tab>
        <Tab v-if="voitCalcul" value="comptes" data-test="tab-comptes">Comptes bancaires</Tab>
        <Tab value="rubriques" data-test="tab-rubriques">Rubriques</Tab>
        <Tab value="baremes" data-test="tab-baremes">Barèmes</Tab>
        <Tab value="en-tetes" data-test="tab-en-tetes">En-tête du bulletin</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="periodes">
          <PeriodesTable @calcul="voirCalcul" @controle="voirControle" />
        </TabPanel>
        <TabPanel v-if="voitCalcul" value="calcul">
          <CalculTable :mois-demande="moisCalcul" />
        </TabPanel>
        <TabPanel v-if="voitCalcul" value="controle">
          <ControleTable :mois-demande="moisControle" />
        </TabPanel>
        <TabPanel v-if="voitCalcul" value="etats">
          <EtatsTable />
        </TabPanel>
        <TabPanel v-if="voitSaisies" value="elements">
          <SaisiesTable />
        </TabPanel>
        <TabPanel v-if="voitPrets" value="prets">
          <PretsTable />
        </TabPanel>
        <TabPanel v-if="voitDecomptes" value="decomptes">
          <DecomptesTable />
        </TabPanel>
        <TabPanel v-if="voitVirements" value="virements">
          <VirementsTable @comptes="onglet = 'comptes'" />
        </TabPanel>
        <TabPanel v-if="voitDouble" value="double">
          <DoubleTable />
        </TabPanel>
        <TabPanel v-if="voitCalcul" value="comptes">
          <ComptesTable />
        </TabPanel>
        <TabPanel value="rubriques">
          <RubriquesTable />
        </TabPanel>
        <TabPanel value="baremes">
          <BaremesTable />
        </TabPanel>
        <TabPanel value="en-tetes">
          <EnTetesTable />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </section>
</template>

<style scoped>
.panels {
  padding: var(--sy-space-4) 0 0;
}
</style>
