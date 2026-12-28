import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'listes',
    name: 'listes',
    component: () => import('./views/ListesView.vue'),
    meta: { title: 'Listes', permission: MODULE_PERMISSIONS.agents },
  },
]
