<script setup lang="ts">
import { ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import BaremesTable from '@/features/paie/components/BaremesTable.vue'
import RubriquesTable from '@/features/paie/components/RubriquesTable.vue'

// One tab per pay table: the items, then their scales (pay items D10, pay scales D10).

const onglet = ref('rubriques')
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
        <Tab value="rubriques" data-test="tab-rubriques">Rubriques</Tab>
        <Tab value="baremes" data-test="tab-baremes">Barèmes</Tab>
      </TabList>
      <TabPanels class="panels">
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
