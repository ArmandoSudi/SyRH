<script setup lang="ts">
import { ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import CatalogueTab from '@/features/formation/components/CatalogueTab.vue'
import OrganismesTab from '@/features/formation/components/OrganismesTab.vue'

/** The module Formation: the catalogue and the organisations (training catalogue). */
const onglet = ref('catalogue')
</script>

<template>
  <section class="sy-card">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-graduation-cap" aria-hidden="true" /></span>
        Formation
      </h2>
    </div>
    <Tabs v-model:value="onglet" lazy>
      <TabList>
        <Tab value="catalogue" data-test="tab-catalogue">Catalogue</Tab>
        <Tab value="organismes" data-test="tab-organismes">Organismes</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="catalogue">
          <CatalogueTab />
        </TabPanel>
        <TabPanel value="organismes">
          <OrganismesTab />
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
