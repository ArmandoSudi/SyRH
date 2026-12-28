<script setup lang="ts">
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'

import ModelesDocuments from '@/features/editions/components/ModelesDocuments.vue'
import AbsencesTable from '@/features/referentiels/components/AbsencesTable.vue'
import BanquesTable from '@/features/referentiels/components/BanquesTable.vue'
import ClassificationTree from '@/features/referentiels/components/ClassificationTree.vue'
import JoursFeriesTable from '@/features/referentiels/components/JoursFeriesTable.vue'
import MajorationsTable from '@/features/referentiels/components/MajorationsTable.vue'
import FonctionsTable from '@/features/referentiels/components/FonctionsTable.vue'
import OrganisationTree from '@/features/referentiels/components/OrganisationTree.vue'
import ParametresTable from '@/features/referentiels/components/ParametresTable.vue'
import PiecesTree from '@/features/referentiels/components/PiecesTree.vue'
import SanctionsDistinctions from '@/features/referentiels/components/SanctionsDistinctions.vue'
import SortiesSuspensions from '@/features/referentiels/components/SortiesSuspensions.vue'
import SitesTable from '@/features/referentiels/components/SitesTable.vue'
import TypesAlerteTable from '@/features/referentiels/components/TypesAlerteTable.vue'
import TypesStageTable from '@/features/referentiels/components/TypesStageTable.vue'
import TypesContratTable from '@/features/referentiels/components/TypesContratTable.vue'
import { useReferentielsStore } from '@/features/referentiels/stores/referentiels'
import ReglesApprobation from '@/features/validations/components/ReglesApprobation.vue'

// Read-only: reference data is edited in Django admin until roadmap 1.9 (D27).
const store = useReferentielsStore()
</script>

<template>
  <section class="sy-card">
    <div class="sy-card-header">
      <h2 class="sy-card-title">
        <span class="sy-icon"><i class="pi pi-sitemap" aria-hidden="true" /></span>
        Référentiels
      </h2>
    </div>

    <Tabs v-model:value="store.onglet" lazy>
      <TabList>
        <Tab value="organisation" data-test="tab-organisation">Organisation</Tab>
        <Tab value="sites" data-test="tab-sites">Sites</Tab>
        <Tab value="classification" data-test="tab-classification">Classification</Tab>
        <Tab value="fonctions" data-test="tab-fonctions">Fonctions</Tab>
        <Tab value="typesContrat" data-test="tab-types-contrat">Types de contrat</Tab>
        <Tab value="pieces" data-test="tab-pieces">Pièces justificatives</Tab>
        <Tab value="sorties" data-test="tab-sorties">Sorties et suspensions</Tab>
        <Tab value="sanctions" data-test="tab-sanctions">Sanctions et distinctions</Tab>
        <Tab value="absences" data-test="tab-absences">Absences</Tab>
        <Tab value="feries" data-test="tab-feries">Jours fériés</Tab>
        <Tab value="majorations" data-test="tab-majorations">Heures supplémentaires</Tab>
        <Tab value="typesStage" data-test="tab-types-stage">Types de stage</Tab>
        <Tab value="banques" data-test="tab-banques">Banques</Tab>
        <Tab value="parametres" data-test="tab-parametres">Paramètres</Tab>
        <Tab value="modeles" data-test="tab-modeles">Modèles de documents</Tab>
        <Tab value="validations" data-test="tab-validations">Circuits de validation</Tab>
        <Tab value="alertes" data-test="tab-alertes">Alertes</Tab>
      </TabList>
      <TabPanels class="panels">
        <TabPanel value="organisation">
          <OrganisationTree />
        </TabPanel>
        <TabPanel value="sites">
          <SitesTable />
        </TabPanel>
        <TabPanel value="classification">
          <ClassificationTree />
        </TabPanel>
        <TabPanel value="fonctions">
          <FonctionsTable />
        </TabPanel>
        <TabPanel value="typesContrat">
          <TypesContratTable />
        </TabPanel>
        <TabPanel value="pieces">
          <PiecesTree />
        </TabPanel>
        <TabPanel value="sorties">
          <SortiesSuspensions />
        </TabPanel>
        <TabPanel value="sanctions">
          <SanctionsDistinctions />
        </TabPanel>
        <TabPanel value="absences">
          <AbsencesTable />
        </TabPanel>
        <TabPanel value="feries">
          <JoursFeriesTable />
        </TabPanel>
        <TabPanel value="majorations">
          <MajorationsTable />
        </TabPanel>
        <TabPanel value="typesStage">
          <TypesStageTable />
        </TabPanel>
        <TabPanel value="banques">
          <BanquesTable />
        </TabPanel>
        <TabPanel value="parametres">
          <ParametresTable />
        </TabPanel>
        <TabPanel value="modeles">
          <ModelesDocuments />
        </TabPanel>
        <TabPanel value="validations">
          <ReglesApprobation />
        </TabPanel>
        <TabPanel value="alertes">
          <TypesAlerteTable />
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
