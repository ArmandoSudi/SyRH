<script setup lang="ts">
import { ref } from 'vue'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import BonsTab from '@/features/social/components/BonsTab.vue'
import ConsommationTab from '@/features/social/components/ConsommationTab.vue'
import ExclusionsTab from '@/features/social/components/ExclusionsTab.vue'
import FacturesTab from '@/features/social/components/FacturesTab.vue'
import PrestatairesTable from '@/features/social/components/PrestatairesTable.vue'
import TarifsTab from '@/features/social/components/TarifsTab.vue'

// The module Social: the providers, their price lists, the care vouchers and the invoices (hospitals
// and providers D16).
/** The invoice to open, from « Validations » (dispute statement D9). */
const props = defineProps<{ facture?: number | null }>()
const onglet = ref(props.facture ? 'factures' : 'prestataires')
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
        <Tab value="exclusions" data-test="tab-exclusions">Exclusions</Tab>
        <Tab value="factures" data-test="tab-factures">Factures</Tab>
        <Tab value="consommation" data-test="tab-consommation">Consommation</Tab>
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
        <TabPanel value="exclusions">
          <ExclusionsTab />
        </TabPanel>
        <TabPanel value="factures">
          <FacturesTab :ouvrir="facture" />
        </TabPanel>
        <TabPanel value="consommation">
          <ConsommationTab />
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
