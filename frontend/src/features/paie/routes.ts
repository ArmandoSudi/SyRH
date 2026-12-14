import type { RouteRecordRaw } from 'vue-router'

import { MODULE_PERMISSIONS } from '@/shared/utils/modules'

export const routes: RouteRecordRaw[] = [
  {
    path: 'paie',
    name: 'paie',
    component: () => import('./views/PaieView.vue'),
    meta: { title: 'Paie', permission: MODULE_PERMISSIONS.paie },
  },
]
