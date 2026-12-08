import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'stagiaires',
    name: 'stagiaires',
    component: () => import('./views/StagiairesView.vue'),
    meta: { title: 'Stagiaires', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'stagiaires/:id(\\d+)',
    name: 'stagiaires-fiche',
    component: () => import('./views/StagiaireView.vue'),
    meta: { title: 'Fiche du stagiaire', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'stagiaires/:id(\\d+)/stages/:stage(\\d+)/attestation',
    name: 'stagiaires-attestation',
    component: () => import('./views/AttestationView.vue'),
    meta: { title: 'Attestation de stage', permission: MODULE_PERMISSIONS.agents },
  },
]
