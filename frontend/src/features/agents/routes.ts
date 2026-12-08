import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'agents',
    name: 'agents',
    component: () => import('./views/AgentListView.vue'),
    meta: { title: 'Agents', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'agents/nouveau',
    name: 'agents-nouveau',
    component: () => import('./views/AgentCreateView.vue'),
    meta: { title: 'Engager un agent', permission: 'agents.add_agent' },
  },
  {
    path: 'agents/:id(\\d+)',
    name: 'agents-fiche',
    component: () => import('./views/AgentSummaryView.vue'),
    meta: { title: "Fiche de l'agent", permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'agents/import',
    name: 'agents-import',
    component: () => import('./views/ImportDossiersView.vue'),
    meta: { title: 'Import des dossiers', permission: 'agents.importer_dossiers' },
  },
  {
    path: 'agents/retraites',
    name: 'agents-retraites',
    component: () => import('./views/RetraitesView.vue'),
    meta: { title: 'Prévisions de retraite', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'agents/absences',
    name: 'agents-absences',
    component: () => import('./views/AbsencesView.vue'),
    meta: { title: 'Absences', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'agents/heures-sup',
    name: 'agents-heures-sup',
    component: () => import('./views/HeuresSupView.vue'),
    meta: { title: 'Heures supplémentaires', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'personnel',
    name: 'personnel',
    component: () => import('./views/PresencesView.vue'),
    meta: { title: 'Présences', permission: MODULE_PERMISSIONS.personnel },
  },
  {
    path: 'agents/conges',
    name: 'agents-conges',
    component: () => import('./views/PlanningCongesView.vue'),
    meta: { title: 'Planning des congés', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'agents/absences-paie',
    name: 'agents-absences-paie',
    component: () => import('./views/AbsencesPaieView.vue'),
    meta: { title: 'Relevé pour la paie', permission: 'agents.view_absences_paie' },
  },
  // The page it replaced (days of absence for pay D19).
  { path: 'agents/maladie-maternite', redirect: { name: 'agents-absences-paie' } },
  {
    path: 'agents/absences-paie/saisie',
    name: 'agents-saisie-mois',
    component: () => import('./views/SaisieMoisView.vue'),
    meta: { title: 'Saisie du mois', permission: 'agents.add_absence' },
  },
  {
    path: 'agents/pieces',
    name: 'agents-pieces',
    component: () => import('./views/AgentDocumentsView.vue'),
    meta: { title: 'Pièces des agents', permission: MODULE_PERMISSIONS.agents },
  },
]
