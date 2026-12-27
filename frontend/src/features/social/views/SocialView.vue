<script setup lang="ts">
import { ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import BonsTab from '@/features/social/components/BonsTab.vue'
import PrestatairesTable from '@/features/social/components/PrestatairesTable.vue'
import TarifsTab from '@/features/social/components/TarifsTab.vue'

// The module Social: the providers, their price lists and the care vouchers; the invoices will
// come beside them (hospitals and providers D16).
const onglet = ref('prestataires')
const prestataire = ref<number | null>(null)
function voirTarifs(id: number) {
  prestataire.value = id
  onglet.value = 'tarifs'
}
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
        <Tab value="tarifs" data-test="tab-tarifs">Tarifs</Tab>
        <Tab value="bons" data-test="tab-bons">Bons de soins</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="prestataires">
          <PrestatairesTable @tarifs="voirTarifs" />
        </TabPanel>
        <TabPanel value="tarifs">
          <TarifsTab v-model:prestataire="prestataire" />
        </TabPanel>
        <TabPanel value="bons">
          <BonsTab />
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
