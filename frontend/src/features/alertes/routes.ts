import type { RouteRecordRaw } from 'vue-router'

import { RECOIT_ALERTES } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'alertes',
    name: 'alertes',
    component: () => import('./views/AlertesView.vue'),
    meta: { title: 'Alertes', permission: RECOIT_ALERTES },
  },
]
