import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'journaliers',
    name: 'journaliers',
    component: () => import('./views/JournaliersView.vue'),
    meta: { title: 'Journaliers', permission: MODULE_PERMISSIONS.agents },
  },
  {
    path: 'journaliers/jours',
    name: 'journaliers-jours',
    component: () => import('./views/JoursView.vue'),
    meta: { title: 'Jours prestés', permission: 'journaliers.view_montants' },
  },
  {
    path: 'journaliers/:id(\\d+)',
    name: 'journaliers-fiche',
    component: () => import('./views/JournalierView.vue'),
    meta: { title: 'Fiche du journalier', permission: MODULE_PERMISSIONS.agents },
  },
]
