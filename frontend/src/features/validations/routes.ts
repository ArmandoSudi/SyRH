import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'validations',
    name: 'validations',
    component: () => import('./views/ValidationsView.vue'),
    meta: { title: 'Validations', permission: MODULE_PERMISSIONS.agents },
  },
]
