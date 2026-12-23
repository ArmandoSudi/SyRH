<script setup lang="ts">
import { ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import PrestatairesTable from '@/features/social/components/PrestatairesTable.vue'

// The module Social: the providers first; the price lists, vouchers and invoices will come beside
// them (hospitals and providers D16).
const onglet = ref('prestataires')
</script>

<template>
  <section class="sy-card">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-heart" aria-hidden="true" /></span>
        Social
      </h2>
    </div>

    <Tabs v-model:value="onglet" lazy>
      <TabList>
        <Tab value="prestataires" data-test="tab-prestataires">Prestataires</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="prestataires">
          <PrestatairesTable />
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
