import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'formation',
    name: 'formation',
    component: () => import('./views/FormationView.vue'),
    meta: { title: 'Formation', permission: MODULE_PERMISSIONS.formation },
  },
]
