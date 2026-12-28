<script setup lang="ts">
import { ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import BesoinsTab from '@/features/formation/components/BesoinsTab.vue'
import CatalogueTab from '@/features/formation/components/CatalogueTab.vue'
import OrganismesTab from '@/features/formation/components/OrganismesTab.vue'
import PlanTab from '@/features/formation/components/PlanTab.vue'
import SessionsTab from '@/features/formation/components/SessionsTab.vue'
import StatistiquesTab from '@/features/formation/components/StatistiquesTab.vue'

/** The module Formation. `session` opens one, `ouvrir` a tab, such as « plan ». */
const props = defineProps<{ session?: number | null; ouvrir?: string | null }>()
const onglet = ref(props.ouvrir ?? 'sessions')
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
        <Tab value="sessions" data-test="tab-sessions">Sessions</Tab>
        <Tab value="plan" data-test="tab-plan">Plan et budget</Tab>
        <Tab value="besoins" data-test="tab-besoins">Besoins</Tab>
        <Tab value="statistiques" data-test="tab-statistiques">Statistiques</Tab>
        <Tab value="catalogue" data-test="tab-catalogue">Catalogue</Tab>
        <Tab value="organismes" data-test="tab-organismes">Organismes</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="sessions">
          <SessionsTab :ouvrir="session" />
        </TabPanel>
        <TabPanel value="plan">
          <PlanTab />
        </TabPanel>
        <TabPanel value="besoins">
          <BesoinsTab />
        </TabPanel>
        <TabPanel value="statistiques">
          <StatistiquesTab />
        </TabPanel>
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
