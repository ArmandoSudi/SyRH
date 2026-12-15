<script setup lang="ts">
import { computed, ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import { useAuthStore } from '@/features/auth/stores/auth'
import BaremesTable from '@/features/paie/components/BaremesTable.vue'
import CalculTable from '@/features/paie/components/CalculTable.vue'
import PeriodesTable from '@/features/paie/components/PeriodesTable.vue'
import RubriquesTable from '@/features/paie/components/RubriquesTable.vue'

// The months of pay and their calculation, then one tab per pay table: the items and their scales
// (pay period D10, base salary D11, pay items D10, pay scales D10).
const auth = useAuthStore()
const voitCalcul = computed(() => auth.can('paie.view_calcul'))

const onglet = ref('periodes')
</script>

<template>
  <section class="sy-card">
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
        <Tab value="rubriques" data-test="tab-rubriques">Rubriques</Tab>
        <Tab value="baremes" data-test="tab-baremes">Barèmes</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="periodes">
          <PeriodesTable />
        </TabPanel>
        <TabPanel v-if="voitCalcul" value="calcul">
          <CalculTable />
        </TabPanel>
        <TabPanel value="rubriques">
          <RubriquesTable />
        </TabPanel>
        <TabPanel value="baremes">
          <BaremesTable />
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
